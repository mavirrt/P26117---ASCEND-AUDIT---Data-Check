#!/usr/bin/env bash
# Tải dữ liệu từ Google Sheet -> chuyển cột -> chạy QC -> ghi index.html ở thư mục gốc repo.
set -euo pipefail
: "${SHEET_ID:?Thiếu SHEET_ID (GitHub secret)}"
HERE="$(cd "$(dirname "$0")" && pwd)"; ROOT="$(dirname "$HERE")"
W="$(mktemp -d)"; cd "$W"
base="https://docs.google.com/spreadsheets/d/${SHEET_ID}/gviz/tq?tqx=out:csv&sheet="
curl -fsSL "${base}Data_Label" -o label.csv
curl -fsSL "${base}Data_Code" -o code.csv
python3 "$HERE/convert.py" label.csv code.csv "$HERE/columns.json" data.xlsx
python3 "$HERE/qc.py" data.xlsx > qc.log
python3 "$HERE/report.py" data.xlsx > report.log
# Chỉ ghi lại index.html khi kết quả QC đổi (bỏ qua mốc giờ)
NEW=$(python3 -c "import json,hashlib;d=json.load(open('payload.json'));d.pop('updated',None);print(hashlib.sha1(json.dumps(d,sort_keys=True).encode()).hexdigest())")
OLD=$(cat "$ROOT/data.sha" 2>/dev/null || true)
if [ "$NEW" = "$OLD" ] && [ -f "$ROOT/index.html" ]; then echo "Không có thay đổi"; exit 0; fi
echo "$NEW" > "$ROOT/data.sha"
python3 - "$HERE/template.html" payload.json "$ROOT/index.html" <<'PY'
import sys
t = open(sys.argv[1], encoding='utf-8').read(); d = open(sys.argv[2], encoding='utf-8').read().replace('</', '<\\/')
open(sys.argv[3], 'w', encoding='utf-8').write(t.replace('__DATA__', d))
PY
tail -n 12 report.log
