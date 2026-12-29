import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from datetime import datetime, timedelta, timezone
NOW = datetime.now(timezone(timedelta(hours=7)))
import pandas as pd, numpy as np, json, re, sys
from openpyxl import load_workbook
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from enrich import enrich

SRC = sys.argv[1]
r = pd.read_pickle('res.pkl')
CITY = {'HÀ NỘI': 'Hà Nội', 'HẢI PHÒNG': 'Hải Phòng', 'ĐÀ NẴNG': 'Đà Nẵng', 'CẦN THƠ': 'Cần Thơ', 'TP. HỒ CHÍ MINH': 'TP. Hồ Chí Minh', 'THANH HÓA': 'Thanh Hóa'}
E = enrich(r['E'])
E['City'] = E['City'].map(CITY).fillna(E['City'])
E['_s'] = E.MucDo.map({'Lỗi xác nhận': 0, 'Cần kiểm tra': 1}); E['_p'] = E.UuTien.map({'Cao': 0, 'Trung bình': 1, 'Thấp': 2})
E = E.sort_values(['_s', '_p', 'Check', 'City', 'PVV', 'ID']).drop(columns=['_s', '_p']).reset_index(drop=True)
C = r['C'].copy()
if len(C): C['City'] = C['City'].map(CITY).fillna(C['City'])
NAME, DATE = 'Ascend_AUDIT_24Nov26', NOW.strftime('%d-%m-%Y')
XL = f'QC_{NAME}_{DATE}.xlsx'; HT = f'QC_{NAME}_{DATE}.html'

# ---- interview table
df = pd.read_excel(SRC).copy()
df['PVV'] = df['Int_infor'].astype(str).str.strip().apply(lambda s: ' '.join(w.capitalize() for w in s.split()))
def dur_min(v):
    m = re.match(r'(?:(\d+)\.)?(\d+):(\d+):(\d+)', str(v))
    return np.nan if not m else int(m.group(1) or 0) * 1440 + int(m.group(2)) * 60 + int(m.group(3)) + int(m.group(4)) / 60
iv = pd.DataFrame({'id': df['ID'].astype(str), 'sbj': df['SbjNum'].astype(str), 'city': df['S0'].str.strip().map(CITY), 'pvv': df['PVV'],
                   'store': df['T_S0B_1'].astype(str).str.strip(), 'date': pd.to_datetime(df['VStart']).dt.strftime('%Y-%m-%d'),
                   'dur': df['Duration'].apply(dur_min).round(0), 'status': df['Status'].map({'Returned To Surveyor': 'Trả lại PVV', 'Requires Approval': 'Chờ duyệt', 'Approved': 'Đã duyệt'}),
                   'qt': df['QT_TOTAL_SL'].notna(), 'qtg': df['QTG_TOTAL_SL'].notna(), 'mb': df['MB_TOTAL_SL'].notna()})
E['SbjNum'] = E['SbjNum'].astype(str)
iss = E.rename(columns={'ID': 'id', 'SbjNum': 'sbj', 'PVV': 'pvv', 'City': 'city', 'Nhom': 'grp', 'Check': 'chk', 'GiaTri': 'val',
                        'LyDo': 'why', 'MucDo': 'sev', 'Nganh': 'cat', 'HanhDong': 'act', 'NguoiXuLy': 'own', 'UuTien': 'pri'})
iss['date'] = iss['sbj'].map(iv.set_index('sbj')['date'])

# ---- Excel
N = len(iv); conf = E[E.MucDo == 'Lỗi xác nhận']; rev = E[E.MucDo == 'Cần kiểm tra']
n_iv_conf = conf.SbjNum.nunique()
def summ(key_iv, key_e, label):
    b = iv.groupby(key_iv).size().rename('Số phiếu').to_frame()
    b['Lỗi xác nhận'] = conf.groupby(key_e).size(); b['Cần kiểm tra'] = rev.groupby(key_e).size()
    b['Phiếu có lỗi xác nhận'] = conf.groupby(key_e).SbjNum.nunique()
    b = b.fillna(0).astype(int)
    b['% phiếu có lỗi'] = b['Phiếu có lỗi xác nhận'] / b['Số phiếu']
    b['% phiếu sạch'] = 1 - b['% phiếu có lỗi']
    return b.sort_values('% phiếu có lỗi', ascending=False).reset_index().rename(columns={key_iv: label})
