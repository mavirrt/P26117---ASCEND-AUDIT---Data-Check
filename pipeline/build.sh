#!/usr/bin/env bash
# Tải dữ liệu từ Google Sheet -> chuyển cột -> chạy QC -> ghi index.html ở thư mục gốc repo.
set -euo pipefail
: "${SHEET_ID:?Thiếu SHEET_ID (GitHub secret)}"
HERE="$(cd "$(dirname "$0")" && pwd)"; ROOT="$(dirname "$HERE")"
W="$(mktemp -d)"; cd "$W"
# chấp nhận cả ID lẫn nguyên link Sheet; bỏ khoảng trắng/xuống dòng thừa
SID=$(printf '%s' "$SHEET_ID" | tr -d '[:space:]' | sed -E 's#.*/spreadsheets/d/([^/?#]+).*#\1#')
echo "SHEET_ID: ${#SID} ký tự (đúng là 44)"
base="https://docs.google.com/spreadsheets/d/${SID}/gviz/tq?tqx=out:csv&sheet="
get() {
  code=$(curl -sSL -o "$2" -w '%{http_code}' "${base}$1")
  if [ "$code" != "200" ] || grep -qi '<html' "$2"; then
    echo "LỖI: không đọc được sheet '$1' (HTTP $code). Kiểm tra secret SHEET_ID và Sheet đang để 'Anyone with the link can view'."; exit 1
  fi
}
get Data_Label label.csv
get Data_Code code.csv
echo "Đã tải $(($(wc -l < label.csv)-1)) dòng"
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
