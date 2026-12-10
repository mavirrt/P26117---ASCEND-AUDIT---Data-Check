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