cityT = summ('city', 'City', 'Thành phố')
pvT = summ('pvv', 'PVV', 'PVV')
pvT.insert(1, 'Thành phố', pvT['PVV'].map(iv.groupby('pvv').city.agg(lambda s: ', '.join(sorted(s.unique())))))
cflag = C.assign(p=C.PVV.str.split(' / ')).explode('p').groupby('p').size() if len(C) else pd.Series(dtype=int)
pvT['Dấu hiệu cheating'] = pvT['PVV'].map(cflag).fillna(0).astype(int)
def rag(x):
    if x['% phiếu có lỗi'] >= .5 or x['Lỗi xác nhận'] >= 5 or x['Dấu hiệu cheating'] >= 3: return 'Đỏ – xử lý ngay'
    if x['Lỗi xác nhận'] > 0 or x['Dấu hiệu cheating'] > 0 or x['Cần kiểm tra'] >= 3: return 'Vàng – theo dõi'
    return 'Xanh – đạt'
pvT.insert(0, 'Xếp loại', pvT.apply(rag, axis=1))
pvT['Vấn đề chính'] = pvT['PVV'].map(E.groupby('PVV').Check.agg(lambda s: s.value_counts().index[0]))
pvT['_o'] = pvT['Xếp loại'].str[0].map({'Đ': 0, 'V': 1, 'X': 2})
pvT = pvT.sort_values(['_o', '% phiếu có lỗi', 'Lỗi xác nhận'], ascending=[True, False, False]).drop(columns='_o')

plan = E.groupby(['UuTien', 'Check', 'MucDo', 'HanhDong']).agg(**{'Số vấn đề': ('ID', 'size'), 'Số phiếu': ('SbjNum', 'nunique'), 'Số PVV': ('PVV', 'nunique')}).reset_index()
plan['o'] = plan.UuTien.map({'Cao': 0, 'Trung bình': 1, 'Thấp': 2})
plan = plan.sort_values(['o', 'Số vấn đề'], ascending=[True, False]).drop(columns='o')
plan.columns = ['Ưu tiên', 'Vấn đề', 'Mức độ', 'Hành động đề xuất', 'Số vấn đề', 'Số phiếu', 'Số PVV']

kpi = pd.DataFrame({'Chỉ số': ['Tổng số phiếu', 'Phiếu sạch (không lỗi xác nhận)', 'Lỗi xác nhận', 'Điểm cần kiểm tra', 'Số PVV', 'PVV xếp loại Đỏ',
                               'Khoảng thời gian thực địa', 'Trạng thái phiếu trên hệ thống'],
                    'Giá trị': [N, f'{N-n_iv_conf} ({(N-n_iv_conf)/N:.0%})', len(conf), len(rev), len(pvT), int((pvT['Xếp loại'].str.startswith('Đỏ')).sum()),
                                f"{iv.date.min()} → {iv.date.max()}", '; '.join(f'{k}: {v}' for k, v in iv.status.value_counts().items())]})
