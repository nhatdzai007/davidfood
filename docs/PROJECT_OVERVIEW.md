# DavidFood

Đề tài: **Xây dựng nền tảng website đặt món ăn, dịch vụ đầu bếp theo yêu cầu và gợi ý thực đơn thông minh**.

Ứng dụng Django chạy trực tiếp trên Windows, MySQL 8 với utf8mb4, giao diện tiếng Việt. Dữ liệu nghiệp vụ được lưu trong MySQL; không có backend SQLite hoặc dashboard số liệu cố định.

DavidFood kết hợp ba hoạt động: đặt món từ một nhà hàng, đặt đầu bếp theo lịch và báo giá, gợi ý món bằng thuật toán Python. Thanh toán ví/QR là mô phỏng có lưu kết quả. Phí giao được tính từ tọa độ bằng Haversine.

Guest xem nội dung công khai. Năm vai trò đăng nhập: khách hàng, nhà hàng, đầu bếp, người giao hàng, quản trị viên. Đối tác phải được phê duyệt; quyền được kiểm tra ở view và service, đồng thời lọc dữ liệu theo chủ sở hữu.

Phạm vi triển khai chi tiết, giới hạn và kết quả kiểm thử nằm trong README và REQUIREMENTS.md. Ảnh minh họa dùng bộ ảnh công khai theo nhóm món; chưa phải bộ ảnh riêng cho từng món hoặc từng đối tác giả lập.
