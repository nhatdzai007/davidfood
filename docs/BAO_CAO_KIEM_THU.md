# Báo cáo kiểm thử DavidFood (web và app Android)

Ngày kiểm thử: 28/11/2026. Người kiểm thử: Claude, đóng vai tester độc lập.

> **Cập nhật cùng ngày:** toàn bộ 24 lỗi trong mục 4 đã được sửa. Xem mục 8 (cuối file) để biết từng lỗi được sửa thế nào và kết quả kiểm tra lại.

## 1. Tóm tắt

| Hạng mục | Kết quả |
|---|---|
| Test tự động backend (`scripts/run_tests.py`) | **475 test, 474 đạt, 1 bỏ qua, 0 lỗi** |
| Test trình duyệt E2E (chạy cùng ngày) | 14/14 đạt |
| Bot quét giao diện: 6 vai trò × 2 khổ màn hình | **344 trang × 2 = 688 lượt xem**: 0 lỗi server, 0 lỗi JavaScript, 0 ảnh hỏng, 0 trang tràn ngang |
| Kiểm thử nhập sai, phân quyền | 41 trường hợp: 40 đạt, 1 lỗi nhỏ (T1). Có 3 trường hợp kịch bản báo trượt nhầm; đã kiểm tra lại bằng tay và thực tế đều đạt |
| App Android trên máy ảo (bản APK công khai) | 12 chức năng riêng của app: 11 chạy đúng, 1 lỗi nặng (bàn phím) |
| **Lỗi tìm thấy** | **4 mức cao, 10 mức trung bình, 10 mức thấp** (mục 4) |

Kết luận: các luồng chính (đặt món, thanh toán, thuê đầu bếp, giao hàng, quản trị) chạy ổn và phân quyền chặt. Phần lớn lỗi nằm ở hiển thị trên điện thoại và trong app, cùng một số chi tiết dữ liệu và chữ. Không có lỗi làm mất dữ liệu hay lộ dữ liệu giữa các tài khoản.

## 2. Đã kiểm thử những gì, bằng cách nào

### 2.1 Môi trường

- **Web:**
  - Django 5.2 và MySQL 8.0 (database dev, dữ liệu Hà Nội mới nhất), chạy riêng ở cổng 8096.
  - Trình duyệt Chromium (Playwright) ở khổ máy tính 1366×900 và khổ điện thoại 390×844.
  - Bản demo công khai (DEBUG=False) qua link trycloudflare.
- **App:**
  - Máy ảo Pixel, Android 16 (API 36), cài đúng bản `android/dist/DavidFood.apk` mà người dùng tải về.
  - App nối với máy tính qua `adb reverse` và qua link công khai https.

### 2.2 Bot quét giao diện từng vai trò (`scripts/qa/crawl.py`)

- **Cách quét:**
  - Bot đăng nhập lần lượt bằng: khách vãng lai, khách hàng, nhà hàng, đầu bếp, shipper, admin.
  - Bot bấm theo mọi đường link trong trang để đi hết các trang mà vai trò đó thấy được. Với trang chi tiết và trang có tham số, mỗi mẫu chỉ lấy vài trang đại diện.
  - Bot bỏ qua các link thay đổi dữ liệu như xóa, nhận đơn, đăng xuất.
- **Mỗi trang được kiểm ở cả 2 khổ màn hình:**
  - mã HTTP trả về, lỗi JavaScript, request lỗi 4xx/5xx;
  - ảnh hỏng, trang tràn ngang;
  - chữ rác (`None`, `{{`, `undefined`, `NaN`…);
  - nút không có chữ, `id` trùng, ảnh thiếu `alt`, số thẻ `h1`.

| Vai trò | Số trang | Lỗi server / JS / ảnh hỏng / tràn ngang |
|---|---|---|
| Khách vãng lai | 38 | 0 |
| Khách hàng | 51 | 0 |
| Nhà hàng | 43 | 0 |
| Đầu bếp | 42 | 0 |
| Shipper | 36 | 0 |
| Quản trị | 134 | 0 |