detail = E[['ID', 'SbjNum', 'City', 'PVV', 'Nganh', 'Nhom', 'Check', 'GiaTri', 'LyDo', 'MucDo', 'UuTien', 'HanhDong']].copy()
detail.columns = ['ID', 'SbjNum', 'Thành phố', 'PVV', 'Ngành hàng', 'Nhóm check', 'Vấn đề', 'Giá trị', 'Mô tả', 'Mức độ', 'Ưu tiên', 'Hành động đề xuất']
detail.insert(0, 'STT', range(1, len(detail) + 1)); detail['Trạng thái xử lý'] = 'Chưa xử lý'; detail['Ghi chú PM'] = ''
fz = r['fences']
notes = [
 ('Nguồn dữ liệu', f'Google Sheet đồng bộ từ SurveyToGo mỗi 15 phút (survey Ascend AUDIT 24Nov26), {len(df)} phiếu. QC chạy lại tự động mỗi 15 phút.'),
 ('Ánh xạ cột', 'ID phiếu: ID (kèm SbjNum) · PVV: Int_infor (chuẩn hóa hoa/thường) · Thành phố: S0 · Quận: Q_9 · Cửa hàng: T_S0B_1–3 · SĐT: T_S1_2 · Loại cửa hàng: S2 · Thời gian: VStart/VEnd/Duration'),
 ('Ánh xạ cột', 'Vòng lặp model – Quạt trần: QTk_A1_2/A3/A8/A9 · Quạt hút: QTGk_B1_2/B3/B8/B9 · Máy bơm: MBk_C1_2/C3/C5/C6 (model / loại / số lượng / giá)'),
 ('Mức độ', 'Lỗi xác nhận: sai chắc chắn, phải sửa trước khi chạy bảng. Cần kiểm tra: bất thường thống kê hoặc dấu hiệu, cần PVV/Supervisor xác minh.'),
 ('Logic', 'Tổng % các mục đã chọn = 100 (sai số 0,5); không có % ở mục không chọn; mục đã chọn phải có % – kiểm tra trên 16 cặp câu Q3–Q7, Q13. Số model khai báo khớp số dòng model.'),
 ('Điều kiện lọc', 'Câu con chỉ được trả lời khi câu mẹ chọn đúng mã, và phải trả lời khi câu mẹ chọn: Q3 Quạt → Q4A · Q3 Máy bơm → Q4B, Q5E–Q7F, loop máy bơm · Q4A Quạt trần → Q5A–Q7B, Q13C, loop quạt trần · Q4A Quạt thông gió → Q4C, Q5C–Q7D, loop quạt thông gió · Q13C ốp che → Q13D · Q13C ống ty → Q13E. Luật suy từ cấu trúc dữ liệu (chưa có bảng hỏi đi kèm).'),
 ('Doanh số so với doanh thu', 'Σ(số lượng × giá) các model của ngành hàng so với doanh thu tối đa của khung Q30 × tỉ trọng ngành hàng ở Q3. Vượt quá 3 lần → Cần kiểm tra. Quạt = quạt trần + quạt hút so với tỉ trọng Quạt ở Q3.'),
 ('Loại sản phẩm', 'Model trong loop thuộc loại có tỉ trọng 0 ở Q4B (máy bơm) / Q4C (quạt thông gió) → Cần kiểm tra.'),
 ('Thông tin cửa hàng', 'Diện tích Q1A ngoài 5–1.000 m², số nhân viên Q2 ngoài 1–30, hoặc doanh thu ≥500 triệu nhưng chỉ 1 người bán → Cần kiểm tra.'),
 ('Đơn vị giá', 'Đa số phiếu nhập giá theo nghìn đồng. Giá ≥100.000 coi là nhập theo đồng → Lỗi xác nhận; khi so sánh giá đã quy về nghìn đồng.'),
 ('Ngưỡng giá', f"IQR trên log giá theo ngành hàng (nghìn đ): Quạt trần {fz['Quạt trần'][0]:,.0f}–{fz['Quạt trần'][1]:,.0f} · Quạt hút {fz['Quạt hút'][0]:,.0f}–{fz['Quạt hút'][1]:,.0f} · Máy bơm {fz['Máy bơm'][0]:,.0f}–{fz['Máy bơm'][1]:,.0f}. Cùng model (≥3 quan sát): lệch >50% so với trung vị."),
 ('Ngưỡng số lượng', f"> Q3 + 3×IQR: Quạt trần {fz['Quạt trần_qty']:g} · Quạt hút {fz['Quạt hút_qty']:g} · Máy bơm {fz['Máy bơm_qty']:g}. Số lượng ≥1.000 gần bằng giá → nhập nhầm giá (Lỗi xác nhận)."),
 ('Thông số model', 'Loại/số cánh khác với ≥60% các phiếu cùng model (model có ≥3 phiếu) → Cần kiểm tra.'),
 ('Trùng lặp bổ sung', 'Cửa hàng gần trùng giữa PVV khác nhau: cùng số nhà và tên đường gần giống, hoặc cùng tên và tên đường gần giống. Cùng PVV, cùng SĐT nhưng tên cửa hàng khác hẳn → Cần kiểm tra.'),
 ('Mã ID và tên PVV', 'Chữ số đầu và độ dài ID so với đa số phiếu trong thành phố. Ô tên PVV là số → Lỗi xác nhận; trùng tên đáp viên → Cần kiểm tra. Tên PVV viết khác dấu hoặc hoa/thường trong cùng thành phố được gộp làm một.'),
 ('Bán dự án', 'Q7 có bán cho dự án/nhà thầu nhưng Q6 không có chủ đầu tư, nhà thầu (kể cả dân dụng) hoặc nhà máy → Cần kiểm tra.'),
 ('Model Khác', 'Ghi rõ không có mã số → thiếu mã model. Phần mã giống model có sẵn nhưng khác hãng hoặc cách viết → Cần kiểm tra. Từ 3 model trở lên trong một ngành hàng có cùng một giá → Cần kiểm tra.'),
 ('Loại cửa hàng', 'S2 so với tỉ trọng Q3: chuyên máy bơm nhưng bơm <50%, hoặc bơm/quạt ≥70% nhưng S2 không phải cửa hàng chuyên → Cần kiểm tra.'),
 ('Phiếu đã hủy', 'Phiếu có trạng thái Canceled trên SurveyToGo không tính vào tổng số phiếu và không QC.'),
 ('Trùng lặp', 'So SĐT và tên + số nhà + đường sau chuẩn hóa (bỏ dấu, hạ chữ). Trùng trong cùng PVV = nhập lại, không tính lỗi; chỉ tính trùng giữa PVV khác nhau. Trùng ID luôn là lỗi. '),
 ('Cheating', 'Chỉ là dấu hiệu: cùng PVV mở 2 phiếu chồng giờ ≥5 phút; 2 phiếu giống ≥85% câu trả lời (không tính ô trống và mục không chọn). Không kết luận gian lận. '),
 ('Đã bỏ', 'Theo yêu cầu PM (10/12/2026): bỏ check Thời lượng quá ngắn, Phiếu mở quá lâu và Thiếu loại/số cánh (không phải lỗi). Lý do bỏ 2 check thời lượng: dữ liệu nhập qua web sau khi phỏng vấn nên thời lượng không phản ánh thời gian phỏng vấn thực tế.'),
 ('Xếp loại PVV', 'Đỏ: ≥50% phiếu có lỗi xác nhận, hoặc ≥5 lỗi xác nhận, hoặc ≥3 dấu hiệu cheating. Vàng: có lỗi xác nhận / dấu hiệu cheating / ≥3 điểm cần kiểm tra. Xanh: còn lại.'),
 ('Không kiểm tra', 'GPS và quãng di chuyển (cột GPS trống toàn bộ); ảnh (file không có cột ảnh); bảng hỏi không đi kèm nên ý nghĩa ô số lượng được suy ra từ dữ liệu.'),
 ('Lưu ý', 'SbjNam ≠ ID để mức Cần kiểm tra. Ở dự án Ascend CENSUS check này được bỏ qua – nếu Audit cũng vậy thì lọc bỏ.'),
]
notesT = pd.DataFrame(notes, columns=['Mục', 'Nội dung'])

