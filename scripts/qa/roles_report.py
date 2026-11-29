"""Build the Word report of a roles_flow.py run:  python scripts/qa/roles_report.py web|mobile   (needs python-docx, Pillow)."""
import io
import json
import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image

MODE = sys.argv[1] if len(sys.argv) > 1 else 'web'
ROOT = Path(__file__).resolve().parent.parent.parent
SRC = ROOT / 'docs' / 'screenshots' / 'roles' / MODE
data = json.load(open(SRC / 'steps.json', encoding='utf-8'))
steps = data['steps']
WEB = MODE == 'web'
SCENARIOS = [('G1', '1. Khách vãng lai: các trang công khai',
              'Người chưa đăng nhập xem được món, nhà hàng, đầu bếp, gợi ý, bản đồ và khuyến mãi; các trang cần tài khoản thì bị chuyển sang đăng nhập.'),
             ('C1', '2. Đặt món: khách hàng → nhà hàng → shipper → khách hàng',
              'Một đơn tiền mặt đi trọn vòng đời. Mỗi vai trò dùng một phiên trình duyệt riêng, mở cùng lúc; sau mỗi thao tác của vai này, kịch bản kiểm tra vai kia có nhận được thông báo và thấy đúng trạng thái không.'),
             ('A1', '3. Quản trị viên: theo dõi và xử lý khiếu nại',
              'Quản trị thấy đơn và khiếu nại vừa phát sinh ở kịch bản 2, phản hồi khiếu nại, và khách đọc được phản hồi.'),
             ('C16', '4. Chuyển khoản VietQR: khách hàng → quản trị đối soát → nhà hàng',
              'Đơn chuyển khoản chỉ được nhà hàng chấp nhận sau khi quản trị xác nhận đã nhận tiền.'),
             ('C18', '5. Nhắn tin: trợ lý trả lời tự động và chuyển sang người thật',
              'Khách nhắn cho quán, trợ lý trả lời ngay; khách bấm "Gặp người thật", quán nhận thông báo, vào trả lời trực tiếp.'),
             ('B1', '6. Thuê đầu bếp: khách hàng ↔ đầu bếp',
              'Khách gửi yêu cầu qua 4 bước, đầu bếp báo giá, khách chấp nhận; đặt trùng giờ thì bị báo bận; hủy lịch thì đầu bếp được báo.'),
             ('R15', '7. Công cụ của đối tác và kiểm tra phân quyền',
              'Các trang quản lý của nhà hàng, đầu bếp, shipper sau khi có giao dịch; vai trò sai mở trang quản lý thì bị chặn.')]
ROLE_COLOR = {'Khách vãng lai': '6B7280', 'Khách hàng': 'E8590C', 'Nhà hàng': '2B8A3E', 'Shipper': '1971C2', 'Đầu bếp': '7048E8', 'Quản trị': 'C92A2A'}

doc = Document()
section = doc.sections[0]
section.page_width, section.page_height = Cm(21), Cm(29.7)
for side in ('left_margin', 'right_margin'):
    setattr(section, side, Cm(1.8))
section.top_margin = section.bottom_margin = Cm(1.8)
base = doc.styles['Normal']
base.font.name, base.font.size = 'Arial', Pt(10.5)
base.element.rPr.rFonts.set(qn('w:eastAsia'), 'Arial')
for name, size in (('Heading 1', 16), ('Heading 2', 13), ('Heading 3', 11)):
    st = doc.styles[name]
    st.font.name, st.font.size, st.font.bold, st.font.color.rgb = 'Arial', Pt(size), True, RGBColor(0x24, 0x31, 0x2C)
    st.element.rPr.rFonts.set(qn('w:eastAsia'), 'Arial')
    st.paragraph_format.space_before, st.paragraph_format.space_after, st.paragraph_format.keep_with_next = Pt(12), Pt(5), True


def shade(cell, color):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear'); shd.set(qn('w:color'), 'auto'); shd.set(qn('w:fill'), color)
    tcpr.append(shd)


def cell_text(cell, text, bold=False, color=None, size=None):
    cell.text = ''
    run = cell.paragraphs[0].add_run(text)
    run.bold = bold
    if color:
        run.font.color.rgb = RGBColor.from_string(color)
    if size:
        run.font.size = Pt(size)


def table(rows, widths, header=True):
    t = doc.add_table(rows=len(rows), cols=len(widths))
    t.style, t.alignment = 'Table Grid', WD_TABLE_ALIGNMENT.CENTER
    for i, row in enumerate(rows):
        for j, value in enumerate(row):
            cell = t.cell(i, j)
            cell.width = Cm(widths[j])
            cell_text(cell, str(value), bold=header and i == 0, size=9.5)
            if header and i == 0:
                shade(cell, 'FFF0E5')
    return t