Sau đó mình xem bằng mắt toàn bộ ảnh chụp khổ điện thoại để tìm lỗi mà máy không phát hiện được: chữ bị cắt, nút bị che, nhãn sai.

### 2.3 Kiểm thử nhập sai và phân quyền (`scripts/qa/flows.py`)

| Nhóm | Trường hợp đã thử | Kết quả |
|---|---|---|
| Đăng nhập | Sai mật khẩu; email không tồn tại (thông báo chung, không lộ tài khoản) | Đạt |
| Đăng ký | Form trống; email trùng; mật khẩu nhập lại sai; mật khẩu yếu; số điện thoại sai | Đạt (riêng thông báo mật khẩu ngắn còn tiếng Anh, xem lỗi M6) |
| Quên mật khẩu | Email lạ vẫn báo "đã gửi" | Đạt |
| Khách vãng lai | Mở thẳng giỏ hàng, thanh toán, đơn hàng, trang quản lý | Đạt: đều chuyển sang đăng nhập |
| Khách hàng | Vào trang quản trị, shipper, nhà hàng, đầu bếp | Đạt: 403 kèm trang báo lỗi tiếng Việt |
| Nhà hàng | Sửa món của nhà hàng khác; thêm món tên trống, giá âm | Đạt (404 / báo lỗi) |
| Đầu bếp | Gói dịch vụ tên trống, giá âm; vào trang nhà hàng | Đạt |
| Shipper | Xem đơn không phải của mình | Đạt |
| Giỏ, thanh toán | Giỏ trống mà vào trang thanh toán | Đạt: bị đưa về giỏ |
| Hồ sơ | Số điện thoại "abc" | Đạt |
| Quản trị | Biểu đồ, tìm kiếm, xuất CSV, trang 404 ở bản công khai | Đạt |

### 2.4 App Android

| Chức năng riêng của app | Kết quả |
|---|---|
| Cài APK, mở app, xin quyền vị trí | Chạy |
| Đăng nhập, giữ đăng nhập sau khi tắt hẳn app | Chạy (nhưng gặp lỗi bàn phím, xem C1) |
| Tải hóa đơn PDF (kèm phiên đăng nhập), tự mở trình xem PDF | Chạy |
| Nút Back của Android quay đúng trang trước | Chạy |
| Mất kết nối: màn hình báo lỗi, nút "Thử lại", "Đổi địa chỉ máy chủ" | Chạy |
| Liên kết `davidfood://ket-noi` với địa chỉ http lạ | Bị từ chối đúng |
| Liên kết `davidfood://ket-noi` với link https hợp lệ | Hỏi xác nhận rồi chuyển máy chủ |
| Chạy qua link công khai thật trên Internet; ảnh món mới hiển thị | Chạy |
| Bản đồ quanh đây: GPS, tên đường, 51 quán thật | Chạy (vài lỗi hiển thị, xem M9) |
| Chọn ảnh từ thư viện (ảnh đại diện); hủy rồi mở lại | Chạy |
| Xoay ngang màn hình: giữ nguyên trang | Chạy |
| Bàn phím và thanh điều hướng dưới | **Lỗi**, xem C1 |

## 3. Những gì chạy tốt

- **Phân quyền:** chặt. Mọi trang quản lý đều chặn sai vai trò, không xem hay sửa được dữ liệu của người khác.
- **Thông báo lỗi:** hầu hết bằng tiếng Việt và không lộ việc tài khoản có tồn tại hay không.
- **Tốc độ:** trang phản hồi nhanh (dưới 70 ms ở máy dev). Ảnh món có `loading="lazy"`.
- **Trang 404/403:** có giao diện riêng ở bản công khai.
- **PDF:** hóa đơn tiếng Việt hiển thị đúng dấu.
- **App:** xử lý tốt các tình huống khó (mất mạng, link độc hại, tải file có phiên đăng nhập, xoay màn hình).

## 4. Lỗi tìm thấy và cách sửa

Mức độ:
- **Cao:** làm hỏng thao tác hoặc ảnh hưởng an toàn.
- **TB (trung bình):** hiển thị sai hoặc gây hiểu nhầm.
- **Thấp:** chi tiết trau chuốt.

