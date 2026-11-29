# DavidFood cho Android

App Android (Kotlin) mở website DavidFood trong một WebView. Mọi chức năng của website đều có trong app: đặt món, thuê đầu bếp, thanh toán, khu vực nhà hàng, đầu bếp, shipper và quản trị. Phần Android bổ sung:

| Chức năng | Cách hoạt động |
|---|---|
| GPS, bản đồ "quanh đây" | Xin quyền vị trí của Android khi trang cần; trang chạy trên `http://localhost` nên trình duyệt cho phép định vị |
| Tải hóa đơn / phiếu đặt / báo cáo PDF | Tải bằng DownloadManager, giữ phiên đăng nhập, lưu vào thư mục Download và tự mở trình xem PDF |
| Ảnh đại diện, ảnh đánh giá, khiếu nại | Mở trình chọn ảnh hoặc tệp của điện thoại |
| Gọi điện, email, chỉ đường, ứng dụng ngân hàng | Liên kết ngoài website được mở bằng ứng dụng tương ứng |
| Điều hướng | Nút Back quay lại trang trước; kéo xuống để tải lại (trừ trang bản đồ) |
| Mất kết nối | Màn hình báo lỗi kèm hướng dẫn, nút "Thử lại" và nút "Đổi địa chỉ máy chủ" |
| Đổi máy chủ | Chọn localhost, link demo https hoặc tên miền VPS; có nút đăng xuất và xóa dữ liệu duyệt |
| Phím tắt | Nhấn giữ icon: Món ăn, Thuê đầu bếp, Đơn hàng, Máy chủ |
| Giữ đăng nhập | Cookie được lưu lại giữa các lần mở app |

Khi chạy trong app, website tự ẩn nút "Cài ứng dụng" (PWA) và nút "In hóa đơn" (WebView không in được, đã có nút tải PDF thay thế). Website nhận ra app qua chuỗi `DavidFoodAndroid/<phiên bản>` trong User-Agent.

## Chạy thử trên máy ảo Android Studio

1. Bật website và nối cổng cho máy ảo. Trong PowerShell, tại thư mục dự án:

   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\start_android.ps1
   ```

   Script chạy `adb reverse tcp:8000 tcp:8000` cho mọi máy ảo hoặc điện thoại đang kết nối, rồi bật website ở cổng 8000. Nếu website đã chạy sẵn (ví dụ bằng VS Code), thêm `-NoServer`. Thêm `-Install` để cài luôn bản debug và mở app.
2. Mở Android Studio, chọn **File → Open**, chọn thư mục `android`. Đợi Gradle sync xong.
3. Chọn máy ảo (ví dụ `Pixel_API_36`) và bấm **Run ▶**.

Khi khởi động lại máy ảo, chạy lại bước 1 (hoặc chỉ `adb reverse tcp:8000 tcp:8000`). Nếu quên bước này, app trên máy ảo tự chuyển sang `http://10.0.2.2:8000/` (địa chỉ của máy tính khi nhìn từ máy ảo). Mọi trang vẫn chạy, riêng GPS không dùng được vì trình duyệt chỉ cho định vị trên https hoặc localhost.

> Nếu máy ảo không khởi động và báo *Insufficient RAM free*, hãy đóng bớt trình duyệt hoặc ứng dụng nặng, hoặc giảm RAM của máy ảo (Device Manager → Edit → RAM 2048 MB).

## Điện thoại thật

- **Cắm USB:** bật *Tùy chọn nhà phát triển → Gỡ lỗi USB*, cắm máy rồi chạy `scripts\start_android.ps1 -Install`. Điện thoại dùng `http://localhost:8000/` như máy ảo.
- **Không cắm dây:** chạy `scripts\demo_public.cmd` để có link `https://…trycloudflare.com`. Trong app, chọn **Đổi địa chỉ máy chủ**, dán link rồi bấm **Lưu và mở**. App chỉ cho dùng `http` với localhost, 127.0.0.1 và 10.0.2.2; máy chủ khác phải dùng https.

## Link demo công khai: web và app chạy song song

Một máy chủ Django và một database phục vụ cùng lúc trình duyệt (máy tính, điện thoại, iPhone) và app Android. Đặt món trên app thì nhà hàng thấy ngay trên web; nhà hàng đổi trạng thái thì app tự cập nhật (trang đơn hàng hỏi lại máy chủ mỗi 12 giây).

1. Trên máy tính: `android\build.ps1 -Release` (một lần, để website có bản cài), rồi nhấp đúp `scripts\demo_public.cmd`. Đợi dòng **LINK DEMO CONG KHAI** `https://xxxx.trycloudflare.com`.
2. **Web:** mở link trên máy tính hoặc điện thoại bất kỳ. Link https nên GPS và nút "Cài ứng dụng" (PWA) đều dùng được.
3. **App trên điện thoại thật:** mở `https://xxxx.trycloudflare.com/ung-dung/` bằng Chrome trên điện thoại, hoặc mở trang đó trên máy tính rồi quét mã QR.
   - Bấm **Tải DavidFood.apk** → cho phép cài từ nguồn không xác định → Cài đặt.
   - Quay lại trang, bấm **Mở trong app DavidFood** → **Kết nối**. App chuyển sang link công khai và ghi nhớ nó.
