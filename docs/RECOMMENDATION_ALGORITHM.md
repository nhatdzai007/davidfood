# Thuật toán gợi ý

Mã thực thi: `apps/intelligence/services.py`, các model trong `apps/intelligence/models.py`.

1. Tính ngân sách mỗi người = ngân sách tổng / số người.
2. Lọc món còn bán/còn stock, đối tác được duyệt/còn nhận đơn/đang mở cửa, giá trong ngân sách, bán kính phục vụ, chế độ chay, khu vực, bữa ăn và calo nếu có.
3. Ghép danh sách thành phần cần tránh từ hồ sơ và truy vấn. Chuẩn hóa Unicode/không dấu. Nếu có ràng buộc này, loại cả món chưa khai báo đầy đủ. Đây là so khớp văn bản, không phải cam kết an toàn dị ứng.
4. Tính sáu thành phần [0,1] và tổng theo trọng số chuẩn hóa.

`Score = 100 × (0.30 Preference + 0.20 Budget + 0.15 Distance + 0.15 Rating + 0.10 Popularity + 0.10 History)`

| Thành phần | Cách tính thực tế |
|---|---|
| Preference | Mặc định 0.5 nếu chưa có khẩu vị; điểm danh mục và khẩu vị; phản hồi tăng/giảm điểm |
| Budget | `1 - 0.5 × price / budget_per_person` |
| Distance | `max(0, 1 - distance / distance_limit)` bằng Haversine |
| Rating | Điểm trung bình review / 5; trung tính 2.5/5 khi chưa có review |
| Popularity | Lượt món ở đơn hoàn thành / lượt lớn nhất trong tập ứng viên |
| History | 0.5 khi chưa có tương tác; ưu tiên món từng tương tác/yêu thích; feedback hiện hành ghi đè |

Trọng số có thể sửa ở `SystemSetting` các khóa `weight_*`. Kết quả xếp giảm dần, tối đa 10, tối đa 3 món/danh mục để đa dạng. Query, components, score, reasons và feedback lưu trong MySQL. Feedback lần sau được đọc trực tiếp từ DB, không cần huấn luyện hay API trả phí.

Gợi ý thực đơn chọn các danh mục khác nhau, tối đa 6 món, chi phí nguyên liệu demo = 45% giá món × số người, tổng không vượt ngân sách. Phí công đầu bếp và báo giá chính thức được xử lý qua booking riêng.

Giới hạn nghiên cứu: so khớp văn bản chưa phân tích từ đồng nghĩa/thành phần ẩn; chưa có collaborative filtering; tương tác lịch sử là tín hiệu đơn giản. Calo ước tính, không phải tư vấn y khoa. Người dùng nên xác nhận thành phần với nhà hàng.