Ảnh minh họa nằm trong `docs/screenshots/qa/`.

### Mức cao

**C1. App: bàn phím mở ra thì thanh điều hướng dưới và nút chat che ô nhập** (ảnh 01)
- **Hiện tượng:**
  - Trong app, chạm ô Email thì bàn phím hiện lên, thanh "Trang chủ / Khám phá / Gợi ý…" và nút chat nổi trôi lên ngay trên bàn phím, che ô Mật khẩu.
  - Chạm vào chỗ ô mật khẩu thì trúng nút "Gợi ý": app chuyển trang và email vừa gõ bị mất.
  - Lỗi xảy ra với mọi form ở nửa dưới màn hình: đăng nhập, đăng ký, thanh toán, địa chỉ, chat.
- **Nguyên nhân:** app thu nhỏ WebView khi bàn phím mở (`MainActivity.kt`, phần padding theo `WindowInsetsCompat.Type.ime()`), nên các phần tử `position: fixed; bottom: 0` được đẩy lên trên bàn phím.
- **Cách sửa:** khi một ô nhập đang được chọn thì ẩn thanh dưới và nút chat. Trong `static/js/app.js` (hoặc file JS chung):
  ```js
  const typing = () => document.body.classList.toggle('typing', document.activeElement?.matches('input, textarea, select'));
  document.addEventListener('focusin', typing); document.addEventListener('focusout', () => setTimeout(typing, 50));
  ```
  và trong CSS: `body.typing .bottom-nav, body.typing .chat-launcher { display: none; }`.

**C2. Giờ mở cửa, giờ làm việc hiện "Ngày 2 … Ngày 8"; Chủ nhật thành "Ngày 8"** (ảnh 02)
- **Hiện tượng:**
  - Trang nhà hàng, trang đầu bếp và trang cài đặt của đối tác in `Ngày {{ weekday|add:2 }}`, nên thứ Hai là "Ngày 2" và Chủ nhật là "Ngày 8" (không có thứ 8).
  - Form của đối tác bắt nhập số 0–6 (nhãn "Thứ (0 = thứ hai)").
- **Vị trí:**
  - `templates/public/restaurant_detail.html`
  - `templates/chefs/detail.html`
  - `templates/dashboard/partner_settings.html`
  - `apps/catalog/models.py:64`, `apps/chefs/models.py:74`
- **Cách sửa:**
  - Thêm `choices=[(0,'Thứ Hai'),(1,'Thứ Ba'),…,(6,'Chủ nhật')]` cho trường `weekday` ở hai model; chỉ đổi choices nên migration không làm đổi dữ liệu.
  - Trong template dùng `{{ hour.get_weekday_display }}`. Form sẽ tự thành ô chọn thứ.

**C3. APK công khai mặc định mở `http://localhost:8000` và hiện hướng dẫn cho lập trình viên** (ảnh 06)
- **Hiện tượng:**
  - Người dùng tải APK rồi mở thẳng (không bấm "Mở trong app" ở trang `/ung-dung/`) sẽ thấy "Không kết nối được DavidFood… chạy scripts\start_android.ps1".
  - Câu này chỉ có nghĩa với người làm đồ án.
- **Vị trí:**
  - `android/app/build.gradle.kts:12`: mặc định `http://localhost:8000/`.
  - `res/values/strings.xml`: chuỗi `error_hint_local`.
- **Cách sửa:**
  - Khi build bản phát hành, truyền địa chỉ thật: `-Pdavidfood.serverUrl=https://<tên-miền>/`.
  - Nếu chưa có tên miền cố định, đổi `error_hint_local` thành hướng dẫn cho người dùng ("Mở trang /ung-dung/ trên link demo và bấm 'Mở trong app'"). Câu hướng dẫn cho lập trình viên chỉ hiện ở bản debug (`BuildConfig.DEBUG`).

**C4. Mật khẩu demo hiện công khai trên trang đăng nhập khi chạy link công khai**
- **Hiện tượng:**
  - Ô "Trình diễn: customer@davidfood.local / Demo@123456 / các vai trò khác: … admin" hiện cả trên link trycloudflare.
  - Script demo cũng cảnh báo 5 tài khoản vẫn dùng mật khẩu này, nên ai có link cũng vào được quyền admin.