def picture(container, name, width_cm, max_height_cm=None):
    im = Image.open(SRC / name).convert('RGB')
    limit = 1300 if WEB else 640
    if im.width > limit:
        im = im.resize((limit, int(im.height * limit / im.width)))
    if max_height_cm and im.height / im.width * width_cm > max_height_cm:
        width_cm = max_height_cm * im.width / im.height
    buf = io.BytesIO(); im.save(buf, 'JPEG', quality=80); buf.seek(0)
    container.add_run().add_picture(buf, width=Cm(width_cm))


# ---------------------------------------------------------------- cover + summary
title = doc.add_paragraph(); title.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = title.add_run('BÁO CÁO KIỂM THỬ CHỨC NĂNG THEO VAI TRÒ'); r.bold, r.font.size = True, Pt(18)
sub = doc.add_paragraph(); sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = sub.add_run('DavidFood · ' + ('Bản WEB (máy tính, 1366 × 820)' if WEB else 'Bản MOBILE (điện thoại, 390 × 844)')); r.bold, r.font.size = True, Pt(13)
r.font.color.rgb = RGBColor(0xE8, 0x59, 0x0C)
passed = sum(s['ok'] for s in steps)
cross = [s for s in steps if s['title'].startswith('ĐỐI CHIẾU')]
doc.add_paragraph(f'Thời điểm chạy: {data["when"]}. Kết quả: {passed}/{len(steps)} bước đạt, trong đó '
                  f'{sum(s["ok"] for s in cross)}/{len(cross)} bước đối chiếu chéo giữa các vai trò đạt.').alignment = WD_ALIGN_PARAGRAPH.CENTER

doc.add_heading('Tóm tắt', 1)
doc.add_paragraph('Báo cáo này ghi lại một lượt chạy thử toàn bộ chức năng chính của DavidFood qua 6 vai trò: khách vãng lai, khách hàng, '
                  'nhà hàng, shipper, đầu bếp và quản trị viên. Điểm chính của lượt chạy là đối chiếu chéo: thao tác của vai trò này '
                  'phải hiện đúng ở vai trò kia (khách đặt đơn thì nhà hàng nhận thông báo và thấy đơn; món sẵn sàng thì shipper nhận '
                  'thông báo; đầu bếp báo giá thì khách nhận thông báo…).')
doc.add_heading('Cách thực hiện', 2)
for line in [
        ('Công cụ: ', 'kịch bản tự động scripts/qa/roles_flow.py điều khiển trình duyệt Chromium (Playwright). Mỗi vai trò là một phiên trình duyệt riêng, tất cả mở cùng lúc như 6 người dùng thật.'),
        ('Màn hình: ', 'máy tính 1366 × 820.' if WEB else 'điện thoại 390 × 844, có cảm ứng (cùng giao diện mà app Android và bản "Thêm vào Màn hình chính" trên iPhone hiển thị).'),
        ('Dữ liệu: ', 'dữ liệu demo thật của hệ thống (15 nhà hàng, 135 món, 15 đầu bếp). Lượt chạy tạo 2 đơn hàng, 1 lịch đặt đầu bếp (đã hủy ở cuối), 1 khiếu nại và 2 cuộc trò chuyện.'),
        ('Tài khoản: ', f'khách {data["accounts"]["customer"]}; nhà hàng Hải Sản Biển Xanh ({data["accounts"]["restaurant"]}); shipper khu Yên Hòa ({data["accounts"]["shipper"]}); đầu bếp Trần Thảo Vy ({data["accounts"]["chef"]}); quản trị {data["accounts"]["admin"]}.'),
        ('Cách chấm: ', 'mỗi bước có một điều kiện kiểm tra tự động (chữ trên trang, trạng thái đơn, thông báo bật lên trong thời gian chờ). "Đạt" nghĩa là điều kiện đúng; ảnh chụp ngay tại thời điểm đó.')]:
    p = doc.add_paragraph(style='List Bullet'); p.add_run(line[0]).bold = True; p.add_run(line[1])

doc.add_heading('Kết quả theo vai trò', 2)
roles = list(ROLE_COLOR)
rows = [['Vai trò', 'Số bước', 'Đạt', 'Không đạt']]
for role in roles:
    mine = [s for s in steps if s['role'] == role]
    rows.append([role, len(mine), sum(s['ok'] for s in mine), sum(not s['ok'] for s in mine)])
rows.append(['Tổng', len(steps), passed, len(steps) - passed])
table(rows, [6, 3.5, 3.5, 3.5])

doc.add_heading('Bảng đối chiếu chéo giữa các vai trò', 2)
doc.add_paragraph('Đây là các bước chứng minh hệ thống kết nối đúng giữa các vai trò. Cột "Bước" trỏ tới mục chi tiết kèm ảnh ở phần sau.')
rows = [['Bước', 'Vai trò nhìn thấy', 'Nội dung đối chiếu', 'Kết quả']]
for s in cross:
    rows.append([f'#{s["n"]}', s['role'], s['title'].replace('ĐỐI CHIẾU: ', '').capitalize(), 'Đạt' if s['ok'] else 'KHÔNG ĐẠT'])
