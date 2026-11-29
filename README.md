# DavidFood — Ăn ngon mỗi ngày, đầu bếp đến tận nhà

Mã nguồn: https://github.com/nhatdzai007/davidfood · Web chạy thật: https://davidfood.food

Website đồ án **đặt món ăn, thuê đầu bếp theo yêu cầu và gợi ý thực đơn thông minh**, viết bằng Python/Django, Django Templates và MySQL 8/utf8mb4. Chạy trực tiếp trên Windows, không dùng Docker hay SQLite. Các luồng chính hoạt động với dữ liệu MySQL, không có dashboard KPI cố định.

## Mở website trong workspace hiện tại

Môi trường đã được cài trong `.venv`. Database là `foodiehome_db` (tên nội bộ giữ từ tên cũ FoodieHome, người dùng không nhìn thấy); cổng MySQL lấy theo `DB_PORT` trong `.env`. Hiện `.env` trỏ tới MySQL của máy ở **127.0.0.1:3306**. Dự án còn kèm một MySQL riêng ở **127.0.0.1:3307** (dữ liệu trong `.runtime/mysql-data`); `scripts\start_local.ps1` tự bật nó nếu chưa chạy. Muốn dùng bản riêng này thì đặt `DB_PORT=3307`.

Mở **http://127.0.0.1:8000/** nếu server đang chạy. Khi cần chạy lại:

```powershell
cd "C:\đồ án\deadlineCai\deadlineCai"    # thư mục chứa manage.py
powershell -ExecutionPolicy Bypass -File scripts\start_local.ps1
```

Script bật MySQL riêng nếu cần, rồi chạy Django. Dừng Django bằng Ctrl+C. MySQL riêng tiếp tục chạy để giữ kết nối; nếu cần dừng, hãy xác định đúng tiến trình `mysqld.exe` có `--datadir` trỏ tới `.runtime/mysql-data`, không dừng dịch vụ MySQL80 của máy.

## Cài trên một máy Windows mới

Cài Python 3.11/3.12, MySQL Server 8.x và VS Code. Trong terminal PowerShell tại thư mục dự án:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Nếu PowerShell chặn Activate.ps1, dùng `Set-ExecutionPolicy -Scope Process Bypass` cho terminal này hoặc gọi trực tiếp `.venv\Scripts\python.exe`.

Sửa mật khẩu mẫu trong `scripts/create_database.sql`, chạy qua MySQL Workbench bằng tài khoản được phép tạo database/user. SQL chỉ cấp quyền cho `foodiehome_db` và `test_foodiehome_db`. Sau đó sửa `.env` theo tài khoản và cổng MySQL của bạn; cổng mặc định ở máy mới là 3306. Đặt SECRET_KEY ngẫu nhiên:

```powershell
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
python manage.py check
python manage.py migrate
python manage.py seed_data
python manage.py runserver
```

Migrations đã được cung cấp; chỉ cần `migrate`. Không cần chạy `makemigrations` trừ khi sửa model. Biến môi trường đặt trong Windows/PowerShell, systemd hoặc script **được ưu tiên hơn** `.env` (VD `$env:DEBUG='False'` có tác dụng); riêng giá trị DEBUG không phải true/false (như `DEBUG=release` của một số công cụ phát triển) bị bỏ qua để `.env` vẫn áp dụng. Nếu Windows của bạn có sẵn biến trùng tên (VD `ANTHROPIC_API_KEY`), giá trị đó sẽ thắng `.env`.

Triển khai lên VPS Linux (nginx + gunicorn + MySQL + Redis + HTTPS): xem [DEPLOY.md](DEPLOY.md).

Ảnh và các thư viện UI cần thiết đã lưu trong `static/`. Nếu bị thiếu, chạy `python scripts/fetch_assets.py` khi có internet. Font có fallback tiếng Việt khi offline. `requirements.lock.txt` ghi chính xác các thư viện đã cài trong môi trường kiểm thử, gồm cả Playwright.

## Mở link demo công khai

Cho thầy cô/bạn bè mở website từ điện thoại hay máy khác qua **Cloudflare Quick Tunnel** (miễn phí, không cần tài khoản), trong khi website vẫn chạy trên máy Windows này:

