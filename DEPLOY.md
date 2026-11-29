# Triển khai DavidFood lên VPS Linux (Ubuntu 24.04)

Hướng dẫn từng bước đưa website lên Internet với tên miền riêng và HTTPS. Mô hình:

```text
Trình duyệt ──https──> nginx (:443, chứng chỉ Let's Encrypt)
                          ├── /static/  → thư mục staticfiles/ (file tĩnh đã collectstatic)
                          ├── /media/   → thư mục media/ (ảnh người dùng tải lên)
                          └── còn lại   → gunicorn 127.0.0.1:8001 → Django
                                             ├── MySQL 8 (dữ liệu)
                                             ├── Redis (giới hạn tốc độ, khóa chat dùng chung giữa các worker)
                                             └── Claude API (trợ lý AI, nếu có ANTHROPIC_API_KEY)
```

Quy ước trong tài liệu: mã nguồn ở `/srv/davidfood/app`, website chạy bằng user hệ thống `davidfood`, tên miền ví dụ `example.com` (thay bằng tên miền của bạn ở **mọi chỗ**). Lệnh bắt đầu bằng `sudo` chạy trên VPS; lệnh PowerShell chạy trên máy Windows của bạn.

File cấu hình sẵn trong thư mục `deploy/`:

| File | Dùng để |
|---|---|
| `deploy/.env.production.example` | Mẫu `.env` cho máy chủ (giải thích từng biến) |
| `deploy/gunicorn.conf.py` | Cấu hình gunicorn (127.0.0.1:8001, gthread, timeout 330 s cho chat AI) |
| `deploy/nginx/davidfood.conf`, `deploy/nginx/davidfood-proxy.conf` | Site nginx + header proxy |
| `deploy/nginx/cloudflare-realip.conf` | Chỉ khi bật Cloudflare proxy (đám mây cam): lấy đúng IP khách |
| `deploy/systemd/davidfood.service` | Dịch vụ systemd tự chạy gunicorn khi khởi động máy |
| `deploy/backup_mysql.sh` | Sao lưu MySQL + media hằng ngày, giữ 7 bản |

---

## 1. Chọn VPS

- Cấu hình **1 vCPU, 2 GB RAM, 20 GB SSD** là đủ cho đồ án (MySQL + Redis + 3 worker gunicorn). 1 GB RAM cũng chạy được nhưng nên tạo thêm swap.
- Hệ điều hành: **Ubuntu 24.04 LTS** (tài liệu viết cho bản này, có sẵn Python 3.12).
- Nhà cung cấp: bất kỳ dịch vụ VPS nào (các nhà cung cấp quốc tế phổ biến hoặc nhà cung cấp trong nước, chọn vị trí Singapore/Việt Nam cho tốc độ tốt ở Việt Nam). Chỉ cần có IPv4 công khai và quyền root/SSH.
- Sau khi tạo VPS bạn có: **địa chỉ IP** (ví dụ `203.0.113.10`) và mật khẩu root hoặc SSH key.

## 2. Trỏ tên miền về VPS

Vào trang quản lý DNS của nhà cung cấp tên miền, tạo:

| Loại | Tên (Host) | Giá trị | TTL |
|---|---|---|---|
| A | `@` | IP của VPS | 300 |
| A | `www` | IP của VPS | 300 |

Kiểm tra từ Windows (đợi vài phút đến vài giờ): `Resolve-DnsName example.com` phải trả về đúng IP.

> Nếu dùng Cloudflare làm DNS: để **DNS only (đám mây xám)** cho tới khi xong bước certbot. Nếu sau đó bật proxy (đám mây cam): chọn SSL mode **Full (strict)**, **giữ `NUM_PROXIES=1`** và bật file `cloudflare-realip.conf` để nginx lấy IP khách từ header của Cloudflare (chỉ tin header này khi kết nối đến từ dải IP của Cloudflare):
>
> ```bash
> sudo cp /srv/davidfood/app/deploy/nginx/cloudflare-realip.conf /etc/nginx/snippets/
> sudo sed -i 's|# include /etc/nginx/snippets/cloudflare-realip.conf;|include /etc/nginx/snippets/cloudflare-realip.conf;|' /etc/nginx/sites-available/davidfood
> sudo nginx -t && sudo systemctl reload nginx
> ```
>
> **Không** đặt `NUM_PROXIES=2`: ai gọi thẳng vào IP của VPS sẽ giả được IP, né giới hạn chat và khóa đăng nhập. (Làm bước này sau mục 11.)

