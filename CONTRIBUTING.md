# コントリビュートガイド

本リポジトリへの修正・追加を歓迎します。誤記・公式資料の改版反映・項目追加など、
お気軽に Issue / Pull Request をお寄せください。

## 大原則

- **出典は日本郵便の公式資料のみ**を使用してください（非公式の連携ベンダー資料は混在させない）。
  変更時は根拠とした公式資料（資料名・版・該当箇所）を Issue/PR に明記してください。
- 項目・桁数・コード値の修正は、**Markdown を直接編集しない**でください。
  生成元の `schema/source/*.yaml` を編集し、生成し直します（下記）。

## レイアウト・コード値を直す手順

```bash
pip install -r tools/requirements.txt

# 1) 単一ソースを編集
#    schema/source/import_v3.yaml       … 取込v3 の項目
#    schema/source/output_shipping.yaml … 出力の項目
#    schema/source/enums.yaml           … 区分コード

# 2) 生成（JSON / Markdownテーブル / サンプルCSV ヘッダ を更新）
python tools/generate.py

# 3) 生成物が最新か確認（CIと同じチェック）
python tools/generate.py --check

# 4) サンプル/データCSVの検証
python tools/validate_csv.py samples/取込_標準フォーマットv3_列名.csv
python tools/validate_csv.py samples/出力_出荷予定実績データ_列名.csv --schema output_shipping
```

> `<!-- BEGIN GENERATED:... -->` 〜 `<!-- END GENERATED:... -->` で囲まれた箇所は
> 自動生成です。手で編集しても次回生成で上書きされます。

## 散文（解説・補足）を直す手順

生成ブロックの**外側**の文章は、対象の `.md` を直接編集して構いません。

## コミット前チェックリスト

- [ ] `python tools/generate.py --check` が OK
- [ ] サンプルCSVの検証が OK
- [ ] 変更の根拠となる公式資料を PR 本文に記載
- [ ] 必要に応じて [CHANGELOG.md](CHANGELOG.md) を更新