- **Cách sửa:**
  - Đổi mật khẩu tài khoản admin (việc làm tay).
  - Không hiện dòng "admin" trong hộp gợi ý (`templates/registration/login.html`), hoặc tắt `demo_mode` khi chạy `demo_public.ps1`.

### Mức trung bình

**M1. Bảng trên điện thoại bị cắt cột mà không có dấu hiệu cuộn** (ảnh 03)
- **Hiện tượng:** ở khổ 390 px:
  - chi tiết đơn hàng mất cột "Đơn giá / Thành tiền" (chỉ thấy "59.00");
  - thực đơn nhà hàng mất cột "Số lượng";
  - lịch sử thanh toán mất cột "Kết quả";
  - các bảng quản trị cũng bị cắt.
- **Cách sửa:**
  - Bảng ít cột (món trong đơn): trên điện thoại chuyển thành dạng thẻ, mỗi dòng "Tên món × SL ……… Thành tiền". Dùng `@media (max-width: 576px)` cho `td` với `display: block` và nhãn lấy từ `data-label`.
  - Bảng nhiều cột (quản trị): giữ cuộn ngang nhưng thêm bóng mờ ở mép phải để người dùng biết còn cột.

**M2. Nút chat nổi che nội dung và nút chính trên điện thoại**
- **Hiện tượng:** nút tròn cam ở góc phải dưới đè lên giá món, số tiền báo giá, nút "Tiếp tục" của wizard đặt đầu bếp và nút định vị trong sổ địa chỉ.
- **Cách sửa:**
  - Thêm khoảng trống dưới trang bằng chiều cao nút (`padding-bottom` cho `main`).
  - Ẩn nút chat ở các trang form và thanh toán, hoặc thu nhỏ nút khi cuộn xuống.

**M3. Địa chỉ nhà hàng bị lặp phường: "12 Phố Duy Tân, Dịch Vọng, Hà Nội, Dịch Vọng"** (ảnh 02)
- **Nguyên nhân:**
  - Lỗi này do chính mình gây ra khi chuyển dữ liệu sang Hà Nội.
  - Lệnh `hanoi_refresh` ghi phường vào cột `address`, trong khi template và PDF hóa đơn lại tự nối thêm `district`.
- **Cách sửa:** sửa `apps/core/management/commands/hanoi_refresh.py:97` thành `r.address = f'{12 + i * 7} {street}'` (giống cách seed tạo), chạy lại lệnh cho 15 nhà hàng, sau đó kiểm tra lại PDF hóa đơn.

**M4. Trang quản trị hiện "Payment object (201)"** (ảnh 04)
- **Hiện tượng:** trang "Lịch sử thanh toán" của admin in ra tên nội bộ của Django.
- **Nguyên nhân:** 31 model không có hàm `__str__` (Payment, PaymentEvent, Quote, OpeningHour, Availability, DayOff, Review, Complaint, Notification…).
- **Cách sửa:** thêm `__str__` cho từng model, ví dụ `Payment.__str__` trả về `f'{self.order.code} · {self.get_method_display()}'`.

**M5. 100 thông báo cũ còn tên "FoodieHome"**
- **Hiện tượng:** 100/106 thông báo trong database vẫn ghi "Cảm ơn bạn đã lựa chọn FoodieHome", trong khi giao diện là DavidFood. Mã nguồn seed đã sạch, chỉ dữ liệu cũ còn sót.
- **Cách sửa:**
  - Chốt một tên (việc làm tay).
  - Chạy `Notification.objects.filter(body__contains='FoodieHome')` rồi thay chữ, có thể thêm bước này vào lệnh `hanoi_refresh`.