1. Bật MySQL như khi chạy bình thường.
2. Nhấp đúp `scripts\demo_public.cmd` (hoặc chạy lệnh dưới đây trong PowerShell tại thư mục dự án).
3. Đợi dòng **LINK DEMO CONG KHAI** hiện ra, dạng `https://xxxx.trycloudflare.com`. Link đã được copy sẵn vào clipboard; dán vào Zalo/Messenger để gửi. Nếu mở chưa được, đợi 10–30 giây rồi tải lại trang.
4. Dừng bằng **Ctrl+C** (tắt cả website lẫn tunnel). Nếu chạy bằng `demo_public.cmd` và hiện câu hỏi `Terminate batch job (Y/N)?`, gõ **N** rồi Enter để cửa sổ còn mở cho bạn đọc thông báo.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\demo_public.ps1            # cổng mặc định 8090
powershell -ExecutionPolicy Bypass -File scripts\demo_public.ps1 -Port 8091 # nếu 8090 đang bận
powershell -ExecutionPolicy Bypass -File scripts\demo_public.ps1 -NoTunnel  # chỉ thử trên máy này: http://127.0.0.1:8090
```

- Lần đầu chạy, script tự tải `cloudflared.exe` bản chính thức của Cloudflare vào `.runtime\cloudflared\` (có kiểm tra chữ ký số). Nếu bị chặn, cài bằng `winget install --id Cloudflare.cloudflared -e` rồi chạy lại.
- Link mở được trên mọi điện thoại khi máy tính còn bật và script còn chạy. **Mỗi lần chạy là một link mới.**
- Link là **https** nên GPS trên điện thoại (bản đồ quanh đây, chia sẻ vị trí) hoạt động.
- Script chỉ đặt biến môi trường cho lần chạy này (`DEBUG=False`, cookie bảo mật, WhiteNoise phục vụ file tĩnh, `SERVE_MEDIA=True` cho ảnh tải lên), không sửa `.env`. Nếu `.env` chưa có `SECRET_KEY` thật, script tạo một key ngẫu nhiên lưu ở `.runtime\demo_secret.txt` để phiên đăng nhập không mất khi chạy lại.
- Trợ lý tư vấn trên link công khai: có `ANTHROPIC_API_KEY` (trong `.env` hoặc biến môi trường) thì dùng Claude API (tính phí, giới hạn bởi `CHAT_DAILY_TOKEN_LIMIT`), không có thì dùng chế độ kịch bản miễn phí. **claude-server không bao giờ được dùng trên link công khai**, vì nó chạy bằng tài khoản Claude cá nhân của bạn.
- Những gì bị lộ ra ngoài: toàn bộ website và dữ liệu trong database hiện tại, kể cả **các tài khoản demo với mật khẩu công khai `Demo@123456`** (có cả tài khoản quản trị). Script cảnh báo nếu các tài khoản này chưa đổi mật khẩu. Nếu gửi link rộng rãi, hãy đổi mật khẩu các tài khoản demo trước (Tài khoản → Đổi mật khẩu). Vì link chạy với `DEBUG=False`, `DEMO_MODE` tự tắt: trang đăng nhập không hiện hộp tài khoản demo và không có "Ví điện tử demo".
- Log của website: `.runtime\demo-server-error.log`; log của tunnel: `.runtime\demo-tunnel-error.log`.

## Xác thực email khi đăng ký và gửi email thật

Tài khoản tự đăng ký phải xác thực email mới đăng nhập được:

1. **Kiểm tra lúc đăng ký**:
   - Email phải đúng định dạng (chỉ ký tự không dấu, không có hai dấu chấm liền nhau, tên miền hợp lệ).
   - Tên miền phải **tồn tại và nhận thư**: hệ thống tra DNS bản ghi MX, ví dụ `@gmail.com` hợp lệ, `@example.com` không nhận thư.
   - Không dùng email tạm thời (yopmail, mailinator…); khi gõ nhầm (`gmial.com`) sẽ có gợi ý sửa.
2. **Email không tồn tại** được báo theo hai lớp:
   - *Ngay khi bấm Đăng ký*: hỏi máy chủ thư của tên miền (SMTP, cổng 25, không gửi thư) xem hộp thư có tồn tại. Gmail/Outlook trả lời `550 5.1.1` nếu không có → form báo **“Email không tồn tại”**. Mạng gia đình và nhiều VPS chặn cổng 25: khi đó lớp này tự bỏ qua (lần đầu chờ vài giây, sau đó nghỉ 1 giờ) để không làm chậm đăng ký.
   - *Sau khi gửi mã*: nếu thư bị trả lại vì địa chỉ không có thật, trang nhập mã tự phát hiện (đọc thư báo lỗi “Address not found” trong hộp thư Gmail gửi đi, qua IMAP) và hiện **“Email không tồn tại”** kèm ô đổi email. Lớp này cần cấu hình Gmail ở mục dưới.
   - Máy chủ “nhận mọi địa chỉ” (catch-all) hoặc từ chối vì chính sách thì không kết luận là không tồn tại; mã xác thực quyết định.
   - Mỗi khách chỉ được hỏi tối đa 20 lần/giờ, để form không bị dùng dò hàng loạt email.
3. **Chứng minh hộp thư có thật**: hệ thống gửi một email chứa **mã 6 số** (hiệu lực 15 phút, sai tối đa 5 lần) và một **liên kết** (hiệu lực 3 ngày). Nhập mã ở trang `/tai-khoan/xac-thuc-email/` hoặc bấm liên kết thì tài khoản mới được mở.
4. Có nút **Gửi lại mã** (cách nhau 60 giây, tối đa khoảng 10 lần/ngày) và mục **Đổi sang email khác** nếu nhập nhầm.
5. Đăng nhập bằng tài khoản chưa xác thực sẽ bị chặn, kèm nút dẫn tới trang nhập mã.

Tài khoản tạo bằng dữ liệu mẫu hoặc do quản trị viên tạo được coi là đã xác thực.

### Gửi email thật (Gmail)

Nếu chưa cấu hình, email chỉ được **in ra cửa sổ chạy server**; trang nhập mã cũng nhắc điều này. Gmail **không nhận thư gửi thẳng từ mạng gia đình** (báo lỗi "550 5.7.1 The IP you're using to send mail is not authorized"), nên phải gửi qua một tài khoản Gmail có Mật khẩu ứng dụng.

**Cách nhanh:** chạy `scripts\setup_email.cmd` (hoặc `.venv\Scripts\python.exe scripts\setup_email.py`). Script hỏi địa chỉ Gmail và Mật khẩu ứng dụng (gõ ẩn), thử đăng nhập Gmail, ghi vào `.env` rồi gửi một thư thử. Sau đó khởi động lại website.

**Hoặc làm tay:**

1. Vào tài khoản Google dùng để gửi → bật **Xác minh 2 bước**.
2. Mở https://myaccount.google.com/apppasswords → tạo **Mật khẩu ứng dụng** (16 ký tự).
3. Điền vào `.env` (không đưa file này lên GitHub):
   ```
   EMAIL_HOST_USER=ten.tai.khoan@gmail.com
   EMAIL_HOST_PASSWORD=abcdefghijklmnop
   ```
4. Khởi động lại server. Email gửi từ `DavidFood <ten.tai.khoan@gmail.com>`.

`EMAIL_CHECK_MAILBOX=False` tắt bước hỏi máy chủ thư (nên tắt nếu mạng chặn cổng 25 và bạn không muốn lần đăng ký đầu tiên phải chờ vài giây). `EMAIL_CHECK_DNS=False` tắt bước tra DNS (chỉ nên dùng khi máy không có mạng). Khi mạng không tra được DNS, hệ thống vẫn cho đăng ký vì mã xác thực vẫn chứng minh được hộp thư.

## Tài khoản demo

| Vai trò | Email |
|---|---|
| Quản trị viên | admin@davidfood.local |
| Khách hàng | customer@davidfood.local |
| Chủ Cơm Nhà Việt | restaurant@davidfood.local |
| Đầu bếp Nguyễn Minh Tuấn | chef@davidfood.local |
| Người giao hàng Cầu Giấy | shipper@davidfood.local |
| Đối tác chưa duyệt | pending@davidfood.local |

Mật khẩu các tài khoản seed: **Demo@123456**. Password được hash; logic đăng nhập không có ngoại lệ cho demo. Tài khoản chỉ được tạo khi `DEBUG=True` và `DEMO_MODE=True`. Seed chạy lại giữ mật khẩu đã đổi.

## Chức năng theo vai trò

Guest có thể xem/tìm/lọc món, nhà hàng, đầu bếp, đánh giá và ưu đãi; dùng gợi ý; đăng ký/đăng nhập. Đặt món, thuê đầu bếp và đánh giá yêu cầu đăng nhập đúng vai trò.

Khách hàng có hồ sơ/avatar, địa chỉ, đổi/quên mật khẩu local, sở thích, yêu thích; giỏ một nhà hàng/topping; checkout, phí giao server, voucher; COD/ví/QR mô phỏng; lịch sử, timeline polling, hủy đơn pending, đặt lại, in hóa đơn; booking wizard, báo giá theo phiên bản, xác nhận; review sau hoàn thành, khiếu nại/ảnh, thông báo và phản hồi gợi ý.

Nhà hàng quản lý hồ sơ, ảnh, menu/stock/trạng thái, giờ hoạt động và topping. Xử lý đơn pending → accepted → preparing → ready_for_pickup. Dashboard và CSV tính từ các đơn thực, chỉ trong phạm vi sở hữu.

Đầu bếp quản lý hồ sơ/chuyên môn/gói, giờ tuần và ngày nghỉ. Gửi báo giá tách tiền công/nguyên liệu/di chuyển/phụ thu/giảm giá, lưu phiên bản; xử lý yêu cầu và tiến độ. Xác nhận lịch có khóa đầu bếp để tránh trùng khi hai yêu cầu đến cùng lúc. Khách xác nhận dịch vụ hoàn thành sau bước awaiting_completion.

Shipper có trạng thái sẵn sàng, khu vực/phương tiện, nhận đơn duy nhất, xác nhận đến/lấy/đang giao/đã giao, lịch sử và thu nhập mô phỏng.

Admin có dashboard tổng quan, phê duyệt/khóa đối tác; 25 nhóm quản lý với search/phân trang và form phù hợp; món/danh mục/nhà hàng/đầu bếp/gói/lịch/đơn/giao hàng/voucher/banner/review/khiếu nại/thông báo/cấu hình/audit, phản hồi khiếu nại và CSV. Trạng thái và snapshot giao dịch cập nhật qua service; Django Admin cung cấp màn hình xem dữ liệu, không cho sửa tiền hoặc xóa lịch sử tùy ý.

## Nhắn tin với nhà hàng, đầu bếp (trả lời tự động + người thật)

- **Khách hàng:** bấm “Nhắn tin với nhà hàng” (trang quán, trang đơn hàng) hoặc “Nhắn tin hỏi trước” (trang đầu bếp, trang lịch đặt). Hộp thư ở `/tin-nhan/`.
- **Trả lời tự động:** trợ lý (`apps/messaging/bot.py`) trả lời ngay thay mặt quán hoặc đầu bếp, bằng dữ liệu thật:
  - quán: thực đơn, giá, thành phần và dị ứng, giờ mở cửa, địa chỉ, phí giao, mã giảm giá, tình trạng đơn của chính khách;
  - đầu bếp: gói và giá, lịch trống theo ngày (kể cả khung đã kín), khu vực, món sở trường, đi chợ, tình trạng lịch đặt.

  Mỗi tin của trợ lý có nhãn “Tự động”; khách hỏi “có phải người thật không” thì trợ lý nói thật là trả lời tự động. Có `ANTHROPIC_API_KEY` thì Claude viết lại câu trả lời cho tự nhiên hơn, vẫn chỉ dùng dữ kiện đó.
- **Chuyển sang người thật:**
  - khách bấm “Gặp người thật” hoặc nhắn “cho gặp nhân viên”;
  - khách phàn nàn (nguội, sai món, giao chậm…): trợ lý xin lỗi rồi tự chuyển;
  - nhà hàng hoặc đầu bếp bấm “Tiếp quản”, hoặc gửi tin trả lời là tự động tiếp quản.

  Từ lúc đó trợ lý im lặng. Một trong hai bên bấm “Bật trả lời tự động” để trợ lý trả lời tiếp.
- **Thông báo:** đối tác nhận thông báo bật lên khi có tin mới (mỗi lượt tin chưa đọc chỉ báo một lần). Khi khách cần người thật, phàn nàn, hoặc trợ lý không trả lời được thì báo gấp, và hộp thư ghi “Cần bạn trả lời”. Khách nhận thông báo khi đối tác trả lời.

## Dữ liệu mẫu và database

`python manage.py seed_data` tạo **18 danh mục, 15 nhà hàng, 135 món có tên riêng, 50 khách hàng, 15 đầu bếp, 45 gói dịch vụ, 10 shipper, 200 đơn, 80 booking, 100 review, 15 voucher, 6 banner, 100 notification và 20 khiếu nại**.

Seed đã chạy hai lần, số lượng giữ nguyên. Chỉ các bản ghi chưa có được thêm; không xóa dữ liệu người dùng. `--reset` là làm mới giá/ảnh danh mục demo, **không xóa database**; bị từ chối nếu có user/giao dịch ngoài seed. Để làm một lần demo hoàn toàn mới, dùng database phát triển mới thay vì xóa dữ liệu thật.

39 model nghiệp vụ và các bảng nối M2M. Tiền dùng Decimal, đơn lưu snapshot tên/giá/options. Foreign keys PROTECT bảo toàn lịch sử. Trạng thái, giá, ownership, stock và lượt voucher được kiểm tra tại server trong transaction.

Sơ đồ và từ điển bảng: [DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md), [ERD.md](docs/ERD.md). Thuật toán gợi ý: [RECOMMENDATION_ALGORITHM.md](docs/RECOMMENDATION_ALGORITHM.md).

## Cấu trúc mã nguồn

```text
config/             settings, urls, wsgi, test settings (MySQL)
apps/accounts/      user, authentication, địa chỉ, preferences, permissions
apps/catalog/       nhà hàng, danh mục, món, topping, favorites, selectors
apps/commerce/      cart, orders, payments, vouchers, delivery, services
apps/chefs/         chef, package, schedule, booking, quote, services
apps/intelligence/  thuật toán Python, query/result/feedback/interaction
apps/core/          dashboards, quản trị, review, complaint, notification, seed
templates/          giao diện tiếng Việt, components, error và auth pages
static/             CSS, JS, ảnh, vendor UI local
tests/              nghiệp vụ, HTTP, permission, concurrency, browser E2E
scripts/            startup, test runner, kiểm tra trang, tải ảnh, schema docs
deploy/             gunicorn, nginx, systemd, .env mẫu cho VPS, script sao lưu (xem DEPLOY.md)
docs/               tài liệu đồ án, kết quả thực thi, screenshots
```

## Chạy kiểm thử

MySQL user cần quyền trên `test_foodiehome_db`; test dùng database riêng, không chạy lên dữ liệu trình diễn. Chạy từng bộ tuần tự, vì dùng chung tên test database.

```powershell
.venv\Scripts\python.exe scripts\run_tests.py
.venv\Scripts\python.exe scripts\check_pages.py
```

Lệnh tương đương kiểm thử backend:

```powershell
python manage.py test tests --settings=config.test_settings --noinput
```

E2E trình duyệt cần Playwright:

```powershell
python -m pip install -r requirements-dev.txt
$env:PLAYWRIGHT_BROWSERS_PATH = "$PWD\.runtime\browsers"
python -m playwright install chromium
python scripts/run_browser_tests.py
```

Runner trình duyệt tạo Django static live server và MySQL test database riêng. Chỉ runner này đặt `DJANGO_ALLOW_ASYNC_UNSAFE` do private event loop của Playwright sync; không có biến này trong server hoặc settings ứng dụng.

Kết quả thực tế được lưu tự động, không ghi PASS cho test chưa chạy:

- Backend (chạy ngày 28/11/2026): **475 test, 474 PASS, 1 bỏ qua, 0 lỗi**, gồm 4 kiểm thử đồng thời trên MySQL. [TEST_CASES.md](docs/TEST_CASES.md), [TEST_RESULTS.json](docs/TEST_RESULTS.json).
- Trình duyệt (chạy lại 28/11/2026): [E2E_RESULTS.json](docs/E2E_RESULTS.json); 12 kịch bản E2E và 2 bộ responsive, 14/14 PASS.
- Responsive (chạy lại 28/11/2026): **147 lượt kiểm tra trang × viewport, không tràn ngang**. [UI_TEST_RESULTS.json](docs/UI_TEST_RESULTS.json) và [UI_AUTH_TEST_RESULTS.json](docs/UI_AUTH_TEST_RESULTS.json), 7 viewport: 360/375/390/768/1024/1366/1920.
- 127 trang/biểu mẫu của các vai trò và quản trị: [PAGE_CHECK_RESULTS.json](docs/PAGE_CHECK_RESULTS.json).
- Ảnh trang chủ: [desktop](docs/screenshots/home-desktop.png), [mobile](docs/screenshots/home-mobile.png).

## Trợ lý AI qua claude-server

Trợ lý DavidFood (khung chat nổi và khung chat ở trang Gợi ý món) có thể trả lời bằng Claude thông qua **claude-server**, một máy chủ LLM chuẩn OpenAI chạy trên chính máy này. Website tra cứu dữ liệu thật (món, giá, nhà hàng, khuyến mãi) bằng bộ kịch bản rồi gửi kèm cho LLM viết câu trả lời; lời nhắc hệ thống nằm ở `prompts/system.md`.

1. Bật claude-server (máy đã chạy `claude login`):

```powershell
cd <đường dẫn>\hermesqa\claude-server
npm install
npm start          # http://localhost:3100/v1
curl.exe http://localhost:3100/health    # {"ok":true,"running":0,"waiting":0}
```

2. Chạy website như bình thường (`python manage.py runserver`). Không có `ANTHROPIC_API_KEY` thì chế độ `auto` tự dùng claude-server. Chấm tròn trong khung chat: xanh = AI sẵn sàng, đỏ = máy chủ AI chưa chạy (đang trả lời tự động).

| Biến `.env` | Mặc định | Ý nghĩa |
|---|---|---|
| `CHAT_BACKEND` | `auto` | `auto`: Claude API nếu có `ANTHROPIC_API_KEY`, không thì claude-server nếu có `LLM_BASE_URL`, không thì kịch bản; `local`, `claude`, `rules` để ép một chế độ |
| `LLM_BASE_URL` | `http://localhost:3100/v1` | Địa chỉ claude-server; để trống để tắt |
| `LLM_API_KEY` | `none` | Giá trị giả, claude-server không kiểm tra; không điền key thật |
| `LLM_MODEL` | `claude-sonnet-5-5` | Hoặc `claude-opus-5-5`, `claude-haiku-5-5`, `claude-fable-5-1` |
| `LLM_TIMEOUT` | `300` | Số giây chờ tối đa mỗi câu trả lời |
| `SYSTEM_PROMPT_FILE` | `prompts/system.md` | Lời nhắc hệ thống; không được chứa cụm "JSON" + "object" (claude-server sẽ cắt câu trả lời) |
| `CHAT_HISTORY_LIMIT` | `20` | Số tin nhắn cũ gửi kèm mỗi lượt |

