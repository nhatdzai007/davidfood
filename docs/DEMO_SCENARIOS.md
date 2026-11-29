# Kịch bản trình diễn

Mở 5 cửa sổ trình duyệt riêng biệt hoặc đăng xuất giữa các vai trò. Các tài khoản trong README cùng mật khẩu Demo@123456.

1. **Đặt món:** Customer → tìm Cơm gà áp chảo của Cơm Nhà Việt → thêm giỏ → địa chỉ Cầu Giấy → FOODIE20 → ví demo → tạo đơn → mô phỏng thành công. Restaurant → nhận/chế biến/sẵn sàng. Shipper → nhận/lấy/giao. Customer → xem timeline/xác nhận/đánh giá.
2. **Thuê đầu bếp:** Customer → Nguyễn Minh Tuấn → Bữa cơm gia đình → chọn ngày tương lai, 10:00, 4 người, Cầu Giấy, ngân sách 1.000.000đ → gửi. Chef → báo giá công 300.000 + nguyên liệu 200.000. Customer → chấp nhận. Chef → phục vụ/hoàn tất. Customer → xác nhận/đánh giá.
3. **Gợi ý:** ngân sách 100.000đ, 1 người, bữa trưa, khai báo thành phần cần tránh → xem điểm và lý do → chọn món → phản hồi. Dữ liệu thành phần thiếu bị loại nếu có thành phần cần tránh.
4. **Phân quyền:** Customer truy cập `/quan-tri/` trả 403; sửa ID đơn của khách khác trả 404. Đối tác `pending@davidfood.local` bị chặn trang quản lý đến khi Admin phê duyệt.
5. **Thống kê:** Admin → xem giá trị hoàn thành/chart/top món → CSV → xem khiếu nại/ẩn review/chỉnh voucher/cấu hình.
6. **Đồng thời:** chạy `scripts/run_tests.py`, xem 4 test ConcurrencyTests. Hai shipper, hai lịch trùng, voucher cuối, stock cuối dùng kết nối MySQL song song; chỉ một transaction thành công.

Dữ liệu seed có nhiều giao dịch lịch sử; các test tự động luôn dùng `test_foodiehome_db`, không xóa dữ liệu đang trình diễn.