## 3. Đăng nhập SSH và tạo user quản trị

Từ PowerShell trên Windows (OpenSSH có sẵn trong Windows 10/11):

```powershell
ssh root@203.0.113.10
```

Trên VPS:

```bash
apt update && apt -y upgrade
timedatectl set-timezone Asia/Ho_Chi_Minh
# User quản trị có quyền sudo (đặt mật khẩu khi được hỏi)
adduser deploy
usermod -aG sudo deploy
# Cho phép xem log hệ thống (journalctl) không cần sudo
usermod -aG adm,systemd-journal deploy
# Cho phép đăng nhập bằng SSH key đã dùng cho root (nếu có)
rsync --archive --chown=deploy:deploy ~/.ssh /home/deploy
exit
```

Đăng nhập lại bằng user mới: `ssh deploy@203.0.113.10`. Từ đây dùng `sudo`.

## 4. Cài phần mềm và tường lửa

```bash
sudo apt install -y python3.12-venv python3-dev build-essential pkg-config default-libmysqlclient-dev \
    mysql-server redis-server nginx certbot python3-certbot-nginx git
# Tường lửa: chỉ mở SSH và web (80/443). Mở OpenSSH TRƯỚC khi bật để không tự khóa mình.
sudo ufw allow OpenSSH
sudo ufw allow 'Nginx Full'
sudo ufw enable
sudo ufw status
# Redis chỉ nghe localhost (mặc định trên Ubuntu); kiểm tra:
redis-cli ping            # PONG
```

## 5. MySQL: bảo mật và tạo database

```bash
sudo mysql_secure_installation      # trả lời Y cho các câu hỏi xóa user ẩn danh, tắt root từ xa, xóa test DB
sudo mysql
```

Trong màn hình `mysql>` (thay mật khẩu mạnh của bạn):

```sql
CREATE DATABASE foodiehome_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'foodiehome'@'localhost' IDENTIFIED BY 'Mat-khau-DB-that-manh-123';
GRANT ALL PRIVILEGES ON foodiehome_db.* TO 'foodiehome'@'localhost';
FLUSH PRIVILEGES;
EXIT;
```

## 6. Đưa mã nguồn lên VPS

Tạo user chạy website và thư mục:

```bash
sudo adduser --system --group --home /srv/davidfood davidfood
sudo usermod -aG www-data davidfood
sudo mkdir -p /srv/davidfood/app /srv/davidfood/backups
sudo chown -R davidfood:www-data /srv/davidfood
# 755: user deploy (và nginx) đi vào được thư mục; file bí mật .env vẫn khóa riêng bằng chmod 640 ở mục 8
sudo chmod 755 /srv/davidfood /srv/davidfood/app
# setgid: file/thư mục tạo sau này trong app/ thuộc nhóm www-data, nginx đọc được static/media
sudo chmod g+s /srv/davidfood/app
```

**Cách A – có Git (GitHub/GitLab, repo riêng tư):**

```bash
sudo -u davidfood git clone https://github.com/<tai-khoan>/<repo>.git /srv/davidfood/app
```

**Cách B – gửi trực tiếp từ Windows** (không có Git). Trong PowerShell, tại thư mục dự án:

```powershell
cd "C:\đồ án\deadlineCai\deadlineCai"
tar -czf $env:TEMP\davidfood.tgz --exclude=.venv --exclude=.runtime --exclude=.vscode --exclude=staticfiles --exclude=__pycache__ --exclude=.env --exclude=*.docx --exclude=*.pdf --exclude=test-results .
scp $env:TEMP\davidfood.tgz deploy@203.0.113.10:/tmp/
```

Trên VPS:

```bash
sudo -u davidfood tar -xzf /tmp/davidfood.tgz -C /srv/davidfood/app
rm /tmp/davidfood.tgz
```

