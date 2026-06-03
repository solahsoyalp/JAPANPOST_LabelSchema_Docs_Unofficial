#!/usr/bin/env python3
"""CSV を schema/*.json に照らして検証する (F1)。

使い方:
  python tools/validate_csv.py samples/取込_標準フォーマットv3_列名.csv
  python tools/validate_csv.py データ.csv --schema import_v3 --encoding cp932 --details 3
  python tools/validate_csv.py 履歴.csv --schema output_shipping

チェック内容:
  - 列数（取込は明細展開後の列数）
  - ヘッダ行がある場合は列名の一致
  - データ行：桁(byte, Shift-JIS換算)の上限、コード値(enum)の妥当性、YYYYMMDD形式
"""
from __future__ import annotations
import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC_DIR = ROOT / "spec"


def load_schema(name: str) -> dict:
    path = SPEC_DIR / f"{name}.json"
    if not path.exists():
        sys.exit(f"スキーマが見つかりません: {path}")
    schema = json.loads(path.read_text(encoding="utf-8"))
    # enum 参照を spec/enums.json から解決して各フィールドに enumValues を付与
    enums = json.loads((SPEC_DIR / "enums.json").read_text(encoding="utf-8"))
    for f in schema["fields"]:
        if f.get("enum") and f["enum"] in enums:
            f["enumValues"] = enums[f["enum"]]["values"]
    return schema


def expected_columns(schema: dict, name: str, details: int):
    """(列名リスト, 列ごとのフィールド定義リスト) を返す。"""
    fields = schema["fields"]
    if name == "import_v3":
        detail_nos = set(schema["meta"]["detail"]["field_nos"])
        base = [f for f in fields if f["no"] not in detail_nos]
        cols_name = [f["name"] for f in base]
        cols_def = list(base)
        det = [f for f in fields if f["no"] in detail_nos]
        for k in range(1, details + 1):
            for f in det:
                cols_name.append(f"{f['name']}(明細{k})")
                cols_def.append(f)
        return cols_name, cols_def
    return [f["name"] for f in fields], list(fields)


def allowed_enum_values(enum_values: dict) -> set:
    """ "0/null" のような表記を分解し、リテラルとして許容する値の集合を返す。"""
    allowed = set()
    for key in enum_values:
        for part in str(key).split("/"):
            part = part.strip()
            if part and part.lower() != "null":
                allowed.add(part)
    return allowed


def sjis_len(value: str) -> int:
    return len(value.encode("cp932", errors="replace"))


def read_rows(path: Path, encoding: str):
    encs = [encoding] + [e for e in ("utf-8-sig", "cp932") if e != encoding]
    last = None
    for enc in encs:
        try:
            with path.open(encoding=enc, newline="") as fh:
                return list(csv.reader(fh)), enc
        except UnicodeDecodeError as e:
            last = e
    raise SystemExit(f"文字コードを判定できません（{path}）: {last}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("csv", type=Path)
    ap.add_argument("--schema", default="import_v3",
                    choices=["import_v3", "output_shipping"])
    ap.add_argument("--encoding", default="utf-8")
    ap.add_argument("--details", type=int, default=3,
                    help="取込の明細数（既定3）")
    args = ap.parse_args()

    schema = load_schema(args.schema)
    exp_names, exp_defs = expected_columns(schema, args.schema, args.details)
    rows, enc = read_rows(args.csv, args.encoding)

    errors: list[str] = []
    if not rows:
        print(f"{args.csv}: 空ファイルです")
        return 1

    # ヘッダ判定（先頭行が期待列名と一致すればヘッダ扱い）
    has_header = rows[0] == exp_names
    data_start = 1 if has_header else 0
    if has_header and len(rows[0]) != len(exp_names):
        errors.append(f"ヘッダ列数が不一致: 期待 {len(exp_names)} / 実際 {len(rows[0])}")

    for ridx in range(data_start, len(rows)):
        row = rows[ridx]
        line = ridx + 1
        if len(row) != len(exp_names):
            errors.append(f"{line}行目: 列数が不一致 期待 {len(exp_names)} / 実際 {len(row)}")
            continue
        for value, fdef in zip(row, exp_defs):
            v = value.strip()
            if v == "":
                continue
            b = fdef.get("bytes")
            if b is not None and sjis_len(v) > b:
                errors.append(f"{line}行目 [{fdef['name']}]: 桁超過 {sjis_len(v)}byte > {b}byte")
            ev = fdef.get("enumValues")
            if ev:
                allowed = allowed_enum_values(ev)
                if allowed and v not in allowed:
                    errors.append(f"{line}行目 [{fdef['name']}]: 不正なコード値 '{v}'（許容: {sorted(allowed)}）")
            if fdef.get("format") == "YYYYMMDD" and not (v.isdigit() and len(v) == 8):
                errors.append(f"{line}行目 [{fdef['name']}]: YYYYMMDD形式ではありません '{v}'")

    rowcount = len(rows) - data_start
    head = "ヘッダあり" if has_header else "ヘッダなし"
    if errors:
        print(f"NG: {args.csv}（{enc} / {head} / データ{rowcount}行 / {len(exp_names)}列）")
        for e in errors:
            print(f"  - {e}")
        return 1
    print(f"OK: {args.csv}（{enc} / {head} / データ{rowcount}行 / {len(exp_names)}列）— 問題は見つかりませんでした。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
