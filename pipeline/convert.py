"""Chuyển dữ liệu Google Sheet (Data_Label, do script syncSTG_AscendAudit.gs ghi) về đúng
cấu trúc file export SurveyToGo mà bộ QC đang dùng.
Dùng: python3 convert.py <Data_Label.csv> <Data_Code.csv> <columns.json> <out.xlsx>
columns.json = danh sách cột theo đúng thứ tự của file export (lấy một lần từ file export gốc)."""
import sys, json, re
import pandas as pd, numpy as np

src, codefile, colfile, out = sys.argv[1:5]
COLS = json.load(open(colfile, encoding='utf-8'))
s = pd.read_csv(src, dtype=str, keep_default_na=False)
k = pd.read_csv(codefile, dtype=str, keep_default_na=False).set_index('SubjectNum').reindex(s['SubjectNum'])
for c in k.columns:
    if c not in ('SubjectNum',) and ' | ' not in c and not c.endswith('(khác)'):
        s[c + '__code'] = k[c].values

# Sheet: "Q | T_x" -> "T_x"
ren = {c: c.split(' | ', 1)[1] for c in s.columns if ' | ' in c}
s = s.rename(columns=ren)
have = set(s.columns)
# Phiếu đã hủy trên STG (Status = Canceled) không đưa vào QC
s = s[s['Status'] != 'Canceled'].reset_index(drop=True)
# Gộp các cách viết khác nhau của cùng một PVV trong cùng thành phố (hoa/thường, dấu, khoảng trắng) về cách viết nhiều nhất
import unicodedata
def _plain(v):
    v = unicodedata.normalize('NFD', ' '.join(str(v).lower().replace('đ', 'd').split()))
    return ''.join(ch for ch in v if unicodedata.category(ch) != 'Mn')
_nm = s['Int_infor'].apply(lambda v: ' '.join(w.capitalize() for w in unicodedata.normalize('NFC', str(v)).split()))
_top = _nm.groupby([s['S0'], _nm.map(_plain)]).agg(lambda v: v.value_counts().index[0])
s['Int_infor'] = [_top[(c, _plain(n))] for c, n in zip(s['S0'], _nm)]

def split_ans(v):
    return [x.strip() for x in str(v).split('; ')] if str(v).strip() else []

def multi(qname, k):
    """A_<Q>_k: nhãn nếu chọn mã k, '0' nếu không chọn, rỗng nếu câu không được hỏi."""
    lab = s.get(qname)
    code = s.get(qname + '__code')
    if lab is None:
        return pd.Series([np.nan] * len(s))
    res = []
    for L, C in zip(lab, code if code is not None else [''] * len(s)):
        if not str(L).strip():
            res.append(np.nan); continue
        cs, ls = split_ans(C), split_ans(L)
        if str(k) in cs:
            i = cs.index(str(k)); res.append(ls[i] if len(ls) == len(cs) else ls[min(i, len(ls) - 1)])
        else:
            res.append('0')
    return pd.Series(res)

out_df = {}
for i, c in enumerate(COLS):
    m = re.match(r'^A_(.+)_(\d+)$', c)
    if c in have and not c.endswith('__code'):
        out_df[c] = s[c]
    elif m and m.group(1) in have:
        out_df[c] = multi(m.group(1), m.group(2))
    elif re.match(r'^S_(.+)_(\d+)$', c) and re.match(r'^S_(.+)_(\d+)$', c).group(1) + ' (khác)' in have:
        q, kk = re.match(r'^S_(.+)_(\d+)$', c).groups()
        chosen = s.get(q + '__code', pd.Series([''] * len(s))).apply(lambda v: kk in split_ans(v))
        out_df[c] = s[q + ' (khác)'].where(chosen, np.nan)   # chỉ gán ghi rõ cho đúng mã "Khác" đã chọn
    elif re.match(r'^Q_\d+_S$', c) and i > 0 and COLS[i - 1] + ' (khác)' in have:
        out_df[c] = s[COLS[i - 1] + ' (khác)']
    else:
        out_df[c] = pd.Series([np.nan] * len(s))
df = pd.DataFrame(out_df)
df['SbjNum'] = s['SubjectNum']

# giờ: Sheet lưu UTC -> giờ Việt Nam như file export; Duration = VEnd - VStart
for c in ('VStart', 'VEnd'):
    t = pd.to_datetime(s[c], utc=True, errors='coerce') + pd.Timedelta(hours=7)
    df[c] = t.dt.strftime('%Y-%m-%d %H:%M:%S')
d = pd.to_datetime(df['VEnd']) - pd.to_datetime(df['VStart'])
def fmt(x):
    if pd.isna(x): return np.nan
    sec = int(x.total_seconds()); dd, sec = divmod(sec, 86400); h, sec = divmod(sec, 3600); mi, se = divmod(sec, 60)
    return (f'{dd}.' if dd else '') + f'{h:02d}:{mi:02d}:{se:02d}'
df['Duration'] = d.apply(fmt)

df = df.replace('', np.nan)
# cột toàn số -> kiểu số (giống khi đọc file export)
for c in df.columns:
    v = df[c].dropna()
    if len(v) and c not in ('VStart', 'VEnd', 'Duration'):
        n = pd.to_numeric(v, errors='coerce')
        if n.notna().all():
            df[c] = pd.to_numeric(df[c], errors='coerce')
df.to_excel(out, index=False)
print(f'{len(df)} phiếu, {len(df.columns)} cột -> {out}')