API JSON cho thử nghiệm (chỉ dùng dữ liệu công khai, không đọc đơn hàng/giỏ hàng của tài khoản nào):

```powershell
# Windows PowerShell 5.1: gửi thân JSON dạng byte UTF-8 (curl.exe -d "{\"...\"}" bị PowerShell cắt sai tham số)
$body = '{"session_id":"demo-session-7f3k9q","message":"Có món chay nào dưới 50k?"}'
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/chat -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($body))
# reply: "...", usage: {prompt_tokens, completion_tokens, total_tokens}, mode: "llm"
Invoke-RestMethod http://127.0.0.1:8000/api/health
# ok: True, backend: local, model: claude-sonnet-5-5, llm: {ok, running, waiting, error}
```

`session_id` (8–64 ký tự chữ, số, `_`, `-`) do bạn tự đặt; lịch sử được gắn với địa chỉ IP gửi yêu cầu + `session_id`, nên nên dùng chuỗi ngẫu nhiên. Lỗi trả về `{"error": "...", "kind": "..."}`: 503 khi claude-server chưa chạy, máy chưa `claude login` hoặc đang bận (`busy`), 504 khi quá thời gian, 500/502 cho lỗi khác. `/api/health` thêm `"reason": "not_logged_in"` khi claude-server vẫn chạy nhưng lần gọi gần nhất bị từ chối vì chưa đăng nhập.