> `.env` của máy Windows **không** được gửi lên (chứa mật khẩu máy bạn). `.venv` cũng không: môi trường Python được tạo lại trên Linux.

### Mang dữ liệu từ máy Windows lên (tùy chọn, khuyên dùng để giữ nguyên dữ liệu demo)

Trên Windows (MySQL riêng của dự án chạy ở cổng 3307; đổi cổng/user theo `.env` của bạn). Dùng `--result-file` thay cho dấu `>` vì PowerShell 5.1 ghi file bằng UTF-16 làm hỏng tiếng Việt:

```powershell
mysqldump -h 127.0.0.1 -P 3307 -u foodiehome -p --single-transaction --no-tablespaces --default-character-set=utf8mb4 --result-file=$env:TEMP\foodiehome.sql foodiehome_db
scp $env:TEMP\foodiehome.sql deploy@203.0.113.10:/tmp/
# Ảnh người dùng đã tải lên (nếu thư mục media tồn tại):
tar -czf $env:TEMP\media.tgz media
scp $env:TEMP\media.tgz deploy@203.0.113.10:/tmp/
```

Trên VPS (nhập **trước** bước migrate ở mục 9):

```bash
mysql -u foodiehome -p foodiehome_db < /tmp/foodiehome.sql
sudo -u davidfood tar -xzf /tmp/media.tgz -C /srv/davidfood/app
rm /tmp/foodiehome.sql /tmp/media.tgz
```

> **Bắt buộc:** dump này mang theo các tài khoản demo (kể cả **quản trị**) với mật khẩu công khai `Demo@123456` ghi trong README. Ở mục 9 có bước **đổi/khóa mật khẩu demo** — đừng bỏ qua trước khi mở website cho người khác.

## 7. Môi trường Python

```bash
cd /srv/davidfood/app
sudo -u davidfood python3.12 -m venv .venv
sudo -u davidfood .venv/bin/pip install --upgrade pip
sudo -u davidfood .venv/bin/pip install -r requirements.txt
```

`requirements.txt` đã gồm `gunicorn` (chỉ cài trên Linux), `whitenoise`, `redis`. Muốn đúng tuyệt đối phiên bản đã kiểm thử thì dùng `requirements.lock.txt` (có cả Playwright cho kiểm thử, không bắt buộc).

## 8. File `.env` cho máy chủ

```bash
cd /srv/davidfood/app
sudo -u davidfood cp deploy/.env.production.example .env
sudo chmod 640 .env
# Tạo SECRET_KEY ngẫu nhiên, dán vào dòng SECRET_KEY=
python3 -c "import secrets; print(secrets.token_urlsafe(50))"
sudo -u davidfood nano .env
```

Phải sửa: `SECRET_KEY`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `DB_PASSWORD`, email, `ANTHROPIC_API_KEY` (hoặc `CHAT_BACKEND=rules`). Lưu file trong nano: `Ctrl+O`, `Enter`, `Ctrl+X`.

Ghi nhớ:

- `DEBUG=False` thì website **từ chối khởi động** nếu `SECRET_KEY` trống, ngắn hơn 40 ký tự hoặc còn là giá trị mẫu (`replace-with…`, `django-insecure…`).
- Biến môi trường của hệ thống/systemd/script **được ưu tiên hơn** `.env` (settings dùng `load_dotenv(override=False)`).
- Không viết chú thích ở cuối dòng và không dùng dấu nháy trong `.env` (systemd cũng đọc file này).

## 9. Khởi tạo database, file tĩnh, tài khoản quản trị

```bash
cd /srv/davidfood/app
sudo -u davidfood .venv/bin/python manage.py check
sudo -u davidfood .venv/bin/python manage.py migrate
sudo -u davidfood .venv/bin/python manage.py collectstatic --noinput
sudo -u davidfood .venv/bin/python manage.py createsuperuser
sudo -u davidfood mkdir -p media
# nginx (nhóm www-data) đọc được file tĩnh và ảnh tải lên
sudo chgrp -R www-data staticfiles media && sudo chmod -R g+rX staticfiles media
```