**M6. Thông báo mật khẩu quá ngắn còn tiếng Anh**
- **Hiện tượng:** "This password is too short. It must contain at least 10 characters."
- **Nguyên nhân:** bản dịch tiếng Việt của Django thiếu câu số nhiều này.
- **Cách sửa:** tạo validator con trong `apps/accounts/validators.py`, kế thừa `MinimumLengthValidator`, ghi đè `validate` và `get_help_text` bằng câu tiếng Việt, rồi trỏ `AUTH_PASSWORD_VALIDATORS` (`config/settings.py:68`) sang validator này.

**M7. Trợ lý chat hiện "Máy chủ AI chưa chạy · đang trả lời tự động" kèm chấm đỏ** (ảnh 08)
- **Hiện tượng:** khách hàng nhìn thấy dòng này như một lỗi hệ thống, dù trợ lý vẫn trả lời bình thường.
- **Vị trí:** `static/js/chat.js:7`.
- **Cách sửa:** đổi câu thành "Trợ lý DavidFood · trả lời nhanh" với chấm màu xanh hoặc xám. Thông tin kỹ thuật chỉ hiện cho admin.

**M8. Thanh điều hướng dưới không đánh dấu tab đang mở**
- **Hiện tượng:** ở mọi trang, "Gợi ý" luôn tô tím và tab đang mở không sáng lên.
- **Vị trí:** `templates/base.html:20`.
- **Cách sửa:** thêm class `active` theo `request.resolver_match.url_name`, ví dụ `{% if request.resolver_match.url_name == 'home' %}class="active"{% endif %}`, và style cho `.bottom-nav a.active`.

**M9. Bản đồ quanh đây: điểm quán chồng lên nhau, nhãn khoảng cách bị cắt** (ảnh 05)
- **Hiện tượng:**
  - 51 điểm quán dồn thành một cụm không bấm được từng quán.
  - Ô "603 m" bị cắt ở mép phải danh sách.
- **Cách sửa:**
  - Dùng Leaflet.markercluster (có sẵn trên cdnjs), hoặc `map.fitBounds` theo vị trí người dùng và 10 quán gần nhất.
  - Cho ô khoảng cách `flex-shrink: 0` và giảm padding ở khổ hẹp.

**M10. Lịch đặt đầu bếp "Chờ báo giá" hiện "0đ"**
- **Hiện tượng:** ở danh sách lịch đặt (khách và đầu bếp), lịch chưa có báo giá hiện tổng tiền 0đ.
- **Vị trí:** `templates/chefs/bookings.html`.
- **Cách sửa:** `{% if booking.total %}{{ booking.total|vnd }}{% else %}<span class="muted">Chờ báo giá</span>{% endif %}`.

### Mức thấp

| # | Lỗi | Cách sửa |
|---|---|---|
| T1 | Đã đăng nhập mà mở trang đăng nhập vẫn thấy form; bấm Back sau khi đăng nhập quay về form | Thêm `redirect_authenticated_user=True` cho `LoginView` trong `config/urls.py` |
| T2 | Tab trình duyệt ở trang chi tiết đơn và chi tiết lịch đặt chỉ ghi "DavidFood — Ăn ngon mỗi ngày" | Thêm `{% block title %}Đơn {{ order.code }} · DavidFood{% endblock %}` (và tương tự cho lịch đặt) |
| T3 | Banner "Chào bạn mới! Dùng mã FOODIE20" và thanh "Giao đến…" hiện cho cả nhà hàng, đầu bếp, shipper, admin và khách đã có hàng trăm đơn | Chỉ hiện banner cho khách vãng lai hoặc khách chưa có đơn; ẩn thanh "Giao đến" với vai trò đối tác |
| T4 | Khách đã có địa chỉ mặc định nhưng header vẫn ghi "Chọn địa chỉ giao hàng" | Khi chưa có vị trí, lấy địa chỉ mặc định của khách làm nhãn ban đầu |
| T5 | Hồ sơ đầu bếp bắt nhập "Ảnh minh họa" dạng đường dẫn `/static/images/chef.jpg` | Ẩn trường đường dẫn, chỉ giữ nút tải ảnh, và bỏ bắt buộc |
| T6 | App xin quyền vị trí ngay khi mở lần đầu, chưa nói để làm gì | Chỉ xin khi người dùng bấm "Giao đến" hoặc mở bản đồ (bỏ tự gọi trong `boot()` của `static/js/geo.js`) |
| T7 | Nút chỉ có biểu tượng mà thiếu nhãn cho trình đọc màn hình: phân trang ‹ ›, nút về trang quản lý trên header của đối tác | Thêm `aria-label="Trang sau"`… |
| T8 | Trang chi tiết đơn có hai form (đánh giá và khiếu nại) dùng trùng `id_content` và `id_image`, nên bấm nhãn có thể nhảy sai ô | Dùng `prefix='review'` / `prefix='complaint'` khi tạo form |
| T9 | Câu lỗi "lớn hơn hoặc bằng với 0 ." thừa dấu cách; dòng "Giảm giá −0đ" vẫn hiện khi không giảm | Thêm thông báo riêng cho `MinValueValidator`; ẩn dòng giảm giá khi bằng 0 |
| T10 | Ô chọn còn để "---------" (gói dịch vụ, danh mục món); xoay ngang điện thoại thì header chiếm hơn nửa màn hình | Đặt `empty_label='Chọn gói dịch vụ'`; thu gọn header khi chiều cao màn hình dưới 500 px |