Giới hạn: claude-server không hỗ trợ stream nên mỗi câu trả lời phải chờ trọn vẹn 10–60 giây (khung chat hiện bộ đếm giây); dùng chung một tài khoản Claude cá nhân; chỉ xử lý 2 yêu cầu cùng lúc, yêu cầu thứ ba phải xếp hàng; lịch sử của `/api/chat` lưu trong MySQL (bảng `intelligence_apichathistory`; khóa là mã băm SHA-256 của IP + `session_id` nên không lưu IP thô), còn nguyên sau khi khởi động lại và tự xóa sau 7 ngày không dùng. Khi claude-server tắt hoặc lỗi, khung chat vẫn trả lời bằng dữ liệu từ bộ kịch bản kèm một dòng thông báo.

## Lưu ý nghiệp vụ và giới hạn

Thanh toán và hoàn tiền là demo; không tích hợp cổng thu tiền thật. Email (mã xác thực đăng ký, đặt lại mật khẩu) được gửi thật qua Gmail khi `.env` có `EMAIL_HOST_USER`/`EMAIL_HOST_PASSWORD`; nếu chưa cấu hình thì chỉ in ra cửa sổ chạy server. Tọa độ tính đường chim bay, không GPS/tuyến đường giao thực tế. Calo và thành phần do nhà hàng khai báo; thuật toán không bảo đảm an toàn dị ứng. Mã voucher đã ghi nhận sử dụng không được tự mở lại khi hủy đơn.