Dữ liệu mẫu (chỉ khi **không** nhập dump từ Windows ở mục 6):

```bash
# seed_data chỉ chạy khi DEBUG=True và DEMO_MODE=True: bật tạm thời cho riêng lệnh này (biến môi trường thắng .env)
sudo -u davidfood env DEBUG=True DEMO_MODE=True .venv/bin/python manage.py seed_data
# Quán ăn thật quanh ĐH Greenwich Hà Nội từ OpenStreetMap (chỉ hiển thị, không nhận đơn);
# --relocate-demo chuyển dữ liệu mẫu từ TP.HCM ra khu vực Cầu Giấy
sudo -u davidfood .venv/bin/python manage.py import_real_restaurants --relocate-demo
# (tùy chọn) Lưu snapshot quán thật để bản đồ vẫn chạy khi máy chủ OSM lỗi
sudo -u davidfood .venv/bin/python manage.py snapshot_real_places --retry-minutes 30
```

### Đổi hoặc khóa mật khẩu demo (bắt buộc, cả khi nhập dump lẫn khi seed)

Tài khoản demo dùng chung mật khẩu công khai `Demo@123456`. Liệt kê các tài khoản còn dùng mật khẩu này:

```bash
cd /srv/davidfood/app
sudo -u davidfood .venv/bin/python manage.py shell -c "from django.contrib.auth import get_user_model; print([u.username for u in get_user_model().objects.all() if u.check_password('Demo@123456')])"
```

Đổi mật khẩu cho tài khoản bạn còn dùng (tên đăng nhập là email; lặp lại cho từng tài khoản):

```bash
sudo -u davidfood .venv/bin/python manage.py changepassword admin@davidfood.local
```

Khóa mật khẩu **tất cả** tài khoản còn lại vẫn dùng `Demo@123456` (họ không đăng nhập được nữa cho tới khi quản trị đặt mật khẩu mới hoặc họ dùng "Quên mật khẩu"):

```bash
sudo -u davidfood .venv/bin/python manage.py shell -c "from django.contrib.auth import get_user_model
for u in get_user_model().objects.all():
    if u.check_password('Demo@123456'):
        u.set_unusable_password(); u.save(update_fields=['password']); print('Da khoa', u.username)"
```

Chạy lại lệnh liệt kê: kết quả phải là `[]`.

## 10. Chạy website bằng systemd + gunicorn

```bash
sudo cp /srv/davidfood/app/deploy/systemd/davidfood.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now davidfood
sudo systemctl status davidfood          # active (running)
curl -I -H "Host: example.com" http://127.0.0.1:8001/      # HTTP/1.1 200 OK (hoặc 301/302)
```

Số worker mặc định = min(2 × CPU + 1, 4); đổi bằng `GUNICORN_WORKERS` trong `.env`. **Nhiều hơn 1 worker thì bắt buộc có `REDIS_URL`**, nếu không mỗi worker có bộ đếm giới hạn tốc độ và khóa chat riêng.

## 11. nginx

```bash
sudo cp /srv/davidfood/app/deploy/nginx/davidfood-proxy.conf /etc/nginx/snippets/
sudo cp /srv/davidfood/app/deploy/nginx/davidfood.conf /etc/nginx/sites-available/davidfood
sudo sed -i 's/example\.com/tenmiencuaban.vn/g' /etc/nginx/sites-available/davidfood   # thay tên miền
sudo ln -s /etc/nginx/sites-available/davidfood /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t                 # syntax is ok / test is successful
sudo systemctl reload nginx
```

Mở `http://tenmiencuaban.vn` để kiểm tra (chưa có https thì đăng nhập sẽ chưa được vì cookie bảo mật — bình thường, làm tiếp mục 12).

Điểm quan trọng trong file nginx: khối `default_server` đóng ngay mọi yêu cầu gọi bằng IP hoặc tên miền lạ (máy quét tự động không chạm tới Django), file tĩnh có tên chứa mã hash được lưu cache 1 năm còn ảnh tên cố định chỉ 1 giờ, `client_max_body_size 10m` (tải ảnh), header `X-Forwarded-Proto`/`X-Forwarded-For`, và riêng đường dẫn chat `/api/tro-ly/gui/` có `proxy_buffering off` + `proxy_read_timeout 330s` để câu trả lời AI chạy chữ ngay (SSE) và không bị cắt giữa chừng.