with pd.ExcelWriter(XL, engine='openpyxl') as w:
    kpi.to_excel(w, sheet_name='Tổng quan', index=False, startrow=3)
    cityT.to_excel(w, sheet_name='Tổng quan', index=False, startrow=len(kpi) + 7)
    pvT.to_excel(w, sheet_name='Theo PVV', index=False, startrow=3)
    detail.to_excel(w, sheet_name='Chi tiết vấn đề', index=False, startrow=3)
    (C.rename(columns={'City': 'Thành phố', 'Loai': 'Dấu hiệu', 'BangChung': 'Bằng chứng'}) if len(C) else pd.DataFrame({'Ghi chú': ['Không có']})).to_excel(w, sheet_name='Dấu hiệu cheating', index=False, startrow=3)
    notesT.to_excel(w, sheet_name='Phương pháp', index=False, startrow=3)

wb = load_workbook(XL)
NAVY = '1F2A44'
hdr = PatternFill('solid', fgColor=NAVY); hf = Font(bold=True, color='FFFFFF', name='Arial', size=10)
base = Font(name='Arial', size=10); thin = Side(style='thin', color='D9DDE3')
fills = {'Lỗi xác nhận': ('FBE3E3', '9B1C1C'), 'Cần kiểm tra': ('FEF3C7', '854D0E'), 'Đỏ': ('FBE3E3', '9B1C1C'), 'Vàng': ('FEF3C7', '854D0E'), 'Xanh': ('DCFCE7', '166534'),
         'Cao': ('FBE3E3', '9B1C1C'), 'Trung bình': ('FEF3C7', '854D0E'), 'Thấp': ('EEF2F7', '374151')}
titles = {'Tổng quan': 'Tổng quan chất lượng dữ liệu', 
          'Theo PVV': 'Bảng đánh giá PVV', 'Chi tiết vấn đề': 'Chi tiết vấn đề – mỗi dòng một vấn đề; cột Trạng thái xử lý / Ghi chú PM để cập nhật',
          'Dấu hiệu cheating': 'Dấu hiệu cheating – chỉ để back-check, không kết luận gian lận', 'Phương pháp': 'Phương pháp, quy tắc và ngưỡng'}