t = table(rows, [1.6, 3.2, 10.2, 2.4])
for i, s in enumerate(cross, 1):
    cell_text(t.cell(i, 3), 'Đạt' if s['ok'] else 'KHÔNG ĐẠT', bold=True, color='2B8A3E' if s['ok'] else 'C92A2A', size=9.5)

failed = [s for s in steps if not s['ok']]
doc.add_heading('Các bước không đạt', 2)
if failed:
    table([['Bước', 'Vai trò', 'Nội dung', 'Ghi chú']] + [[f'#{s["n"]}', s['role'], s['title'], s['note']] for s in failed], [1.6, 3, 6, 6.8])
else:
    doc.add_paragraph('Không có. Toàn bộ các bước đều đạt.')
doc.add_heading('Giới hạn của lượt chạy', 2)
for line in ['Chạy trên trình duyệt Chromium ' + ('ở khổ máy tính.' if WEB else 'giả lập khổ điện thoại, chưa phải iPhone hay máy Android thật.'),
             'Thanh toán chuyển khoản được đối soát bằng tay bởi quản trị (không có cổng thanh toán thật).',
             'Email xác thực khi đăng ký không nằm trong lượt chạy này (cần cấu hình tài khoản gửi thư).',
             'Đầu bếp chỉ bấm được "Bắt đầu phục vụ" trong vòng 1 giờ trước giờ hẹn, nên các bước phục vụ và hoàn tất lịch không chạy trong lượt này; chúng được kiểm tra bởi bộ test tự động.']:
    doc.add_paragraph(line, style='List Bullet')

# ---------------------------------------------------------------- details
starts = {sid: (title, intro) for sid, title, intro in SCENARIOS}
doc.add_page_break()
doc.add_heading('Chi tiết từng bước kèm ảnh màn hình', 1)
for s in steps:
    key = s['id'].split('_')[0]
    if key in starts:
        heading, intro = starts.pop(key)
        doc.add_heading(heading, 2)
        doc.add_paragraph(intro)
    h = doc.add_heading(level=3)
    run = h.add_run(f'#{s["n"]} · {s["role"]} · '); run.font.color.rgb = RGBColor.from_string(ROLE_COLOR.get(s['role'], '24312C'))
    h.add_run(s['title'])
    info = [('Mong đợi', s['expected']), ('Kết quả', 'Đạt' if s['ok'] else 'KHÔNG ĐẠT')]
    if s['note']:
        info.append(('Ghi nhận', s['note']))
    if s['url']:
        info.append(('Trang', s['url']))
    if WEB:
        t = doc.add_table(rows=len(info), cols=2); t.style = 'Table Grid'
        for i, (k, v) in enumerate(info):
            t.cell(i, 0).width, t.cell(i, 1).width = Cm(2.6), Cm(14.8)
            cell_text(t.cell(i, 0), k, bold=True, size=9.5); shade(t.cell(i, 0), 'F6F7F2')
            cell_text(t.cell(i, 1), v, bold=k == 'Kết quả', color=('2B8A3E' if s['ok'] else 'C92A2A') if k == 'Kết quả' else None, size=9.5)
        if s['shot']:
            p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(4)
            picture(p, s['shot'], 17.2, max_height_cm=20)
    else:   # phone screenshots are tall: text on the left, picture on the right
        t = doc.add_table(rows=1, cols=2); t.style = 'Table Grid'
        left, right = t.cell(0, 0), t.cell(0, 1)
        left.width, right.width = Cm(11.2), Cm(6.2)
        left.text = ''
        for i, (k, v) in enumerate(info):
            p = left.paragraphs[0] if i == 0 else left.add_paragraph()
            a = p.add_run(k + ': '); a.bold = True; a.font.size = Pt(9.5)
            b = p.add_run(v); b.font.size = Pt(9.5)
            if k == 'Kết quả':
                b.bold = True; b.font.color.rgb = RGBColor.from_string('2B8A3E' if s['ok'] else 'C92A2A')
        right.text = ''
        if s['shot']:
            right.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
            picture(right.paragraphs[0], s['shot'], 5.6, max_height_cm=11.4)
        tr_pr = t.rows[0]._tr.get_or_add_trPr()
        cant = OxmlElement('w:cantSplit'); tr_pr.append(cant)

out = ROOT / 'docs' / f'BAO_CAO_CHUC_NANG_{"WEB" if WEB else "MOBILE"}.docx'
doc.save(out)
print('saved', out, f'{out.stat().st_size / 1e6:.1f} MB')
