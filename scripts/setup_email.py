"""Turn on real e-mail (sign-up codes) by sending through a Gmail account with an App Password.

    .venv\\Scripts\\python.exe scripts\\setup_email.py

Gmail refuses mail sent straight from a home connection ("The IP you're using to send mail is not authorized"), so
the site must send through an authenticated account. This script asks for the Gmail address and its 16-character
App Password (typed hidden, never shown or logged), checks that Gmail accepts the login, writes them to .env and
sends a test message. Create the App Password at https://myaccount.google.com/apppasswords (2-Step Verification on).
"""
import getpass
import re
import smtplib
import ssl
import sys
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
ENV = Path(__file__).resolve().parent.parent / '.env'
HOST, PORT = 'smtp.gmail.com', 587


def ask():
    print('Bật gửi email thật cho DavidFood (qua Gmail + Mật khẩu ứng dụng)\n')
    address = input('Địa chỉ Gmail dùng để gửi (vd davidfood.noreply@gmail.com): ').strip()
    if not re.fullmatch(r'[^@\s]+@(gmail|googlemail)\.com', address, re.I):
        sys.exit('Cần một địa chỉ @gmail.com. (Email Google Workspace cũng dùng được: sửa EMAIL_HOST_USER trong .env bằng tay.)')
    password = getpass.getpass('Mật khẩu ứng dụng 16 ký tự (gõ sẽ không hiện, có dấu cách cũng được): ').replace(' ', '').strip()
    if not re.fullmatch(r'[a-zA-Z]{16}', password):
        sys.exit('Mật khẩu ứng dụng phải gồm đúng 16 chữ cái. Tạo tại https://myaccount.google.com/apppasswords '
                 '(không phải mật khẩu đăng nhập Gmail).')
    return address, password


def login(smtp, address, password):
    # AUTH PLAIN only: smtplib.login() would retry with AUTH LOGIN after a 535, Gmail then drops the connection and
    # the real "Username and Password not accepted" turns into a confusing "Connection unexpectedly closed".
    smtp.ehlo()
    smtp.user, smtp.password = address, password
    smtp.auth('PLAIN', smtp.auth_plain)


def check_login(address, password):
    try:
        with smtplib.SMTP(HOST, PORT, timeout=20) as smtp:
            smtp.starttls(context=ssl.create_default_context())
            login(smtp, address, password)
    except smtplib.SMTPAuthenticationError:
        sys.exit('Gmail từ chối đăng nhập. Kiểm tra: đã bật Xác minh 2 bước, dùng đúng Mật khẩu ứng dụng (16 chữ cái) của '
                 'chính tài khoản này, chưa thu hồi mật khẩu đó.')
    except OSError as error:
        sys.exit(f'Không kết nối được {HOST}:{PORT} ({error}). Mạng có thể đang chặn; thử mạng khác.')


def write_env(address, password):
    lines = ENV.read_text(encoding='utf-8').splitlines() if ENV.exists() else []
    values = {'EMAIL_HOST_USER': address, 'EMAIL_HOST_PASSWORD': password, 'DEFAULT_FROM_EMAIL': f'DavidFood <{address}>'}
    seen = set()
    for i, line in enumerate(lines):
        key = line.split('=', 1)[0].strip()
        if key in values:
            lines[i] = f'{key}={values[key]}'
            seen.add(key)
    lines += [f'{key}={value}' for key, value in values.items() if key not in seen]
    ENV.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def send_test(address, password, to):
    msg = EmailMessage()
    msg['From'], msg['To'], msg['Subject'] = f'DavidFood <{address}>', to, 'DavidFood đã gửi được email thật'
    msg['Date'], msg['Message-ID'] = formatdate(localtime=True), make_msgid()
    msg.set_content('Xin chào! Đây là thư thử của DavidFood. Từ giờ mã xác thực 6 số khi đăng ký sẽ được gửi về hộp thư.')
    with smtplib.SMTP(HOST, PORT, timeout=20) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        login(smtp, address, password)
        smtp.send_message(msg)


if __name__ == '__main__':
    address, password = ask()
    print('Đang thử đăng nhập Gmail…')
    check_login(address, password)
    write_env(address, password)
    print(f'Đã lưu vào {ENV} (EMAIL_HOST_USER, EMAIL_HOST_PASSWORD, DEFAULT_FROM_EMAIL).')
    to = input(f'Gửi thư thử tới địa chỉ nào? [Enter = {address}]: ').strip() or address
    send_test(address, password, to)
    print(f'Đã gửi thư thử tới {to}. Không thấy thì xem mục Spam / Quảng cáo.')
    print('\nKhởi động lại website (hoặc scripts\\demo_public.ps1) để trang đăng ký bắt đầu gửi mã qua email thật.')