pct_cols = {'% phiếu có lỗi', '% phiếu sạch'}
for ws in wb.worksheets:
    ws['A2'] = f'QC Ascend AUDIT 24Nov26 · {titles[ws.title]}'; ws['A2'].font = Font(name='Arial', size=13, bold=True, color=NAVY)
    ws['A3'] = 'Rubiktop Market Research · QC ngày ' + NOW.strftime('%d/%m/%Y'); ws['A3'].font = Font(name='Arial', size=9, color='6B7280')
    ws.sheet_view.showGridLines = False
    hdr_rows = []
    for row in ws.iter_rows(min_row=4):
        vals = [c.value for c in row]
        if vals[0] in ('Chỉ số', 'Thành phố', 'Ưu tiên', 'Xếp loại', 'STT', 'PVV', 'Mục', 'Ghi chú'):
            hdr_rows.append(row[0].row)
    for row in ws.iter_rows(min_row=4):
        is_h = row[0].row in hdr_rows
        for c in row:
            if c.value is None: continue
            c.font = hf if is_h else base
            c.alignment = Alignment(wrap_text=True, vertical='center' if is_h else 'top')
            c.border = Border(bottom=thin)
            if is_h: c.fill = hdr
    # header-based formats
    for hr in hdr_rows:
        heads = {c.value: c.column for c in ws[hr] if c.value}
        for row in ws.iter_rows(min_row=hr + 1):
            if row[0].value is None or row[0].row in hdr_rows: break
            for h, col in heads.items():
                c = row[col - 1]
                if h in pct_cols: c.number_format = '0%'
                if h in ('Mức độ', 'Xếp loại', 'Ưu tiên') and c.value:
                    k = str(c.value).split(' –')[0]
                    if k in fills:
                        c.fill = PatternFill('solid', fgColor=fills[k][0]); c.font = Font(name='Arial', size=10, bold=True, color=fills[k][1])
    widths = {'Mô tả': 46, 'Hành động đề xuất': 48, 'Giá trị': 44, 'Bằng chứng': 70, 'Nội dung': 120, 'Vấn đề': 32, 'Vấn đề chính': 32, 'Ghi chú PM': 24, 'Giá trị ': 40}
    if hdr_rows:
        for c in ws[hdr_rows[-1]] if ws.title != 'Tổng quan' else ws[hdr_rows[0]]:
            pass
    for col in ws.columns:
        L = get_column_letter(col[0].column)
        head = next((c.value for c in col if c.row in hdr_rows and c.value), None)
        mx = max((len(str(c.value)) for c in col if c.value is not None and c.row > 3), default=8)
        ws.column_dimensions[L].width = widths.get(head, min(max(10, mx * 1.05), 30))
    if hdr_rows and ws.title not in ('Tổng quan',):
        ws.freeze_panes = ws.cell(row=hdr_rows[0] + 1, column=1)
        ws.auto_filter.ref = f'A{hdr_rows[0]}:{get_column_letter(ws.max_column)}{ws.max_row}'
ws = wb['Chi tiết vấn đề']
from openpyxl.worksheet.datavalidation import DataValidation
col = [c.value for c in ws[4]].index('Trạng thái xử lý') + 1
dv = DataValidation(type='list', formula1='"Chưa xử lý,Đang xác minh,Đã sửa,Giữ nguyên,Loại phiếu"', allow_blank=True)
ws.add_data_validation(dv); dv.add(f'{get_column_letter(col)}5:{get_column_letter(col)}{ws.max_row}')
from openpyxl.drawing.image import Image as XLImage
for ws in wb.worksheets:
    img = XLImage(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'logo.png')); img.width, img.height = 160, 31
    ws.add_image(img, 'A1'); ws.row_dimensions[1].height = 30
wb.save(XL)

# ---- HTML payload
data = dict(iv=iv.to_dict('records'),
            iss=iss[['id', 'sbj', 'city', 'pvv', 'cat', 'grp', 'chk', 'val', 'why', 'sev', 'pri', 'act', 'own', 'date']].to_dict('records'),
            cheat=C.rename(columns={'City': 'city', 'Loai': 'kind', 'BangChung': 'ev', 'PVV': 'pvv', 'ID': 'id'}).to_dict('records'),
            notes=[dict(k=a, v=b) for a, b in notes], med=round(float(r['med']), 0), updated=NOW.strftime('%H:%M %d/%m/%Y'))
json.dump(data, open('payload.json', 'w'), ensure_ascii=False, default=str)
print(XL, len(detail), len(conf), len(rev), n_iv_conf, N)
print(pvT[['Xếp loại', 'PVV', 'Số phiếu', 'Lỗi xác nhận', '% phiếu có lỗi']].head(10).to_string())
