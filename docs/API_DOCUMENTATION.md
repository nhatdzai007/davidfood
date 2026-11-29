# API JSON và thao tác HTTP

Ứng dụng dùng Django Templates và form POST, không cần DRF.

| Method / URL | Quyền | Response |
|---|---|---|
| GET `/don-hang/<id>/trang-thai/` | Chủ đơn/nhà hàng sở hữu/shipper được gán/admin | `{code,status,label,history:[{label,at}]}` |
| GET `/api/thong-bao/` | Đã đăng nhập | `{unread: number}` |

Trang đơn polling mỗi 12 giây, chỉ khi tab đang mở. JSON kiểm tra ownership như màn hình HTML. Giao dịch ngoài quyền trả 404, truy cập sai vai trò trả 403, Guest được chuyển đến login.

Các route thay đổi như `/gio-hang/them/<id>/`, `/don-hang/<id>/cap-nhat/`, `/lich-dat/<id>/xac-nhan/`, `/giao-hang/<id>/nhan/` dùng POST và CSRF. Không thay dữ liệu qua GET. Các trường tiền do backend tính, không nhận total/subtotal từ người dùng.

Danh sách route chính xác: `config/urls.py`. Báo cáo CSV: GET `/bao-cao/xuat/`, phạm vi theo vai trò và chủ sở hữu.
