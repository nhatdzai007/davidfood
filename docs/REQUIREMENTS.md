# Yêu cầu và đối chiếu

| Nhóm | Đã triển khai |
|---|---|
| Tài khoản | Đăng ký 4 vai trò công khai, email/điện thoại duy nhất, mật khẩu hash, đăng nhập, đăng xuất POST, đổi/quên mật khẩu local, hồ sơ/avatar, địa chỉ, sở thích |
| Phân quyền | Role guard, approval guard, tài khoản khóa, lọc ownership ở HTML và JSON, CSRF, hạn chế đăng nhập sai qua Axes |
| Món và nhà hàng | Trang chủ, danh mục, tìm món, lọc giá/khu vực/nhà hàng/calo ở gợi ý, chay/ưu đãi/thời gian, sắp xếp, chi tiết, topping, giờ hoạt động, ảnh và yêu thích |
| Đặt món | Giỏ theo nhà hàng, xác nhận thay giỏ, cập nhật số lượng, snapshot, tồn kho, địa chỉ, Haversine/phí server, voucher, checkout chống gửi trùng |
| Thanh toán | COD, ví/QR demo; thành công/thất bại/thử lại/hoàn trả demo, lịch sử sự kiện |
| Giao hàng | Sẵn sàng, khu vực nhận đơn, nhận duy nhất, đến nhà hàng, lấy món, giao, xác nhận, lịch sử và thu nhập từ assignment |
| Đầu bếp | Hồ sơ, gói dịch vụ, lịch tuần/ngày nghỉ, wizard 4 bước, yêu cầu nguyên liệu/ngân sách, quote breakdown/version, xác nhận chống trùng, tiến độ và khách xác nhận hoàn tất |
| Gợi ý | Rule + content scoring, ngân sách/người, chay, dị ứng khai báo/thiếu dữ liệu, khoảng cách, bữa/calo, giải thích, lưu query/results/feedback, thực đơn ước tính đa danh mục |
| Hỗ trợ | Review sau hoàn thành, sửa review của chủ giao dịch, ảnh, khiếu nại/ảnh, phản hồi admin, notifications theo tài khoản và đánh dấu đọc |
| Đối tác | Dashboard dữ liệu thực, quản lý món/hồ sơ/topping/giờ, quản lý gói/lịch, doanh thu và CSV |
| Quản trị | Dashboard, duyệt đối tác, 25 nhóm danh sách, search/phân trang, forms thêm/sửa các đối tượng được phép, khóa tài khoản, ẩn món/review, voucher/banner/settings, audit và CSV |
| Cài đặt | Windows/VS Code, venv, MySQL, migrations, seed idempotent, ảnh/vendor local, không Docker |
| Biểu đồ quản trị | Doanh thu theo ngày, doanh thu 12 tháng (tiền món + dịch vụ đầu bếp), khách hàng mới theo tháng, top 5 nhà hàng, trạng thái đơn |
| Bộ lọc nâng cao | Đầu bếp: ngày còn trống, kinh nghiệm, số sao, đang nhận lịch, sắp xếp giá/đánh giá/kinh nghiệm. Nhà hàng: loại ẩm thực, đang mở cửa, đặt món được, số sao, sắp xếp đánh giá/tên. Giữ bộ lọc khi phân trang |
| Lịch đầu bếp | Lịch dạng tháng, kéo/thả để thêm hoặc đổi ngày nghỉ, server kiểm tra lại quy tắc; chạm để điền form trên điện thoại |
| Xuất PDF | Hóa đơn đơn hàng, phiếu đặt đầu bếp kèm báo giá, báo cáo doanh thu theo vai trò (reportlab, font DejaVu Sans tiếng Việt) |
| Ứng dụng cài đặt (PWA) | Manifest, service worker, trang ngoại tuyến, nút "Cài ứng dụng"; chỉ cache file tĩnh, không cache trang cá nhân |
| Chọn vị trí | Hộp chọn vị trí: tìm địa chỉ có gợi ý, GPS, ghim cố định trên bản đồ có tên đường trực tiếp, địa chỉ đã lưu, tìm gần đây; header hiện tên đường; sổ địa chỉ ghim tọa độ bằng bản đồ (Photon/Nominatim, dự phòng Esri, qua server có cache và giới hạn tần suất) |
| Trợ lý chat API | Lịch sử `/api/chat` lưu trong MySQL (khóa băm SHA-256 của IP + session), giữ qua lần khởi động lại, tự xóa sau 7 ngày |

Các luồng chính có test unit/integration/permission/concurrency và E2E trình duyệt. Kết quả thực thi được ghi trong TEST_RESULTS.json, E2E_RESULTS.json, UI_TEST_RESULTS.json và PAGE_CHECK_RESULTS.json.

Giới hạn còn lại: 135 món đã có ảnh riêng (Wikimedia Commons, ghi nguồn ở /nguon-anh/); ảnh nhà hàng và đầu bếp vẫn dùng chung. Nhà hàng/đầu bếp mẫu là giả lập, đặt trên các phố thật ở Hà Nội. Khoảng cách tính đường chim bay, không phải tuyến đường thực tế; chưa có GPS shipper theo thời gian thực. Thanh toán là mô phỏng, chưa tích hợp cổng thanh toán thật. Email chỉ gửi thật khi đã cấu hình Gmail trong `.env`. Banner quản trị được hiển thị ở trang khuyến mãi. Seed reset làm mới danh mục và bảo toàn lịch sử, không xóa database.

Yêu cầu ảnh riêng cho từng món của đề bài đã đạt (135/135).
