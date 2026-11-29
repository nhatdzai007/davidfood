# Trình tự tương tác

```mermaid
sequenceDiagram
    actor C as Khách hàng
    participant V as Django View/Form
    participant S as Checkout service
    participant DB as MySQL
    C->>V: POST checkout + CSRF + token
    V->>V: Xác thực role và address ownership
    V->>S: checkout(user, address, method, voucher, token)
    S->>DB: Transaction; khóa user/cart/dishes/voucher
    S->>S: Giá server + phí + giảm; kiểm tra stock
    S->>DB: Order + snapshots + Payment + histories
    S->>DB: Trừ stock, ghi voucher usage, xóa cart items
    S->>DB: Notifications + audit; COMMIT
    S-->>V: Order
    V-->>C: Redirect trang theo dõi
```

```mermaid
sequenceDiagram
    actor C as Khách hàng
    participant S as Confirm booking service
    participant DB as MySQL
    C->>S: Booking ID + current quote ID
    S->>DB: SELECT chef FOR UPDATE
    S->>DB: SELECT booking FOR UPDATE
    S->>S: Ownership, quote version, lead time, ngày nghỉ
    S->>DB: Kiểm tra intervals starts < ends AND ends > starts
    alt Trùng giờ
        S-->>C: ValidationError, không xác nhận
    else Có lịch trống
        S->>DB: confirmed + history + notification + audit
        S-->>C: Xác nhận thành công
    end
```