## 5. Còn thiếu, nên bổ sung

| Nội dung | Lý do | Gợi ý |
|---|---|---|
| Test tự động cho app Android | Hiện app chỉ được thử bằng tay; lỗi C1 không test nào bắt được | Viết vài test Espresso hoặc UI Automator: mở app, đăng nhập, Back, mất mạng |
| Test giao diện điện thoại có kiểm tra phần tử bị che | E2E hiện chỉ kiểm tra tràn ngang | Thêm vào `tests/browser_cases.py` một bước kiểm tra nút chính không bị phần tử `fixed` che (dùng `document.elementFromPoint`) |
| Kiểm tra khả năng truy cập | Chưa có lượt kiểm tra tương phản màu và nhãn | Chạy axe-core trong Playwright cho 10 trang chính |
| Thông báo đẩy cho app | Trang đơn hiện hỏi lại máy chủ mỗi 12 giây | Firebase Cloud Messaging (ngoài phạm vi nếu thiếu thời gian) |
| Theo dõi lỗi khi chạy thật | Lỗi 500 trên bản công khai hiện không ai biết | Ghi log lỗi ra file hoặc dùng Sentry bản miễn phí |
| Thanh toán thật, GPS shipper thời gian thực | Đã ghi là ngoài phạm vi đồ án | Giữ nguyên, nêu trong báo cáo |

## 6. Chưa kiểm thử được

- **Thiết bị và trình duyệt:**
  - Chưa thử trên điện thoại thật, iPhone (Safari) và mạng chậm.
  - Trình duyệt kiểm thử dùng giao diện tiếng Anh nên ô ngày ("mm/dd/yyyy") và nút chọn tệp ("Choose File") hiện tiếng Anh. Trên máy cài tiếng Việt, các ô này tự đổi sang tiếng Việt.
- **Dịch vụ thật:** gửi email thật (chưa cấu hình Gmail) và thanh toán thật.
- **Luồng có thay đổi dữ liệu:** không chạy lại trên database dev để khỏi làm bẩn dữ liệu demo. Đặt món, thanh toán, nhận đơn, báo giá và duyệt đối tác đã được bộ E2E 14 kịch bản kiểm tra trên database test.

## 7. Cách chạy lại các bài kiểm thử

```powershell
.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8096 --noreload      # cửa sổ 1
$env:PLAYWRIGHT_BROWSERS_PATH = ".runtime\browsers"
.venv\Scripts\python.exe scripts\qa\crawl.py                  # quét 6 vai trò, kết quả crawl_<vai trò>.json
.venv\Scripts\python.exe scripts\qa\summ.py guest customer    # tóm tắt lỗi
.venv\Scripts\python.exe scripts\qa\flows.py                  # nhập sai và phân quyền
.venv\Scripts\python.exe scripts\run_tests.py                 # 475 test backend
.venv\Scripts\python.exe scripts\run_browser_tests.py         # E2E trình duyệt
```

