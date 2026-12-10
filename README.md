# P26117 – Ascend AUDIT · QC dashboard

Link: https://mavirrt.github.io/P26117---ASCEND-AUDIT---Data-Check/

Luồng tự động: SurveyToGo → Google Sheet (Apps Script, 15 phút) → GitHub Actions (30 phút) chạy QC → `index.html`.

- `pipeline/convert.py`: đổi cột Sheet về đúng cấu trúc file export STG.
- `pipeline/qc.py`, `enrich.py`, `report.py`: bộ check QC.
- `pipeline/template.html`: giao diện dashboard.
- Secret cần có: `SHEET_ID` (Settings → Secrets and variables → Actions).
- Chạy tay: tab Actions → "Cập nhật QC dashboard" → Run workflow.
