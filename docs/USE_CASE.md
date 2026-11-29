# Tác nhân và use case

| Tác nhân | Use case |
|---|---|
| Guest | Xem/tìm/lọc món, nhà hàng, đầu bếp; xem review/ưu đãi; tạo gợi ý; đăng ký/đăng nhập |
| Khách hàng | Hồ sơ/địa chỉ/sở thích, giỏ/checkout, thanh toán demo, theo dõi/hủy/xác nhận, booking/quote, yêu thích, review/khiếu nại |
| Nhà hàng | Hồ sơ/giờ/topping/menu, nhận/từ chối/chế biến đơn, doanh thu và thông báo |
| Đầu bếp | Hồ sơ/gói/giờ/ngày nghỉ, báo giá phiên bản, lịch sắp tới, bắt đầu/kết thúc dịch vụ |
| Shipper | Khu vực/sẵn sàng, nhận/lấy/giao, lịch sử và thu nhập |
| Quản trị | Duyệt/khóa đối tác, quản lý danh mục/catalog/voucher/banner/settings, review/khiếu nại, audit và báo cáo |

Khách hàng chỉ xác nhận booking từ `quoted` và quote hiện hành. Shipper chỉ nhận `ready_for_pickup` trong khu vực của mình. Review chỉ sau `completed` bởi người đặt giao dịch. Những điều kiện này được áp dụng ở backend.
