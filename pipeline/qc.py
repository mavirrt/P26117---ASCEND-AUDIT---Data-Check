import pandas as pd, numpy as np, re, unicodedata, json, sys
from itertools import combinations

SRC = sys.argv[1]
df = pd.read_excel(SRC).copy()
cols = list(df.columns)

def norm(s):
    s = str(s).lower().strip()
    s = s.replace('đ', 'd')
    s = unicodedata.normalize('NFD', s)
    s = ''.join(ch for ch in s if unicodedata.category(ch) != 'Mn')
    s = re.sub(r'[^a-z0-9]+', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()

def blank(v):
    return pd.isna(v) or str(v).strip() in ('', 'nan')

def sel(v):
    return not blank(v) and str(v).strip() not in ('0', '0.0')

def num(v):
    try:
        return float(v)
    except Exception:
        return np.nan

df['PVV'] = df['Int_infor'].astype(str).str.strip().apply(lambda s: ' '.join(w.capitalize() for w in s.split()))
df['City'] = df['S0'].astype(str).str.strip()
df['IDs'] = df['ID'].astype(str)

errs = []
def add(r, group, check, value, reason, level='Chắc chắn'):
    errs.append(dict(ID=r['IDs'], SbjNum=r['SbjNum'], PVV=r['PVV'], City=r['City'], Nhom=group,
                     Check=check, GiaTri=str(value)[:200], LyDo=reason, MucDo=level))

# ---------------- A. Logic ----------------
share_pairs = [
    ('A_Q3_1_', 'T_Q3_2_', 'Q3 Cơ cấu doanh thu ngành hàng'),
    ('A_Q4A_1_', 'T_Q4A_2_', 'Q4A Cơ cấu loại quạt'),
    ('A_Q4B_1_', 'T_Q4B_2_', 'Q4B Cơ cấu loại máy bơm'),
    ('A_Q4C_1_', 'T_Q4C_2_', 'Q4C Cơ cấu quạt thông gió'),
    ('A_Q5A_', 'T_Q5B_', 'Q5A/B Nguồn nhập – quạt trần'),
    ('A_Q6A_', 'T_Q6B_', 'Q6A/B Khách hàng – quạt trần'),
    ('A_Q7A_', 'T_Q7B_', 'Q7A/B Kênh bán – quạt trần'),
    ('A_Q13C_', 'T_Q13CC_', 'Q13C Loại quạt trần (ốp che/ống ty)'),
    ('A_Q13D_', 'T_Q13DD_', 'Q13D Kích thước ốp che'),
    ('A_Q13E_', 'T_Q13EE_', 'Q13E Chiều dài ống ty'),
    ('A_Q5C_', 'T_Q5D_', 'Q5C/D Nguồn nhập – quạt hút'),
    ('A_Q6C_', 'T_Q6D_', 'Q6C/D Khách hàng – quạt hút'),
    ('A_Q7C_', 'T_Q7D_', 'Q7C/D Kênh bán – quạt hút'),
    ('A_Q5E_', 'T_Q5F_', 'Q5E/F Nguồn nhập – máy bơm'),
    ('A_Q6E_', 'T_Q6F_', 'Q6E/F Khách hàng – máy bơm'),
    ('A_Q7E_', 'T_Q7F_', 'Q7E/F Kênh bán – máy bơm'),
]
for _, r in df.iterrows():
    for a, t, name in share_pairs:
        acols = [c for c in cols if c.startswith(a) and c[len(a):].isdigit()]
        if not acols or all(blank(r[c]) for c in acols):
            continue
        tot = 0; bad_un = []; miss = []
        for c in acols:
            k = c[len(a):]; tc = t + k
            v = num(r[tc]) if tc in cols else np.nan
            if sel(r[c]):
                if np.isnan(v) or v == 0:
                    miss.append(k)
                else:
                    tot += v
            else:
                if not np.isnan(v) and v != 0:
                    bad_un.append(f'{k}={v:g}'); tot += v
        if abs(tot - 100) > 0.5:
            add(r, 'A. Logic', 'Tổng % ≠ 100', f'{name}: tổng={tot:g}', 'Tổng tỉ trọng các lựa chọn phải bằng 100%')
        if bad_un:
            add(r, 'A. Logic', '% cho mục không chọn', f'{name}: {", ".join(bad_un)}', 'Có tỉ trọng cho mục không được chọn')
        if miss:
            add(r, 'A. Logic', 'Chọn nhưng thiếu %', f'{name}: mã {", ".join(miss)}', 'Mục đã chọn nhưng tỉ trọng trống/0')

    # S2 other without spec
    if 'Khác' in str(r['S2']) and blank(r.get('Q_17_S')):
        add(r, 'A. Logic', 'Chọn "Khác" không ghi rõ', 'S2 = Khác', 'Loại cửa hàng chọn Khác nhưng không ghi rõ (Q_17_S trống) – cần kiểm tra lại có phải loại đã có trong danh sách', 'Nghi ngờ')
    if sel(r.get('A_Q4B_1_96')) and blank(r.get('S_Q4B_1_96')):
        add(r, 'A. Logic', 'Chọn "Khác" không ghi rõ', 'Q4B = Khác', 'Loại máy bơm Khác không ghi rõ')
    if sel(r.get('A_Q3_1_8')) and blank(r.get('S_Q3_1_8')):
        add(r, 'A. Logic', 'Chọn "Khác" không ghi rõ', 'Q3 = Khác 2', 'Ngành hàng Khác 2 không ghi rõ')
    # time
    try:
        if pd.to_datetime(r['VEnd']) < pd.to_datetime(r['VStart']):
            add(r, 'A. Logic', 'Thời gian vô lý', f"{r['VStart']} → {r['VEnd']}", 'Kết thúc trước bắt đầu')
    except Exception:
        pass
    if str(r['SbjNam']) != r['IDs']:
        add(r, 'A. Logic', 'SbjNam ≠ ID', f"SbjNam={str(r['SbjNam'])[:40]} / ID={r['IDs']}", 'Mã phiếu nhập khác ID', 'Nghi ngờ')


# ---------------- A. Điều kiện lọc (routing) ----------------
# Luật suy từ cấu trúc bảng hỏi: câu con chỉ hỏi khi câu mẹ chọn đúng mã.
def anyans(r, pref):
    cs = [c for c in cols if c.startswith(pref)]
    return any(not blank(r[c]) for c in cs)
ROUTES = [  # (điều kiện, tên điều kiện, [tiền tố cột câu con], tên câu con)
    ('A_Q3_1_3', 'Q3 có bán Quạt', ['A_Q4A_1_'], 'Q4A'),
    ('A_Q3_1_4', 'Q3 có bán Máy bơm', ['A_Q4B_1_', 'A_Q5E_', 'A_Q6E_', 'A_Q7E_', 'MB_TOTAL_SL'], 'Q4B, Q5E–Q7F, số model máy bơm'),
    ('A_Q4A_1_1', 'Q4A có Quạt trần', ['A_Q5A_', 'A_Q6A_', 'A_Q7A_', 'A_Q13C_', 'QT_TOTAL_SL'], 'Q5A–Q7B, Q13C, số model quạt trần'),
    ('A_Q4A_1_5', 'Q4A có Quạt thông gió', ['A_Q4C_1_', 'A_Q5C_', 'A_Q6C_', 'A_Q7C_', 'QTG_TOTAL_SL'], 'Q4C, Q5C–Q7D, số model quạt thông gió'),
    ('A_Q13C_1', 'Q13C có quạt ốp che', ['A_Q13D_'], 'Q13D'),
    ('A_Q13C_2', 'Q13C có quạt ống ty', ['A_Q13E_'], 'Q13E'),
]
for _, r in df.iterrows():
    for cond, cname, kids, kname in ROUTES:
        if cond not in cols:
            continue
        parent_asked = not blank(r[cond])
        on = sel(r[cond])
        for pref in kids:
            has = anyans(r, pref)
            q = pref.rstrip('_').replace('A_', '')
            if parent_asked and not on and has:
                add(r, 'A. Logic', 'Trả lời sai điều kiện lọc', f'{q} có trả lời', f'{cname} = không, nhưng vẫn trả lời {q}')
            if on and not has:
                add(r, 'A. Logic', 'Thiếu câu theo điều kiện lọc', f'{q} trống', f'{cname} = có, nhưng {q} bỏ trống')
    # có bán máy bơm/quạt nhưng khai 0 model
    for cond, totc, cat in [('A_Q3_1_4', 'MB_TOTAL_SL', 'máy bơm'), ('A_Q4A_1_1', 'QT_TOTAL_SL', 'quạt trần'), ('A_Q4A_1_5', 'QTG_TOTAL_SL', 'quạt thông gió')]:
        if cond in cols and sel(r[cond]) and num(r.get(totc)) == 0:
            add(r, 'A. Logic', 'Có bán nhưng khai 0 model', f'{totc}=0', f'Cửa hàng có bán {cat} nhưng không liệt kê model nào', 'Nghi ngờ')

# ---------------- product loops ----------------
loops = [('Quạt trần', 'QT', 'A1_2', 'A3', 'A8', 'A9', 'QT_TOTAL_SL'),
         ('Quạt hút', 'QTG', 'B1_2', 'B3', 'B8', 'B9', 'QTG_TOTAL_SL'),
         ('Máy bơm', 'MB', 'C1_2', 'C3', 'C5', 'C6', 'MB_TOTAL_SL')]
items = []
for cat, p, mc, tc, qc, pc, totc in loops:
    k = 1
    while f'{p}{k}_{mc}' in cols:
        m = f'{p}{k}_{mc}'; t = f'{p}{k}_{tc}'
        mspec = cols[cols.index(m) + 1]
        tspec = cols[cols.index(t) + 1] if t in cols else None
        for idx, r in df.iterrows():
            if blank(r[m]) or str(r[m]) == '0':
                continue
            items.append(dict(row=idx, ID=r['IDs'], PVV=r['PVV'], City=r['City'], nganh=cat, k=k,
                              model=str(r[m]).strip(), mspec='' if blank(r[mspec]) else str(r[mspec]).strip(),
                              type=None if (t not in cols or blank(r[t])) else str(r[t]).strip(),
                              tspec='' if (tspec is None or blank(r[tspec])) else str(r[tspec]).strip(),
                              qty=num(r[f'{p}{k}_{qc}']), price=num(r[f'{p}{k}_{pc}'])))
        k += 1
it = pd.DataFrame(items)
it['type'] = it['type'].where(it['type'].notna(), '')
it['is_other'] = it.model.str.startswith('Khác')
it['model_key'] = np.where(it.is_other, it.mspec.apply(norm), it.model.apply(norm))

for idx, r in df.iterrows():
    for cat, p, mc, tc, qc, pc, totc in loops:
        if blank(r[totc]):
            continue
        n = (it[(it.row == idx) & (it.nganh == cat)]).shape[0]
        if int(num(r[totc])) != n:
            add(r, 'A. Logic', 'Tổng số model ≠ số dòng model', f'{cat}: {totc}={r[totc]:g}, đã liệt kê {n}', 'Số model khai báo không khớp số model nhập')

for _, x in it.iterrows():
    r = df.loc[x.row]
    lab = f'{x.nganh} #{x.k} ({x.model}{" – " + x.mspec if x.mspec else ""})'
    if x.is_other and not x.mspec:
        add(r, 'A. Logic', 'Chọn "Khác" không ghi rõ', lab, 'Model Khác không ghi rõ tên')
    if x.type and ('Ghi rõ' in x.type or 'ghi rõ' in x.type) and not x.tspec:
        add(r, 'A. Logic', 'Chọn "Khác" không ghi rõ', f'{lab}: {x.type}', 'Loại/số cánh chọn mục ghi rõ nhưng trống')
    if x.nganh == 'Quạt trần' and x.type and x.type.startswith('1.') and x.tspec:
        d = re.findall(r'\d+', x.tspec)
        if d and int(d[0]) < 6:
            add(r, 'A. Logic', 'Số cánh mâu thuẫn', f'{lab}: chọn "≥6 cánh", ghi rõ "{x.tspec}"', 'Chọn từ 6 cánh trở lên nhưng ghi rõ dưới 6 cánh')
    # Đã bỏ theo yêu cầu PM: 'Thiếu loại/số cánh' không phải lỗi
    if np.isnan(x.qty) or np.isnan(x.price):
        add(r, 'A. Logic', 'Thiếu số lượng/giá', lab, 'Model thiếu số lượng hoặc giá')

# duplicate model inside a store
for (rid, cat, mk), g in it.groupby(['row', 'nganh', 'model_key']):
    if len(g) > 1 and mk:
        add(df.loc[rid], 'A. Logic', 'Model lặp trong cùng cửa hàng', f'{cat}: {g.model.iloc[0]} {g.mspec.iloc[0]} ×{len(g)}', 'Cùng một model nhập nhiều lần trong một phiếu')

# ---------------- B. Thực tế ----------------
it['price_k'] = np.where(it.price >= 100000, it.price / 1000, it.price)   # nghìn đồng
it['unit_err'] = it.price >= 100000
for _, x in it.iterrows():
    r = df.loc[x.row]
    lab = f'{x.nganh} #{x.k} ({x.model}{" – " + x.mspec if x.mspec else ""})'
    if x.unit_err:
        add(r, 'B. Thực tế', 'Sai đơn vị giá', f'{lab}: giá={x.price:,.0f}', f'Phần lớn phiếu nhập giá theo nghìn đồng; giá này nhập theo đồng (≈{x.price_k:,.0f} nghìn)')
    if x.qty >= 1000:
        add(r, 'B. Thực tế', 'Số lượng là giá nhập nhầm', f'{lab}: SL={x.qty:,.0f}, giá={x.price:,.0f}', 'Số lượng ≥1000 và gần bằng giá – nhập nhầm giá vào ô số lượng')

# price outlier vs same model
for (cat, mk), g in it[it.model_key != ''].groupby(['nganh', 'model_key']):
    if len(g) < 3:
        continue
    med = g.price_k.median()
    for _, x in g.iterrows():
        dev = x.price_k / med - 1
        if abs(dev) > 0.5:
            add(df.loc[x.row], 'B. Thực tế', 'Giá lệch so với cùng model', f'{x.nganh}: {x.model} {x.mspec} giá={x.price_k:,.0f}k; trung vị model={med:,.0f}k (n={len(g)})', f'Lệch {dev:+.0%} so với trung vị cùng model', 'Nghi ngờ')
# price outlier vs category (log IQR)
fences = {}
for cat, g in it.groupby('nganh'):
    lp = np.log(g.price_k)
    q1, q3 = lp.quantile(.25), lp.quantile(.75); iqr = q3 - q1
    lo, hi = np.exp(q1 - 1.5 * iqr), np.exp(q3 + 1.5 * iqr)
    fences[cat] = (lo, hi)
    for _, x in g.iterrows():
        if x.price_k < lo or x.price_k > hi:
            add(df.loc[x.row], 'B. Thực tế', 'Giá ngoài vùng hợp lý của ngành hàng', f'{x.nganh}: {x.model} {x.mspec} giá={x.price_k:,.0f}k', f'Ngoài khoảng {lo:,.0f}k–{hi:,.0f}k (IQR log, cùng ngành hàng)', 'Nghi ngờ')
    qv = g.qty[g.qty < 1000]
    q1, q3 = qv.quantile(.25), qv.quantile(.75); hiq = q3 + 3 * (q3 - q1)
    fences[cat + '_qty'] = hiq
    for _, x in g.iterrows():
        if hiq < x.qty < 1000:
            add(df.loc[x.row], 'B. Thực tế', 'Số lượng bất thường', f'{x.nganh}: {x.model} {x.mspec} SL={x.qty:g}', f'Cao hơn ngưỡng {hiq:g} (Q3+3×IQR)', 'Nghi ngờ')

# model-blade/type consistency
for (cat, mk), g in it[(~it.is_other) & (it.type != '')].groupby(['nganh', 'model_key']):
    vc = g.type.value_counts()
    if len(g) >= 3 and len(vc) > 1 and vc.iloc[0] / len(g) >= 0.6:
        maj = vc.index[0]
        for _, x in g[g.type != maj].iterrows():
            add(df.loc[x.row], 'B. Thực tế', 'Loại/số cánh khác các cửa hàng khác', f'{x.nganh}: {x.model} = "{x.type}"', f'{vc.iloc[0]}/{len(g)} phiếu ghi "{maj}"', 'Nghi ngờ')

# other text that matches a coded model
coded = {}
for m in it[~it.is_other].model.unique():
    coded[norm(m).replace(' ', '')] = m
for _, x in it[it.is_other & (it.mspec != '')].iterrows():
    key = norm(x.mspec).replace(' ', '')
    if key in coded:
        add(df.loc[x.row], 'B. Thực tế', 'Model "Khác" trùng model có sẵn', f'{x.nganh}: ghi rõ "{x.mspec}"', f'Nên chọn mã có sẵn "{coded[key]}"', 'Chắc chắn')

# district vs city
valid = {
 'HÀ NỘI': ['ba dinh','hoan kiem','tay ho','long bien','cau giay','dong da','hai ba trung','hoang mai','thanh xuan','nam tu liem','bac tu liem','ha dong','son tay','ba vi','phuc tho','dan phuong','hoai duc','quoc oai','thach that','chuong my','thanh oai','thuong tin','phu xuyen','ung hoa','my duc','soc son','dong anh','gia lam','me linh','thanh tri'],
 'HẢI PHÒNG': ['hong bang','ngo quyen','le chan','hai an','kien an','do son','duong kinh','an duong','thuy nguyen','an lao','kien thuy','tien lang','vinh bao','cat hai','bach long vi'],
 'ĐÀ NẴNG': ['hai chau','thanh khe','son tra','ngu hanh son','lien chieu','cam le','hoa vang','hoang sa'],
 'CẦN THƠ': ['ninh kieu','binh thuy','cai rang','o mon','thot not','phong dien','co do','thoi lai','vinh thanh'],
 'TP. HỒ CHÍ MINH': ['quan 1','quan 3','quan 4','quan 5','quan 6','quan 7','quan 8','quan 10','quan 11','quan 12','binh tan','binh thanh','go vap','phu nhuan','tan binh','tan phu','thu duc','quan 9','quan 2','binh chanh','hoc mon','cu chi','nha be','can gio'],
}
for _, r in df.iterrows():
    d = norm(r['Q_9'])
    if r['City'] in valid:
        ok = any(v == d or d.endswith(' ' + v) for v in valid[r['City']])
        if not ok:
            add(r, 'B. Thực tế', 'Quận/huyện không khớp thành phố', f"{r['City']} / Q_9='{r['Q_9']}' / phường '{r['Q_11']}'", 'Sai chính tả hoặc không thuộc tỉnh/thành đã chọn', 'Nghi ngờ')
    # pump specialist with low pump share
    if 'chuyên máy bơm' in str(r['S2']):
        v = num(r['T_Q3_2_4'])
        if np.isnan(v) or v < 50:
            add(r, 'B. Thực tế', 'Loại cửa hàng mâu thuẫn cơ cấu', f'S2={r["S2"]}, % máy bơm={v}', 'Cửa hàng chuyên máy bơm nhưng máy bơm < 50% doanh thu', 'Nghi ngờ')
    ph = str(r['T_S1_2']).split('.')[0]
    if not re.fullmatch(r'[35789]\d{8}', ph):
        add(r, 'B. Thực tế', 'SĐT không hợp lệ', ph, 'SĐT di động không đúng định dạng 10 số', 'Nghi ngờ')


# ---- Doanh số model so với doanh thu khai báo (Q30 × tỉ trọng Q3)
def rev_upper(v):
    t = str(v).lower().replace(',', '').replace('.', '')
    if 'trên' in t:
        return np.nan
    vals = [float(n) * {'tỷ': 1e9, 'triệu': 1e6}.get(u, 1) for n, u in re.findall(r'(\d+)\s*(tỷ|triệu)?', t)]
    return max(vals) if vals else np.nan
it['val'] = it.qty * it.price_k * 1000
CATS = [('Máy bơm', ['Máy bơm'], 'T_Q3_2_4'), ('Quạt', ['Quạt trần', 'Quạt hút'], 'T_Q3_2_3')]
for idx, r in df.iterrows():
    up = rev_upper(r.get('Q30'))
    if np.isnan(up):
        continue
    for name, ng, sc in CATS:
        share = num(r.get(sc))
        v = it[(it.row == idx) & it.nganh.isin(ng)].val.sum()
        if np.isnan(share) or share <= 0 or v <= 0:
            continue
        cap = up * share / 100
        if v > 3 * cap:
            add(r, 'B. Thực tế', 'Doanh số model vượt doanh thu khai báo',
                f'{name}: Σ SL×giá = {v/1e6:,.0f} triệu; Q30 tối đa {up/1e6:,.0f} triệu × {share:g}% = {cap/1e6:,.0f} triệu',
                f'Doanh số các model {name.lower()} gấp {v/cap:.1f} lần doanh thu ngành hàng tối đa theo Q30 – kiểm tra SL, giá, Q30 hoặc tỉ trọng Q3', 'Nghi ngờ')

# ---- Loại sản phẩm trong loop phải có tỉ trọng ở Q4B/Q4C
TYPE_MAP = [  # (ngành, tiền tố mã loại trong loop, cột tỉ trọng chấp nhận, tên câu)
    ('Máy bơm', '3.', ['T_Q4B_2_2', 'T_Q4B_2_3'], 'Q4B (tăng áp cơ/điện tử)'),
    ('Máy bơm', '4.', ['T_Q4B_2_4'], 'Q4B (ly tâm)'),
    ('Quạt hút', '1.', ['T_Q4C_2_1', 'T_Q4C_2_3'], 'Q4C (âm trần)'),
    ('Quạt hút', '2.', ['T_Q4C_2_2'], 'Q4C (gắn tường)'),
    ('Quạt hút', '4.', ['T_Q4C_2_4'], 'Q4C (nối ống)'),
]
for (rid, ng), g in it.groupby(['row', 'nganh']):
    r = df.loc[rid]
    for cat, pre, scs, qname in TYPE_MAP:
        if ng != cat or not any(scs[0][:-2] in c for c in cols):
            continue
        hit = g[g.type.str.startswith(pre)]
        if len(hit) and all(np.isnan(num(r.get(c))) or num(r.get(c)) == 0 for c in scs if c in cols):
            add(r, 'B. Thực tế', 'Loại model không khớp cơ cấu loại',
                f'{cat}: {len(hit)} model loại "{hit.type.iloc[0]}"', f'Có bán loại này nhưng tỉ trọng {qname} = 0', 'Nghi ngờ')

# ---- Thông tin cửa hàng bất thường
for c, lo, hi, name in [('Q1A', 5, 1000, 'Diện tích'), ('Q2', 1, 30, 'Số nhân viên')]:
    if c not in cols: continue
    for _, r in df.iterrows():
        v = num(r[c])
        if not np.isnan(v) and (v < lo or v > hi):
            add(r, 'B. Thực tế', 'Thông tin cửa hàng bất thường', f'{name} ({c}) = {v:g}', f'Ngoài khoảng hợp lý {lo}–{hi}', 'Nghi ngờ')
for _, r in df.iterrows():
    up = rev_upper(r.get('Q30')); n2 = num(r.get('Q2'))
    if not np.isnan(up) and up >= 1e9 and not np.isnan(n2) and n2 <= 1:
        add(r, 'B. Thực tế', 'Thông tin cửa hàng bất thường', f'Q30={r["Q30"]}, Q2={n2:g}', 'Doanh thu từ 500 triệu/tháng trở lên nhưng chỉ 1 người bán', 'Nghi ngờ')

# ---------------- C. Trùng lặp ----------------
dups = []
df['store_key'] = (df['T_S0B_1'].apply(norm) + '|' + df['T_S0B_2'].apply(norm) + '|' + df['T_S0B_3'].apply(norm))
df['phone'] = df['T_S1_2'].astype(str).str.split('.').str[0]
for key, label in [('phone', 'SĐT'), ('store_key', 'Tên + địa chỉ')]:
    for v, g in df.groupby(key):
        if len(g) < 2:
            continue
        pv = g.PVV.nunique()
        ids = ', '.join(g.IDs + ' (' + g.PVV + ')')
        if pv > 1:
            for _, r in g.iterrows():
                add(r, 'C. Trùng lặp', f'Trùng {label} giữa PVV khác nhau', f'{label}={v}', f'Trùng với: {ids}')
        else:
            dups.append(dict(Loai=label, GiaTri=v, PVV=g.PVV.iloc[0], IDs=', '.join(g.IDs), GhiChu='Cùng PVV – coi là nhập lại, không tính lỗi'))

for v, g in df.groupby('IDs'):
    if len(g) > 1:
        info = '; '.join(f"SbjNum {a} – {b} – {c}" for a, b, c in zip(g.SbjNum, g.PVV, g.T_S0B_1))
        for _, r in g.iterrows():
            add(r, 'C. Trùng lặp', 'Trùng ID', f'ID={v} ×{len(g)}', f'Hai phiếu cùng ID: {info}')

# answer-vector similarity
ans_cols = [c for c in cols[cols.index('S2'):] if df[c].notna().any()]
A = df[ans_cols].astype(str).replace({'nan': ''})
sim_pairs = []
for i, j in combinations(range(len(df)), 2):
    a, b = A.iloc[i].values, A.iloc[j].values
    mask = (a != '') | (b != '')
    if mask.sum() < 40:
        continue
    s = (a[mask] == b[mask]).mean()
    if s >= 0.85:
        sim_pairs.append((i, j, s))

# ---------------- D. Cheating ----------------
def dur_min(v):
    s = str(v)
    m = re.match(r'(?:(\d+)\.)?(\d+):(\d+):(\d+)', s)
    if not m:
        return np.nan
    d = int(m.group(1) or 0)
    return d * 1440 + int(m.group(2)) * 60 + int(m.group(3)) + int(m.group(4)) / 60
df['dur'] = df['Duration'].apply(dur_min)
med = df['dur'].median()
cheat = []
# (Bỏ check thời lượng quá ngắn / phiếu mở quá lâu theo yêu cầu PM 10/12/2026)
# overlapping per PVV
for pvv, g in df.sort_values('VStart').groupby('PVV'):
    g = g.sort_values('VStart')
    rows = list(g.itertuples())
    for a, b in zip(rows, rows[1:]):
        if b.dur <= 600 and a.dur <= 600 and pd.to_datetime(b.VStart) < pd.to_datetime(a.VEnd):
            ov = (pd.to_datetime(a.VEnd) - pd.to_datetime(b.VStart)).total_seconds() / 60
            if ov >= 5:
                rr = df[df.IDs == b.IDs].iloc[0]
                add(rr, 'D. Nghi cheating', 'Chồng giờ với phiếu khác', f'{a.IDs} và {b.IDs} chồng {ov:.0f} phút', 'Cùng PVV mở hai phiếu cùng lúc', 'Nghi ngờ')
                cheat.append(dict(PVV=pvv, City=b.City, ID=f'{a.IDs} / {b.IDs}', Loai='Chồng giờ', BangChung=f'{a.IDs}: {pd.to_datetime(a.VStart):%d/%m %H:%M}–{pd.to_datetime(a.VEnd):%H:%M}; {b.IDs}: {pd.to_datetime(b.VStart):%d/%m %H:%M}–{pd.to_datetime(b.VEnd):%H:%M} (chồng {ov:.0f} phút)'))
for i, j, s in sim_pairs:
    ri, rj = df.iloc[i], df.iloc[j]
    same = ri.PVV == rj.PVV
    for r, o in ((ri, rj), (rj, ri)):
        add(r, 'D. Nghi cheating', 'Bộ trả lời gần giống phiếu khác', f'Giống {o.IDs} ({o.PVV}) {s:.0%}', 'Hai cửa hàng khác nhau có bộ trả lời gần như giống hệt' + (' – cùng PVV' if same else ' – khác PVV'), 'Nghi ngờ')
    cheat.append(dict(PVV=ri.PVV if same else f'{ri.PVV} / {rj.PVV}', City=ri.City, ID=f'{ri.IDs} / {rj.IDs}', Loai='Bộ trả lời giống nhau', BangChung=f'{s:.0%} câu trả lời trùng ({ri.T_S0B_1} vs {rj.T_S0B_1})'))

E = pd.DataFrame(errs)
E = E.drop_duplicates()

# ---------------- summaries ----------------
iv = df.groupby('City').size().rename('SoPhieu')
cert = E[E.MucDo == 'Chắc chắn']
def summarize(by):
    base = df.groupby(by).size().rename('Số phiếu').to_frame()
    base['Số lỗi chắc chắn'] = cert.groupby(by).size()
    base['Số nghi ngờ'] = E[E.MucDo == 'Nghi ngờ'].groupby(by).size()
    base['Phiếu có lỗi chắc chắn'] = cert.groupby(by).SbjNum.nunique()
    base = base.fillna(0).astype(int)
    base['% phiếu có lỗi'] = (base['Phiếu có lỗi chắc chắn'] / base['Số phiếu']).round(3)
    return base
city = summarize('City').sort_values('% phiếu có lỗi', ascending=False)
pv = summarize('PVV')
pv['Thành phố'] = df.groupby('PVV').City.agg(lambda s: ', '.join(sorted(s.unique())))
for g in ['A. Logic', 'B. Thực tế', 'C. Trùng lặp', 'D. Nghi cheating']:
    pv[g] = E[E.Nhom == g].groupby('PVV').size()
pv = pv.fillna(0)
for g in ['A. Logic', 'B. Thực tế', 'C. Trùng lặp', 'D. Nghi cheating']:
    pv[g] = pv[g].astype(int)
pv['Lỗi/phiếu'] = ((pv['Số lỗi chắc chắn'] + pv['Số nghi ngờ']) / pv['Số phiếu']).round(2)
pv = pv.sort_values(['% phiếu có lỗi', 'Lỗi/phiếu'], ascending=False)

C = pd.DataFrame(cheat)
res = dict(E=E, city=city, pv=pv, C=C, dups=pd.DataFrame(dups), it=it, fences=fences, med=med,
           n=len(df), ans_cols=len(ans_cols), status=df.Status.value_counts().to_dict(),
           dates=(str(df.VStart.min()), str(df.VStart.max())))
pd.to_pickle(res, 'res.pkl')
print(len(E), E.MucDo.value_counts().to_dict())
print(E.groupby(['Nhom', 'Check', 'MucDo']).size().to_string())
print(city); print(pv.head(12).to_string()); print(C.to_string() if len(C) else 'no cheat')
print(fences)