`scripts/qa/ui.py` là công cụ điều khiển app trên máy ảo qua adb (chụp màn hình, chạm theo chữ, gõ phím) dùng trong lần kiểm thử này.

## 8. Kết quả sửa lỗi (cập nhật 28/11/2026)

Ảnh sau khi sửa: `docs/screenshots/qa/09_…`, `10_…`, `11_…`.

Sau khi sửa: **495 test backend đạt** (1 bỏ qua; có 20 test mới trong `tests/test_qa_round2.py`), **E2E 14/14 đạt**. Mình kiểm tra lại bằng trình duyệt trên server dev, có ảnh chụp.

### 8.1 Hai yêu cầu bổ sung

**Khi khách đặt đơn: nhà hàng hoặc đầu bếp thấy đơn và nhận thông báo bật lên**
- **Trước khi sửa:**
  - Đơn mới đã hiện trong trang quản lý của nhà hàng, và thông báo "Có đơn hàng mới" (hoặc "Yêu cầu đầu bếp mới") đã được lưu.
  - Nhưng người nhận chỉ thấy số trên chuông tăng lên sau tối đa 20 giây, không có gì bật lên.
- **Đã thêm:**
  - API `/api/thong-bao/?since=<id>` trả về các thông báo mới.
  - `static/js/app.js` hiện một thông báo nổi (toast) ở góc màn hình kèm nút "Xem" mở thẳng đơn, đồng thời ghi số thông báo chưa đọc lên tiêu đề tab, ví dụ "(2) Không gian nhà hàng". Điện thoại rung nhẹ. Nếu trình duyệt đã cho phép thông báo hệ thống thì hiện cả thông báo hệ thống khi tab đang ẩn.
  - Nhà hàng, đầu bếp và shipper được kiểm tra mỗi 10 giây; khách hàng mỗi 20 giây. Khi người dùng quay lại tab, trang kiểm tra ngay.
- **Kiểm tra:**
  - Test xác nhận: đúng nhà hàng của đơn nhận được thông báo, nhà hàng khác không nhận; đầu bếp nhận yêu cầu đặt lịch; không bật lại thông báo cũ.
  - Trên trình duyệt: toast "Có đơn hàng mới…" hiện trong vòng 10 giây.

**Đầu bếp đã có lịch hẹn trùng giờ: "Đầu bếp đã bận trong khung giờ này, vui lòng chọn ngày giờ khác"**
- **Trước khi sửa:**
  - Máy chủ đã chặn đặt trùng với lịch đã xác nhận.
  - Nhưng khách chỉ biết sau khi bấm gửi ở bước cuối, câu báo hiện ở đầu form và có nội dung khác.
- **Đã thêm:**
  - API `/api/dau-bep/<slug>/kiem-tra-lich/`.
  - Ở bước 2 của trang đặt đầu bếp, ngay khi khách chọn giờ, ô bên dưới báo:
    - đỏ: "Đầu bếp đã bận trong khung giờ này, vui lòng chọn ngày giờ khác", kèm các khung giờ đã kín trong ngày;
    - hoặc xanh: "Đầu bếp còn trống từ … đến …".
  - Khi đang bận, nút "Tiếp tục" bị chặn. Nếu vẫn gửi được (ví dụ JS tắt), máy chủ báo đúng câu này ngay cạnh ô "Bắt đầu".
  - Các lỗi lịch khác (ngoài giờ làm, ngày nghỉ, đặt trước dưới 2 giờ) cũng được báo ngay ở bước này.
- **Quy tắc giữ nguyên:**
  - Chỉ lịch đã xác nhận hoặc đang thực hiện mới giữ chỗ.
  - Yêu cầu chưa chốt báo giá không chặn khách khác, để đầu bếp không bị "giữ chỗ ảo".

### 8.2 Lỗi trong báo cáo

