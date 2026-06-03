#!/usr/bin/env python3
"""単一ソース(spec/*.json) → Markdownの項目表 / サンプルCSVヘッダ を生成する。

使い方:
  python tools/generate.py          # 生成・上書き
  python tools/generate.py --check  # 生成結果と現状ファイルを比較（差分があれば exit 1。CI用）

単一ソース（手で編集するのはここ）:
  spec/enums.json            … 区分コード
  spec/import_v3.json        … 取込 標準フォーマットv3 の項目
  spec/output_shipping.json  … 出力 出荷予定/実績データ の項目

生成物:
  docs/{取込_標準フォーマットv3,出力_出荷予定実績データ,区分コード一覧}.md の生成ブロック
  samples/{取込_標準フォーマットv3_列名,出力_出荷予定実績データ_列名}.csv
"""
from __future__ import annotations
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = ROOT / "spec"
DETAIL_DEFAULT = 3  # samples/Markdown に展開する明細数（取込の初期値）

_planned: dict[Path, str] = {}


def plan(path: Path, content: str) -> None:
    _planned[path] = content


def load(name: str) -> dict:
    return json.loads((SPEC / f"{name}.json").read_text(encoding="utf-8"))


def md_table(headers: list[str], rows: list[list[str]]) -> str:
    def esc(x: str) -> str:
        return str(x).replace("|", "\\|")
    out = ["| " + " | ".join(headers) + " |",
           "| " + " | ".join("---" for _ in headers) + " |"]
    for r in rows:
        out.append("| " + " | ".join(esc(c) for c in r) + " |")
    return "\n".join(out)


def replace_block(path: Path, key: str, body: str) -> None:
    begin, end = f"<!-- BEGIN GENERATED:{key} -->", f"<!-- END GENERATED:{key} -->"
    text = path.read_text(encoding="utf-8")
    if begin not in text or end not in text:
        sys.exit(f"{path} に生成マーカー {begin} / {end} がありません")
    pre = text.split(begin)[0]
    post = text.split(end)[1]
    note = "<!-- このブロックは tools/generate.py が spec/*.json から生成します。直接編集しないでください。 -->"
    plan(path, f"{pre}{begin}\n{note}\n\n{body}\n\n{end}{post}")


# ---- enums ------------------------------------------------------------------
def build_enums(enums: dict) -> None:
    blocks = []
    for data in enums.values():
        rows = [[k, v] for k, v in data["values"].items()]
        blocks.append(f"### {data['title']}\n\n" + md_table(["値", "内容"], rows))
    replace_block(ROOT / "docs" / "区分コード一覧.md", "enums", "\n\n".join(blocks))


# ---- import v3 --------------------------------------------------------------
def code_cell(f: dict, enums: dict) -> str:
    parts = []
    if f.get("enum"):
        ev = enums[f["enum"]]["values"]
        parts.append(" / ".join(f"{k}:{v}" for k, v in ev.items()))
    if f.get("format"):
        parts.append(f"形式:{f['format']}")
    if f.get("note"):
        parts.append(f["note"])
    return "　".join(parts) if parts else "-"


def build_import(spec: dict, enums: dict) -> None:
    fields = spec["fields"]
    for i, f in enumerate(fields, 1):
        if f["no"] != i:
            sys.exit(f"import_v3: No が不連続です (期待{i}, 実際{f['no']})")
        if f.get("enum") and f["enum"] not in enums:
            sys.exit(f"import_v3 No.{f['no']}: 未定義のenum '{f['enum']}'")
    blocks = []
    for g in spec["groups"]:
        rows = []
        for f in fields:
            if f["group"] != g:
                continue
            b = f.get("bytes")
            rows.append([f["no"], f["name"], b if b is not None else "—",
                         code_cell(f, enums)])
        blocks.append(f"### {g}\n\n" + md_table(["No", "項目名", "桁(byte)", "コード値 / 補足"], rows))
    replace_block(ROOT / "docs" / "取込_標準フォーマットv3.md", "fields", "\n\n".join(blocks))
    plan(ROOT / "samples" / "取込_標準フォーマットv3_列名.csv", import_header(spec) + "\n")


def import_header(spec: dict) -> str:
    detail_nos = set(spec["meta"]["detail"]["field_nos"])
    head = [f["name"] for f in spec["fields"] if f["no"] not in detail_nos]
    for k in range(1, DETAIL_DEFAULT + 1):
        for f in spec["fields"]:
            if f["no"] in detail_nos:
                head.append(f"{f['name']}(明細{k})")
    return ",".join(head)


# ---- output -----------------------------------------------------------------
def build_output(spec: dict) -> None:
    fields = spec["fields"]
    for i, f in enumerate(fields, 1):
        if f["no"] != i:
            sys.exit(f"output: No が不連続です (期待{i}, 実際{f['no']})")
    rows = [[f["no"], f["name"], f.get("spec") or "-"] for f in fields]
    replace_block(ROOT / "docs" / "出力_出荷予定実績データ.md", "fields",
                  md_table(["No", "項目名", "出力仕様 / 補足"], rows))
    plan(ROOT / "samples" / "出力_出荷予定実績データ_列名.csv",
         ",".join(f["name"] for f in fields) + "\n")


# ---- main -------------------------------------------------------------------
def main() -> int:
    enums = load("enums")
    build_enums(enums)
    build_import(load("import_v3"), enums)
    build_output(load("output_shipping"))

    check = "--check" in sys.argv
    diffs = []
    for path, content in _planned.items():
        current = path.read_text(encoding="utf-8") if path.exists() else None
        if current == content:
            continue
        diffs.append(path.relative_to(ROOT))
        if not check:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
    if check:
        if diffs:
            print("生成物が最新ではありません。`python tools/generate.py` を実行してください:")
            for d in diffs:
                print(f"  - {d}")
            return 1
        print("OK: 生成物は最新です。")
        return 0
    print(f"生成完了: {len(diffs)} ファイルを更新しました。")
    for d in diffs:
        print(f"  - {d}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
