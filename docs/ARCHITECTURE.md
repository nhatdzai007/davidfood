# Kiến trúc

Một Django server phục vụ HTML, static/media và hai API JSON. Không cần Node, Redis, Celery hay Docker để chạy ứng dụng.

```mermaid
flowchart LR
    Browser[Trình duyệt HTML CSS JS] --> URL[Django URL & middleware]
    URL --> View[Views + kiểm tra vai trò]
    View --> Form[Django Forms: xác thực đầu vào]
    View --> Selectors[Lọc querysets theo chủ sở hữu]
    View --> Services[Services: giá, trạng thái, lịch, gợi ý]
    Form --> ORM[Django ORM]
    Selectors --> ORM
    Services --> ORM
    ORM --> MySQL[(MySQL 8 utf8mb4)]
```

| App | Trách nhiệm |
|---|---|
| accounts | Custom User, đăng nhập email, địa chỉ, sở thích, phê duyệt và audit |
| catalog | Danh mục, nhà hàng, giờ hoạt động, món, topping, yêu thích |
| commerce | Giỏ, đặt món, snapshot giá, voucher, thanh toán và giao hàng |
| chefs | Hồ sơ, gói dịch vụ, lịch làm việc, ngày nghỉ, booking và báo giá phiên bản |
| intelligence | Lọc cứng, chấm điểm, thực đơn ước tính, phản hồi và tương tác |
| core | Dashboard, quản trị, thông báo, đánh giá, khiếu nại, banner, cấu hình và seed |

Services dùng `transaction.atomic` và `select_for_update`. Checkout khóa người dùng, giỏ, món theo thứ tự PK, rồi voucher. Nhận giao khóa hồ sơ shipper và đơn. Xác nhận lịch khóa đầu bếp trước booking để hai yêu cầu khác nhau vẫn được tuần tự hóa.

Database lưu thời gian UTC, giao diện dùng Asia/Ho_Chi_Minh. Thống kê nhóm ngày được chuyển timezone bằng Python, không phụ thuộc các bảng timezone MySQL thường thiếu trên Windows.

Đơn và booking có quy trình riêng; bảng lịch sử có người thực hiện và thời điểm. Không có CRUD tùy ý vào snapshot tiền hay trạng thái giao dịch. Django Admin chỉ xem dữ liệu; cập nhật qua màn hình có audit và service.