## 12. HTTPS với certbot

```bash
sudo certbot --nginx -d tenmiencuaban.vn -d www.tenmiencuaban.vn
# chọn chuyển hướng http -> https khi được hỏi (bản mới làm tự động)
sudo certbot renew --dry-run      # kiểm tra tự gia hạn
```

Sau khi `https://tenmiencuaban.vn` chạy ổn (đăng nhập, đặt món, chat được), **bật HSTS**: sửa `.env`

```text
SECURE_HSTS_SECONDS=31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS=True
```

(Để `SECURE_HSTS_INCLUDE_SUBDOMAINS=False` nếu có tên miền con nào chưa có https.)

rồi `sudo systemctl restart davidfood`. Chỉ bật khi https đã chạy chắc chắn: trình duyệt sẽ từ chối http trong 1 năm.

## 13. Kiểm tra bảo mật

```bash
cd /srv/davidfood/app
sudo -u davidfood .venv/bin/python manage.py check --deploy
```

Kết quả mong đợi (`security.W008` về SECURE_SSL_REDIRECT đã được tắt bằng `SILENCED_SYSTEM_CHECKS` vì nginx chuyển hướng https):

| Trạng thái | Cảnh báo còn lại (chấp nhận được) |
|---|---|
| Chưa bật HSTS (`SECURE_HSTS_SECONDS=0`) | chỉ `security.W004` |
| Đã bật HSTS, `SECURE_HSTS_INCLUDE_SUBDOMAINS=False` | `security.W005` (tên miền con) và `security.W021` (preload) |
| Đã bật HSTS, `SECURE_HSTS_INCLUDE_SUBDOMAINS=True` | chỉ `security.W021` |

Đặt `SECURE_HSTS_INCLUDE_SUBDOMAINS=True` chỉ khi mọi tên miền con (www, …) đều chạy https. `W021` (đăng ký preload) là tùy chọn, bỏ qua được.

Danh sách kiểm tra trước khi gửi link cho người khác:

- [ ] `DEBUG=False`, `SECRET_KEY` ngẫu nhiên, `.env` là `640` (`ls -l /srv/davidfood/app/.env`).
- [ ] Lệnh liệt kê tài khoản dùng `Demo@123456` ở mục 9 trả về `[]`.
- [ ] `https://` chạy, đăng nhập/đặt món/chat được; `CHAT_BACKEND` là `claude` (có key) hoặc `rules`, không bao giờ `local`.
- [ ] Mở `http://<IP-của-VPS>` thấy kết nối bị đóng ngay (khối `default_server` trong nginx), không ra website.

## 14. Xem log

```bash
sudo journalctl -u davidfood -f            # log Django + gunicorn (Ctrl+C để thoát)
sudo journalctl -u davidfood --since "1 hour ago"
sudo tail -f /var/log/nginx/davidfood.error.log
```

Mức log chỉnh bằng `LOG_LEVEL` trong `.env` (INFO, WARNING...). Lỗi 500 luôn được ghi kèm traceback.

## 15. Cập nhật phiên bản mới

```bash
cd /srv/davidfood/app
sudo -u davidfood git pull                  # hoặc giải nén bản tar mới như mục 6 (cách B)
sudo -u davidfood .venv/bin/pip install -r requirements.txt
sudo -u davidfood .venv/bin/python manage.py migrate
sudo -u davidfood .venv/bin/python manage.py collectstatic --noinput
sudo chgrp -R www-data staticfiles media && sudo chmod -R g+rX staticfiles media
sudo systemctl restart davidfood
```

## 16. Sao lưu

```bash
sudo cp /srv/davidfood/app/deploy/backup_mysql.sh /usr/local/bin/davidfood-backup
sudo chmod 750 /usr/local/bin/davidfood-backup
sudo /usr/local/bin/davidfood-backup        # chạy thử: Backup OK: /srv/davidfood/backups/...
echo "30 2 * * * root /usr/local/bin/davidfood-backup" | sudo tee /etc/cron.d/davidfood-backup
```