4. Đăng nhập tài khoản khác nhau ở hai nơi (ví dụ khách trên app, nhà hàng trên web) để xem đơn đi qua lại.

Song song trên một máy tính: website trong VS Code ở cổng 8000 (máy ảo nối qua `adb reverse`) và bản demo ở cổng 8090 (qua tunnel) chạy cùng lúc, dùng chung MySQL. Mỗi lần chạy `demo_public.cmd` cho một link mới: trên điện thoại chỉ cần mở lại `/ung-dung/` của link mới và bấm **Mở trong app**, không phải cài lại app.

Đã kiểm thử (28/11/2026): máy ảo truy cập link qua Internet như một điện thoại thật. Chrome mở `/ung-dung/` (trang, mã QR, tải APK 1,3 MB đều chạy), nút "Mở trong app" mở được app kèm hộp xác nhận, và app chuyển sang link công khai. Khách đặt đơn trên app, nhà hàng chấp nhận trên trình duyệt máy tính, và app tự hiện "Đã xác nhận" kèm thông báo.

## Build từ dòng lệnh

`gradlew.bat` không chạy được khi đường dẫn thư mục có chữ tiếng Việt (`đồ án`), vì Windows chuyển đường dẫn sang bảng mã ANSI khi truyền cho Java. Hãy dùng script dưới đây (Android Studio không bị ảnh hưởng):

```powershell
powershell -ExecutionPolicy Bypass -File android\build.ps1                     # bản debug
powershell -ExecutionPolicy Bypass -File android\build.ps1 -Release            # bản release đã ký: APK + AAB
powershell -ExecutionPolicy Bypass -File android\build.ps1 -Release -ServerUrl https://ten-mien-cua-ban/
```

| Tệp | Dùng để |
|---|---|
| `android\app\build\outputs\apk\debug\app-debug.apk` | Cài thử, có bật gỡ lỗi WebView (chrome://inspect) |
| `android\app\build\outputs\apk\release\app-release.apk` | Gửi để cài trực tiếp (khoảng 1,3 MB) |
| `android\app\build\outputs\bundle\release\app-release.aab` | Tải lên Google Play Console |

- `-ServerUrl` đổi địa chỉ máy chủ mặc định của bản build (mặc định là `http://localhost:8000/`, có thể đặt sẵn trong `gradle.properties` qua `davidfood.serverUrl`). Người dùng vẫn đổi được địa chỉ trong app.
- Lần build release đầu tiên, script tạo khóa ký `android\keystore\davidfood-release.jks`, mật khẩu ghi trong `android\keystore.properties`. **Hãy sao lưu cả hai tệp này.** Mọi bản cập nhật sau phải ký bằng cùng một khóa. Hai tệp này đã nằm trong `.gitignore`, không đưa lên Git.
- Bản debug và bản release ký bằng hai khóa khác nhau. Muốn chuyển từ bản này sang bản kia trên cùng một máy, phải gỡ bản cũ trước.

## Cấu trúc

```text
android/
  app/src/main/java/vn/davidfood/app/
    MainActivity.kt      WebView, tải tệp, chọn ảnh, GPS, liên kết ngoài, màn hình lỗi, Back
    SettingsActivity.kt  đổi địa chỉ máy chủ, xóa dữ liệu duyệt
    ServerConfig.kt      lưu địa chỉ máy chủ, kiểm tra http/https, nhận biết máy ảo
  app/src/main/res/      giao diện, icon (mũ đầu bếp), chuỗi tiếng Việt, network_security_config, phím tắt
  build.ps1              build debug/release (tạo khóa ký lần đầu)
scripts/start_android.ps1  bật website + adb reverse (+ cài app)
```

Thông số: minSdk 26 (Android 8.0), targetSdk/compileSdk 36, Android Gradle Plugin 9.3.1 (Kotlin tích hợp sẵn), Gradle 9.5, JDK của Android Studio.

## Đã kiểm thử (máy ảo Pixel, Android 16, WebView 133)

- Website hiển thị đầy đủ, không bị thanh trạng thái che; hộp xin quyền vị trí của Android hiện ra và GPS lấy được "Vị trí hiện tại".
- Đăng nhập tài khoản demo; vẫn còn đăng nhập sau khi tắt hẳn rồi mở lại app.
- "Tải hóa đơn PDF": tệp `hoa-don-FHDEMO00001.pdf` được lưu vào Download và tự mở trong trình xem PDF, tiếng Việt hiển thị đúng.
- Nút "In hóa đơn" bị ẩn trong app; nút Back quay lại đúng trang trước.
- Bật chế độ máy bay: app thử `10.0.2.2`, rồi hiện màn hình lỗi; "Thử lại" quay về `localhost` khi có mạng lại.
- Không có `adb reverse`: app tự chuyển sang `10.0.2.2` và tải được trang.
- Màn hình máy chủ: từ chối `http://example.com` (bắt buộc https); bố cục đúng khi bàn phím mở.
- Bản release (đã qua R8, đã ký) cài và chạy được; phím tắt "Thuê đầu bếp" mở đúng trang.