### Phần nâng cao đã bổ sung (28/11/2026)

- **Dashboard quản trị:** thêm biểu đồ doanh thu 12 tháng (tiền món và dịch vụ đầu bếp), khách hàng mới theo tháng và top 5 nhà hàng theo giá trị đơn hoàn thành.
- **Bộ lọc đầu bếp:** lọc theo ngày còn trống (đầu bếp có làm việc thứ đó, không khai báo nghỉ và chưa có lịch xác nhận), số năm kinh nghiệm, số sao tối thiểu, đang nhận lịch; sắp xếp theo giá, đánh giá, kinh nghiệm.
- **Bộ lọc nhà hàng:** theo loại ẩm thực, đang mở cửa, chỉ nhà hàng đặt món được, số sao tối thiểu; sắp xếp theo đánh giá hoặc tên.
- Bộ lọc được giữ nguyên khi chuyển trang.
- **Lịch đầu bếp dạng tháng:** kéo nhãn "ngày nghỉ" vào một ô để thêm ngày nghỉ, kéo ngày nghỉ sang ô khác để đổi ngày. Server kiểm tra lại mọi quy tắc: không chọn ngày quá khứ, không trùng ngày đã có lịch xác nhận, không trùng ngày nghỉ khác. Trên điện thoại thì chạm vào ngày để điền form.
- **Xuất PDF:** hóa đơn đơn hàng (`/don-hang/<id>/hoa-don.pdf`), phiếu đặt đầu bếp kèm báo giá (`/lich-dat/<id>/phieu.pdf`) và báo cáo doanh thu (`/bao-cao/xuat-pdf/`), dùng reportlab + font DejaVu Sans đóng gói sẵn nên hiển thị được tiếng Việt trên cả Windows lẫn Linux.
- **Cài như ứng dụng (PWA):** có manifest, service worker và trang ngoại tuyến `/ngoai-tuyen/`. Nút "Cài ứng dụng DavidFood" hiện ra trên Chrome/Edge/Android; trên iPhone dùng Safari → Chia sẻ → Thêm vào MH chính. Chỉ hoạt động qua `http://127.0.0.1` hoặc link https (tunnel/VPS). Chỉ cache file tĩnh, không cache trang cá nhân.
- **Ảnh riêng cho từng món (135 món):** ảnh thật từ Wikimedia Commons, chỉ dùng giấy phép tự do (CC0, Public domain, CC BY, CC BY-SA), đã cắt về 800×600 trong `static/images/dishes/`. Tác giả và giấy phép từng ảnh xem ở trang `/nguon-anh/` (link "Nguồn ảnh món ăn" dưới footer) và [docs/IMAGE_CREDITS.md](docs/IMAGE_CREDITS.md). Tải lại hoặc đổi ảnh bằng `python scripts/fetch_dish_images.py` (biến `PICKS` để chọn file cụ thể).
- **Toàn bộ dữ liệu mẫu ở Hà Nội:** nhà hàng, địa chỉ khách, đơn hàng, lịch đầu bếp nằm trên các phố thật quanh ĐH Greenwich (Duy Tân, Trần Thái Tông, Xuân Thủy, Trung Kính…). Các món mang chất miền Nam đổi sang món Hà Nội (Chả cá Lã Vọng, Bún thang, Cà phê trứng, Nem chua nướng…). Database cũ còn địa chỉ Sài Gòn thì chạy `python manage.py hanoi_refresh` (chạy lại nhiều lần vẫn an toàn, giữ nguyên lịch sử đơn).
- **Lịch sử trợ lý `/api/chat`** lưu trong MySQL, không mất khi khởi động lại.
- **Chọn vị trí giao hàng kiểu app giao đồ ăn:** header hiện tên đường đang giao đến (trên mobile là thanh "Giao đến" dưới header). Bấm vào sẽ mở hộp chọn vị trí gồm: ô tìm địa chỉ có gợi ý khi gõ (có thể gõ không dấu, dùng phím ↑/↓/Enter), "Dùng vị trí hiện tại", "Chọn trên bản đồ", địa chỉ đã lưu và các lần tìm gần đây. Bản đồ dùng ghim cố định ở giữa: kéo bản đồ, tên đường tự cập nhật, rồi bấm "Giao đến vị trí này". Sổ địa chỉ dùng cùng bản đồ đó để ghim tọa độ, khách không phải gõ vĩ độ/kinh độ, tên đường và phường được gợi ý sẵn. Việc tìm địa chỉ chạy trên server (`/api/dia-chi/tim/`, `/api/dia-chi/vi-tri/`) qua Photon/Nominatim (OpenStreetMap), dự phòng bằng Esri; có cache, giới hạn 60 lượt/phút/IP và gửi Nominatim tối đa 1 yêu cầu/giây theo chính sách của dịch vụ. Nếu mất mạng thì vẫn kéo ghim trên bản đồ được.
- **Ứng dụng Android (Android Studio):** thư mục `android/`, hướng dẫn chi tiết ở [android/README.md](android/README.md).
  - Chạy thử: `powershell -ExecutionPolicy Bypass -File scripts\start_android.ps1` để bật website và nối cổng bằng `adb reverse` (tùy chọn `-NoServer`, `-Install`), rồi mở thư mục `android/` trong Android Studio và bấm Run.
  - Đóng gói: `android\build.ps1` cho bản debug, `android\build.ps1 -Release` cho APK đã ký và AAB.
  - Keystore ký app (`android\keystore\` và `android\keystore.properties`) không được đưa lên git, **phải tự sao lưu**: mất keystore thì không cập nhật được app đã phát hành.
  - Trong app, trang web được tải qua `http://localhost:8000` nên vị trí GPS vẫn dùng được. Nút in/xuất và nút "Cài ứng dụng" được ẩn trong app.

**Vẫn chưa đáp ứng:** ảnh nhà hàng và đầu bếp còn dùng chung (135 món đã có ảnh riêng). Chưa có cổng thanh toán thật và chưa theo dõi GPS của shipper theo thời gian thực. Đối chiếu cụ thể ở [REQUIREMENTS.md](docs/REQUIREMENTS.md).

Hướng phát triển tiếp: bổ sung ảnh của từng món/đối tác, đánh giá relevance bằng dataset thực, cổng thanh toán (VNPay/MoMo) và GPS nếu cần triển khai thương mại.

Toàn bộ tài liệu đồ án: [tổng quan](docs/PROJECT_OVERVIEW.md), [kiến trúc](docs/ARCHITECTURE.md), [use case](docs/USE_CASE.md), [activity](docs/ACTIVITY_DIAGRAMS.md), [sequence](docs/SEQUENCE_DIAGRAMS.md), [API](docs/API_DOCUMENTATION.md), [hướng dẫn người dùng](docs/USER_GUIDE.md), [kịch bản demo](docs/DEMO_SCENARIOS.md), [nguồn ảnh](docs/ASSET_CREDITS.md).