| Lỗi | Đã sửa |
|---|---|
| C1 | Khi một ô nhập đang được chọn, thanh điều hướng dưới và nút chat tự ẩn (`body.typing`), nên bàn phím không còn đẩy chúng lên che ô mật khẩu |
| C2 | Thứ có tên (Thứ Hai … Chủ nhật) ở 3 trang. Form đối tác thành ô chọn thứ (migration chỉ đổi choices, dữ liệu giữ nguyên) |
| C3 | Bản APK phát hành không còn hiện hướng dẫn cho lập trình viên mà chỉ người dùng cách nối máy chủ (trang "Ứng dụng" → "Mở trong app", hoặc "Đổi địa chỉ máy chủ"). Đã build lại `android/dist/DavidFood.apk`. Địa chỉ mặc định cố định vẫn cần tên miền (việc làm tay) |
| C4 | **Đính chính:** hộp mật khẩu demo **không** hiện trên link công khai, vì bản đó chạy DEBUG=False. Lúc kiểm thử mình đã thấy nó trên server dev. Vẫn bỏ chữ admin khỏi hộp gợi ý. Việc đổi mật khẩu demo vẫn là việc làm tay |
| M1 | Trên điện thoại, bảng nhỏ (món trong đơn, thực đơn, lịch sử thanh toán, đơn gần đây) hiện thành thẻ có nhãn từng cột. Bảng quản trị có bóng mờ ở mép để báo còn cột cuộn |
| M2 | Thêm khoảng trống cuối trang. Nút chat nhỏ lại và ẩn ở trang đăng nhập, thanh toán, đặt đầu bếp, sổ địa chỉ |
| M3 | Sửa `hanoi_refresh` và dọn 15 địa chỉ nhà hàng (giờ là "12 Phố Duy Tân", trang tự ghép phường) |
| M4 | Thêm `__str__` cho đủ 31 model, ví dụ "FHDEMO00001 · Khi nhận hàng · Thành công" |
| M5 | 100 thông báo cũ đổi "FoodieHome" → "DavidFood". Bước này nằm trong `hanoi_refresh` và có thể chạy lại |
| M6 | Validator tiếng Việt: "Mật khẩu quá ngắn. Mật khẩu phải có ít nhất 10 ký tự." |
| M7 | Khách thấy "Trợ lý DavidFood · trả lời nhanh" với chấm xanh. Admin vẫn thấy trạng thái kỹ thuật |
| M8 | Tab đang mở trên thanh dưới được tô cam (có `aria-current`) |
| M9 | Điểm quán gom thành cụm có số bằng Leaflet.markercluster (chép vào `static/vendor/`). Bấm một quán trong danh sách thì bản đồ tự mở cụm. Ô khoảng cách không còn bị cắt. *Chưa xem lại được trên trình duyệt vì lúc kiểm tra OpenStreetMap không truy cập được* |
| M10 | Lịch chưa có báo giá hiện "Chờ báo giá" thay cho 0đ |
| T1 | Đã đăng nhập mà mở trang đăng nhập thì được chuyển về trang tài khoản |
| T2 | Tiêu đề tab: "Đơn FH… · DavidFood", "Lịch đặt DB… · DavidFood" |
| T3 | Banner FOODIE20 chỉ hiện cho khách vãng lai và khách chưa có đơn. Đối tác và admin không còn thấy nút "Giao đến" |
| T4 | Header lấy địa chỉ mặc định của khách khi chưa chọn vị trí |
| T5 | Hồ sơ đầu bếp và form món ăn bỏ ô đường dẫn ảnh; chỉ còn nút tải ảnh, nếu không tải thì dùng ảnh mặc định |
| T6 | Không còn tự hỏi quyền vị trí khi mở trang hoặc mở app. Trang chỉ hỏi khi bấm "Giao đến" hoặc mở bản đồ |
| T7 | Thêm `aria-label` cho nút phân trang, giỏ hàng, trang quản lý |
| T8 | Form đánh giá và khiếu nại dùng id riêng (`review_…`, `complaint_…`) |
| T9 | Câu lỗi "Giá trị phải lớn hơn hoặc bằng 0." không còn thừa dấu cách. Dòng giảm giá ẩn khi bằng 0 |
| T10 | Ô chọn ghi "Chọn gói dịch vụ", "Chọn danh mục", "Chọn thứ"… thay cho "---------". Header thu gọn khi xoay ngang điện thoại |
