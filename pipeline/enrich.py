import pandas as pd, numpy as np, re

SEV = {'Chắc chắn': 'Lỗi xác nhận', 'Nghi ngờ': 'Cần kiểm tra'}
ACT = {  # check: (hành động đề xuất, người xử lý, ưu tiên)
 'Sai đơn vị giá': ('DP quy đổi về nghìn đồng (÷1.000); nhắc PVV nhập giá theo nghìn đồng', 'DP + Supervisor', 'Cao'),
 'Số lượng là giá nhập nhầm': ('Gọi lại PVV xác nhận số lượng thực tế, sửa ô số lượng', 'Supervisor', 'Cao'),
 'Trùng ID': ('Cấp lại ID cho một trong hai phiếu trước khi chạy bảng', 'PM + DP', 'Cao'),
 'Thiếu loại/số cánh': ('PVV bổ sung loại máy/quạt từ ảnh hoặc ghi chép tại điểm', 'Supervisor', 'Cao'),
 'Model lặp trong cùng cửa hàng': ('Xác minh model thứ hai; gộp nếu nhập trùng', 'Supervisor', 'Trung bình'),
 'Model "Khác" trùng model có sẵn': ('DP recode về mã model có sẵn trong danh sách', 'DP', 'Trung bình'),
 'Số cánh mâu thuẫn': ('Xác minh số cánh và sửa mã cho khớp', 'Supervisor', 'Trung bình'),
 'Chọn "Khác" không ghi rõ': ('Kiểm tra file export có cột ghi rõ không; nếu không, PVV bổ sung', 'PM', 'Thấp'),
 'SbjNam ≠ ID': ('Đối chiếu mã phiếu; bỏ qua nếu dự án không yêu cầu khớp', 'PM', 'Thấp'),
 'Giá lệch so với cùng model': ('Xác minh giá qua ảnh bảng giá / gọi lại cửa hàng', 'Supervisor', 'Trung bình'),
 'Giá ngoài vùng hợp lý của ngành hàng': ('Xác minh giá và model (có thể là dòng cao cấp)', 'Supervisor', 'Trung bình'),
 'Số lượng bất thường': ('Xác minh số lượng với PVV', 'Supervisor', 'Trung bình'),
 'Loại/số cánh khác các cửa hàng khác': ('Đối chiếu thông số model của hãng; recode nếu sai', 'DP', 'Thấp'),
 'Quận/huyện không khớp thành phố': ('Chuẩn hóa tên quận/huyện theo địa chỉ cửa hàng', 'DP', 'Thấp'),
 'Trả lời sai điều kiện lọc': ('Kiểm tra logic lọc trên script STG; DP xóa câu trả lời thừa', 'PM + DP', 'Cao'),
 'Thiếu câu theo điều kiện lọc': ('PVV bổ sung câu còn thiếu; kiểm tra script STG có bỏ qua câu không', 'Supervisor', 'Cao'),
 'Có bán nhưng khai 0 model': ('Xác minh với PVV: cửa hàng có bán nhưng không nhớ model, hay chọn nhầm ngành hàng', 'Supervisor', 'Trung bình'),
 'Doanh số model vượt doanh thu khai báo': ('Xác minh lại số lượng bán/tháng, giá, khung doanh thu Q30 và tỉ trọng Q3', 'Supervisor', 'Trung bình'),
 'Loại model không khớp cơ cấu loại': ('Xác minh loại máy của model và tỉ trọng loại ở Q4B/Q4C; sửa một trong hai', 'Supervisor', 'Trung bình'),
 'Thông tin cửa hàng bất thường': ('Xác minh diện tích, số nhân viên, doanh thu với PVV', 'Supervisor', 'Thấp'),
 'Mã ID không đúng dải của thành phố': ('Đối chiếu ID với danh sách phân bổ theo thành phố; sửa ID hoặc thành phố', 'PM + DP', 'Trung bình'),
 'Ô tên PVV nhập sai': ('Xác nhận PVV thực hiện phiếu và sửa lại tên', 'Supervisor', 'Cao'),
 'Bán dự án nhưng không có khách dự án': ('Xác minh dự án bán qua ai; bổ sung Q6 hoặc bỏ mã ở Q7', 'Supervisor', 'Thấp'),
 'Số cánh ghi ở "Khác" dù có mã sẵn': ('DP recode về mã số cánh có sẵn', 'DP', 'Thấp'),
 'Loại cửa hàng "Khác" dù có mã sẵn': ('DP recode về mã S2 có sẵn', 'DP', 'Trung bình'),
 'Loại cửa hàng mâu thuẫn cơ cấu': ('Xác minh loại cửa hàng S2 và tỉ trọng Q3', 'Supervisor', 'Trung bình'),
 'Model "Khác" thiếu mã model': ('PVV bổ sung mã model từ ảnh hoặc gọi lại cửa hàng', 'Supervisor', 'Trung bình'),
 'Model "Khác" nghi trùng model có sẵn (khác hãng/cách viết)': ('Xác minh hãng; DP recode về mã có sẵn nếu đúng', 'DP', 'Trung bình'),
 'Cùng một giá cho mọi model': ('Xác minh giá từng model với PVV', 'Supervisor', 'Trung bình'),
 'Trùng SĐT giữa hai cửa hàng khác nhau (cùng PVV)': ('Gọi số điện thoại để xác định thuộc cửa hàng nào; sửa phiếu còn lại', 'Supervisor', 'Cao'),
 'Cửa hàng gần trùng giữa PVV khác nhau': ('Đối chiếu ảnh/địa chỉ; nếu cùng cửa hàng thì giữ một phiếu', 'Supervisor', 'Cao'),
 'Thời lượng quá ngắn': ('Back-check phiếu (gọi lại cửa hàng) – ưu tiên PVV có nhiều phiếu ngắn', 'QC/Supervisor', 'Cao'),
 'Phiếu mở quá lâu': ('Xác minh thời điểm phỏng vấn thực tế và nguồn dữ liệu nhập bù', 'Supervisor', 'Trung bình'),
}

def category(v):
    for c in ('Quạt trần', 'Quạt hút', 'Máy bơm'):
        if str(v).startswith(c):
            return c
    return 'Thông tin chung'

def enrich(E):
    E = E.copy()
    E['MucDo'] = E['MucDo'].map(SEV).fillna(E['MucDo'])
    E['Nganh'] = E['GiaTri'].apply(category)
    E['HanhDong'] = E['Check'].map(lambda c: ACT.get(c, ('Xác minh với PVV', 'Supervisor', 'Trung bình'))[0])
    E['NguoiXuLy'] = E['Check'].map(lambda c: ACT.get(c, ('', 'Supervisor', ''))[1])
    E['UuTien'] = E['Check'].map(lambda c: ACT.get(c, ('', '', 'Trung bình'))[2])
    return E