Mỗi ngày 2:30 sáng tạo `foodiehome_db_<ngày>.sql.gz` + `media_<ngày>.tar.gz`, giữ 7 bản mới nhất. Thư mục sao lưu chỉ root đọc được, nên muốn tải về máy thì chép ra trước.

Trên VPS:

```bash
sudo ls -1t /srv/davidfood/backups/             # xem tên file mới nhất
sudo cp /srv/davidfood/backups/foodiehome_db_<ngày>.sql.gz /tmp/backup.sql.gz
sudo chown deploy /tmp/backup.sql.gz
```

Trên Windows (PowerShell), rồi xóa bản tạm trên VPS:

```powershell
scp deploy@203.0.113.10:/tmp/backup.sql.gz .
ssh deploy@203.0.113.10 rm /tmp/backup.sql.gz
```

Khôi phục: `sudo gunzip -c /srv/davidfood/backups/<file>.sql.gz | mysql -u foodiehome -p foodiehome_db`.

## 17. Trợ lý AI: Anthropic API key và chi phí

- Website công khai dùng `CHAT_BACKEND=claude` + `ANTHROPIC_API_KEY` (tạo key tại https://platform.claude.com/, nạp credit và **đặt giới hạn chi tiêu hằng tháng** trong trang đó).
- `CHAT_MODEL=claude-sonnet-5-5`: rẻ hơn Opus, đủ tốt cho tư vấn món.
- `CHAT_DAILY_TOKEN_LIMIT`: tổng token mỗi ngày; vượt thì trợ lý báo "hết lượt hôm nay". Thêm giới hạn có sẵn: 15 tin/10 phút và 60 tin/ngày cho mỗi IP khách, 40 tin/10 phút cho người đăng nhập, 30 lượt mỗi cuộc trò chuyện.
- Không có key: đặt `CHAT_BACKEND=rules` (trả lời theo kịch bản, miễn phí).
- **Không bao giờ dùng `CHAT_BACKEND=local` (claude-server) trên máy chủ công khai**: nó dùng tài khoản Claude cá nhân. Khi `DEBUG=False`, chế độ `auto` không tự chọn `local`, và ép `local` sẽ ghi cảnh báo trong log.
- Giữ key bí mật: chỉ nằm trong `.env` trên VPS (`chmod 640`), không commit lên Git.

## 18. Email Gmail

1. Bật **xác minh 2 bước** cho tài khoản Gmail.
2. Tạo **App Password** tại https://myaccount.google.com/apppasswords (16 ký tự).
3. Điền `.env`: `EMAIL_HOST_USER=ban@gmail.com`, `EMAIL_HOST_PASSWORD=<app password, bỏ dấu cách>`, `DEFAULT_FROM_EMAIL=DavidFood <ban@gmail.com>`; `sudo systemctl restart davidfood`.
4. Thử: đăng ký tài khoản mới hoặc "Quên mật khẩu". Một số VPS chặn cổng 587 mặc định — nếu gửi lỗi timeout, hỏi nhà cung cấp mở cổng SMTP.

## 19. VietQR

Điền `PAYMENT_BANK_ID` (VCB, TCB, MB, ACB… hoặc BIN 6 số theo https://api.vietqr.io/v2/banks), `PAYMENT_ACCOUNT_NO`, `PAYMENT_ACCOUNT_NAME` (viết hoa không dấu) rồi khởi động lại. Thanh toán vẫn là mô phỏng: website không tự xác nhận tiền đã về.

## 20. GPS cần HTTPS

Trình duyệt chỉ cho website lấy vị trí (bản đồ "Quanh đây", gợi ý theo vị trí, trợ lý) khi trang chạy **https**. Vì vậy hãy làm xong mục 12 trước khi thử GPS trên điện thoại.

## 21. Xử lý sự cố

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| **502 Bad Gateway** | gunicorn không chạy hoặc lỗi khi khởi động | `sudo systemctl status davidfood`, `sudo journalctl -u davidfood -n 50`. Hay gặp: SECRET_KEY mẫu/ngắn, sai mật khẩu DB, thiếu thư viện (chạy lại pip install) |
| **400 Bad Request** | Tên miền chưa có trong `ALLOWED_HOSTS` | Thêm vào `.env`, restart |
| **Trang không có CSS/ảnh (static 404)** | Chưa `collectstatic` hoặc nginx không đọc được thư mục | Chạy `collectstatic`, `sudo chgrp -R www-data staticfiles && sudo chmod -R g+rX staticfiles`, kiểm tra đường dẫn `alias` trong nginx có dấu `/` cuối |
| **Ảnh tải lên không hiện** | nginx không đọc được `media/` | `sudo chgrp -R www-data /srv/davidfood/app/media && sudo chmod -R g+rX /srv/davidfood/app/media`; đúng `alias /srv/davidfood/app/media/;` |
| **CSRF verification failed** khi đăng nhập/gửi form | Thiếu `BEHIND_PROXY=True` hoặc `CSRF_TRUSTED_ORIGINS`, hoặc nginx không gửi `X-Forwarded-Proto` | Đặt `BEHIND_PROXY=True`, `CSRF_TRUSTED_ORIGINS=https://tenmiencuaban.vn`, kiểm tra `include .../davidfood-proxy.conf`, restart |
| Đăng nhập xong vẫn bị đẩy ra | Đang mở bằng `http://` mà `HTTPS=True` | Dùng `https://` (làm mục 12) |
| **Chat AI treo / chữ hiện một lần ở cuối** | nginx đệm phản hồi SSE | Khối `location /api/tro-ly/gui/` phải có `proxy_buffering off`; nếu dùng Cloudflare proxy, tắt "Rocket Loader"/nén cho đường dẫn này |
| Chat báo lỗi sau ~60 giây | Timeout proxy | `proxy_read_timeout 330s` cho `/api/tro-ly/gui/`, `timeout = 330` trong gunicorn |
| "Bạn nhắn hơi nhanh" với mọi khách | Tất cả khách cùng IP 127.0.0.1 | `NUM_PROXIES=1`; nếu qua Cloudflare proxy thì bật `cloudflare-realip.conf` (mục 2), vẫn để 1 |
| Bị khóa đăng nhập hàng loạt (axes) | Như trên | Như trên; mở khóa: `sudo -u davidfood .venv/bin/python manage.py axes_reset` |
| `ImproperlyConfigured: DEBUG=False cần SECRET_KEY…` | SECRET_KEY trống/ngắn/giá trị mẫu | Tạo key mới (mục 8) |
| Tải ảnh lỗi 413 | Ảnh quá 10 MB | Giảm dung lượng ảnh hoặc tăng `client_max_body_size` |
| `pip install mysqlclient` lỗi | Thiếu gói build | `sudo apt install python3-dev build-essential pkg-config default-libmysqlclient-dev` |

## 22. Không có VPS?

Có thể thử các nền tảng PaaS hỗ trợ Python/Django (dạng "deploy từ GitHub", thường kèm MySQL/Redis trả phí hoặc dùng dịch vụ database riêng). Khi đó dùng cùng các biến môi trường trong `deploy/.env.production.example` (`DEBUG=False`, `BEHIND_PROXY=True`, `NUM_PROXIES` theo hướng dẫn của nền tảng, `REDIS_URL`…), lệnh chạy `gunicorn -c deploy/gunicorn.conf.py config.wsgi`, WhiteNoise tự phục vụ file tĩnh sau `collectstatic`; ảnh tải lên cần ổ đĩa lưu lâu dài của nền tảng. Tài liệu này không hướng dẫn chi tiết từng nền tảng.

Để chỉ **trình diễn tạm thời** từ máy Windows (không cần VPS), có thể dùng Cloudflare Tunnel với `DEBUG=False`, `SERVE_MEDIA=True`, `BEHIND_PROXY=True`, `NUM_PROXIES=1`, `CHAT_BACKEND=claude` (có API key) hoặc `rules`. `SERVE_MEDIA=True` chỉ dành cho demo này, không dùng trên VPS.
