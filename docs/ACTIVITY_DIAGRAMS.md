# Luồng nghiệp vụ

```mermaid
flowchart TD
    Cart[Chọn món một nhà hàng] --> Checkout[Chọn địa chỉ, voucher, thanh toán]
    Checkout --> Validate[Server kiểm tra giờ, stock, giá, bán kính, voucher]
    Validate -->|Hợp lệ| Pending[pending]
    Validate -->|Sai| Error[Thông báo và giữ giỏ]
    Pending --> Accepted[accepted]
    Pending --> Cancelled[cancelled / rejected]
    Accepted --> Preparing[preparing]
    Preparing --> Ready[ready_for_pickup]
    Ready --> Claim[Shipper nhận duy nhất]
    Claim --> Picked[picked_up]
    Picked --> Delivering[delivering]
    Delivering --> Delivered[delivered]
    Delivered --> Completed[Khách xác nhận completed]
    Completed --> Review[Đánh giá]
```

```mermaid
flowchart TD
    Wizard[Wizard 4 bước] --> Request[requested]
    Request --> Quote[quoted: công, nguyên liệu, đi lại, phụ thu, giảm]
    Quote --> Revise[Yêu cầu chỉnh sửa requested]
    Revise --> Quote
    Quote --> Lock[Khóa đầu bếp + kiểm tra phiên bản/lịch]
    Lock -->|Có trùng| Refuse[Giữ quoted, báo chọn giờ khác]
    Lock -->|Hợp lệ| Confirm[confirmed]
    Confirm --> Progress[in_progress]
    Progress --> Await[awaiting_completion]
    Await --> Complete[Khách xác nhận completed]
    Complete --> Review[Đánh giá đầu bếp]
```
