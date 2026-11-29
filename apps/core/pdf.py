"""PDF documents: order invoice, chef booking receipt and revenue report.

Built with ReportLab. The DejaVu Sans font shipped in static/fonts covers every Vietnamese
diacritic, so the files render the same on Windows and on a Linux VPS.
"""
from io import BytesIO
from django.conf import settings
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from xml.sax.saxutils import escape
from .money import group, vnd

FONT, FONT_BOLD = 'DavidFoodSans', 'DavidFoodSans-Bold'
BRAND = colors.HexColor('#e65322')
INK = colors.HexColor('#1f2933')
MUTED = colors.HexColor('#6b7280')
LINE = colors.HexColor('#e5e7eb')
SOFT = colors.HexColor('#fff9f2')


def _register_fonts():
    if FONT in pdfmetrics.getRegisteredFontNames():
        return
    folder = settings.BASE_DIR / 'static' / 'fonts'
    pdfmetrics.registerFont(TTFont(FONT, str(folder / 'DejaVuSans.ttf')))
    pdfmetrics.registerFont(TTFont(FONT_BOLD, str(folder / 'DejaVuSans-Bold.ttf')))
    pdfmetrics.registerFontFamily(FONT, normal=FONT, bold=FONT_BOLD, italic=FONT, boldItalic=FONT_BOLD)


def _styles():
    base = ParagraphStyle('base', fontName=FONT, fontSize=9.5, leading=13, textColor=INK)
    return {
        'base': base,
        'muted': ParagraphStyle('muted', parent=base, textColor=MUTED, fontSize=8.5, leading=11),
        'brand': ParagraphStyle('brand', parent=base, fontName=FONT_BOLD, fontSize=18, leading=22, textColor=BRAND),
        'title': ParagraphStyle('title', parent=base, fontName=FONT_BOLD, fontSize=14, leading=18),
        'h2': ParagraphStyle('h2', parent=base, fontName=FONT_BOLD, fontSize=11, leading=15, spaceBefore=8, spaceAfter=4),
        'right': ParagraphStyle('right', parent=base, alignment=TA_RIGHT),
        'muted_right': ParagraphStyle('muted_right', parent=base, textColor=MUTED, fontSize=8.5, leading=11, alignment=TA_RIGHT),
        'right_bold': ParagraphStyle('right_bold', parent=base, alignment=TA_RIGHT, fontName=FONT_BOLD),
    }


def _p(text, style):
    return Paragraph(escape(str(text or '')).replace('\n', '<br/>'), style)


def _header(st, title, subtitle):
    now = timezone.localtime().strftime('%d/%m/%Y %H:%M')
    head = Table([[_p('DavidFood', st['brand']), _p(f'Xuất lúc {now}', st['muted_right'])],
                  [_p(title, st['title']), _p(subtitle, st['right'])]], colWidths=[110 * mm, 70 * mm])
    head.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'BOTTOM'), ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
                              ('LINEBELOW', (0, -1), (-1, -1), 1.2, BRAND), ('BOTTOMPADDING', (0, -1), (-1, -1), 8)]))
    return [head, Spacer(1, 6 * mm)]


def _grid(rows, widths, header=True, align_right_from=None):
    table = Table(rows, colWidths=widths, repeatRows=1 if header else 0)
    style = [('FONTNAME', (0, 0), (-1, -1), FONT), ('FONTSIZE', (0, 0), (-1, -1), 9),
             ('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LINEBELOW', (0, 0), (-1, -1), 0.4, LINE),
             ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4)]
    if header:
        style += [('BACKGROUND', (0, 0), (-1, 0), SOFT), ('FONTNAME', (0, 0), (-1, 0), FONT_BOLD)]
    if align_right_from is not None:
        style.append(('ALIGN', (align_right_from, 0), (-1, -1), 'RIGHT'))
    table.setStyle(TableStyle(style))
    return table


def _summary(st, rows):
    """rows: [(label, amount_text, bold)]"""
    data = [[_p(label, st['right_bold'] if bold else st['right']), _p(value, st['right_bold'] if bold else st['right'])]
            for label, value, bold in rows]
    table = Table(data, colWidths=[140 * mm, 40 * mm])
    table.setStyle(TableStyle([('LINEABOVE', (0, -1), (-1, -1), 0.8, INK), ('TOPPADDING', (0, 0), (-1, -1), 2),
                               ('BOTTOMPADDING', (0, 0), (-1, -1), 2)]))
    return table


def _info(st, pairs):
    data = [[_p(label, st['muted']), _p(value, st['base'])] for label, value in pairs]
    table = Table(data, colWidths=[38 * mm, 142 * mm])
    table.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('TOPPADDING', (0, 0), (-1, -1), 1.5),
                               ('BOTTOMPADDING', (0, 0), (-1, -1), 1.5)]))
    return table


def _footer(canvas, doc):
    canvas.saveState()
    canvas.setFont(FONT, 7.5)
    canvas.setFillColor(MUTED)
    canvas.drawString(15 * mm, 10 * mm, 'DavidFood · Chứng từ điện tử phục vụ đồ án, không thay thế hóa đơn GTGT.')
    canvas.drawRightString(A4[0] - 15 * mm, 10 * mm, f'Trang {doc.page}')
    canvas.restoreState()


def _build(story, title):
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=14 * mm,
                            bottomMargin=18 * mm, title=title, author='DavidFood')
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buffer.getvalue()


def order_invoice(order):
    _register_fonts()
    st = _styles()
    story = _header(st, f'Hóa đơn đơn hàng {order.code}', order.get_status_display())
    payment = getattr(order, 'payment', None)
    story.append(_info(st, [
        ('Ngày đặt', timezone.localtime(order.created_at).strftime('%d/%m/%Y %H:%M')),
        ('Nhà hàng', f'{order.restaurant.name} · {order.restaurant.address}, {order.restaurant.district}'),
        ('Người nhận', f'{order.recipient} · {order.phone}'),
        ('Giao đến', f'{order.address}, {order.district}'),
        ('Thanh toán', f'{payment.get_method_display()} · {payment.get_status_display()}' if payment else 'Chưa có'),
    ] + ([('Ghi chú', order.note)] if order.note else [])))
    story.append(Spacer(1, 5 * mm))
    rows = [['Món ăn', 'SL', 'Đơn giá', 'Thành tiền']]
    for item in order.items.all():
        detail = item.name
        if item.person:
            detail = f'[{item.person}] {detail}'
        for option in item.options_snapshot or []:
            detail += f"\n+ {option.get('name', '')} ({vnd(option.get('price', 0))})"
        if item.note:
            detail += f'\nGhi chú: {item.note}'
        rows.append([_p(detail, st['base']), group(item.quantity), vnd(item.unit_price), vnd(item.total)])
    story.append(_grid(rows, [95 * mm, 15 * mm, 35 * mm, 35 * mm], align_right_from=1))
    story.append(Spacer(1, 3 * mm))
    codes = [u.voucher.code for u in order.voucher_usages.select_related('voucher')] or ([order.voucher.code] if order.voucher_id else [])
    voucher = f' ({", ".join(codes)})' if codes else ''
    story.append(_summary(st, [('Tạm tính', vnd(order.subtotal), False), ('Phí giao', vnd(order.delivery_fee), False),
                               (f'Giảm giá{voucher}', '−' + vnd(order.discount), False),
                               ('Tổng thanh toán', vnd(order.total), True)]))
    return _build(story, f'Hóa đơn {order.code}')


def booking_receipt(booking):
    _register_fonts()
    st = _styles()
    story = _header(st, f'Phiếu đặt đầu bếp {booking.code}', booking.get_status_display())
    start, end = timezone.localtime(booking.starts_at), timezone.localtime(booking.ends_at)
    story.append(_info(st, [
        ('Đầu bếp', booking.chef.name),
        ('Gói dịch vụ', booking.package_name),
        ('Thời gian', f"{start.strftime('%d/%m/%Y %H:%M')} – {end.strftime('%H:%M')}"),
        ('Số khách', booking.guests_label),
        ('Sự kiện', booking.event),
        ('Địa chỉ', f'{booking.address}, {booking.district} · {booking.phone}'),
        ('Nguyên liệu', 'Đầu bếp mua' if booking.ingredients_by_chef else 'Khách chuẩn bị'),
    ] + ([('Cần tránh', booking.avoid)] if booking.avoid else [])
      + ([('Yêu cầu', booking.requirements)] if booking.requirements else [])))
    quote = booking.current_quote
    story.append(Paragraph('Báo giá', st['h2']))
    if quote:
        rows = [['Khoản mục', 'Số tiền'], ['Tiền công', vnd(quote.labor)], ['Nguyên liệu', vnd(quote.ingredients)],
                ['Di chuyển', vnd(quote.travel)], ['Phụ thu', vnd(quote.surcharge)], ['Giảm giá', '−' + vnd(quote.discount)]]
        story.append(_grid(rows, [140 * mm, 40 * mm], align_right_from=1))
        story.append(Spacer(1, 3 * mm))
        story.append(_summary(st, [(f'Tổng báo giá (phiên bản {quote.version})', vnd(quote.total), True)]))
        if quote.note:
            story += [Paragraph('Thực đơn / ghi chú', st['h2']), _p(quote.note, st['base'])]
    else:
        story.append(_p(f'Chưa có báo giá. Ngân sách khách đề xuất: {vnd(booking.budget)}.', st['muted']))
    return _build(story, f'Phiếu {booking.code}')


def revenue_report(user, orders, bookings):
    """orders/bookings: completed records already limited to what `user` may see."""
    _register_fonts()
    st = _styles()
    role = {'admin': 'Toàn hệ thống', 'restaurant': 'Nhà hàng', 'chef': 'Đầu bếp', 'shipper': 'Người giao hàng'}.get(user.role, '')
    story = _header(st, 'Báo cáo doanh thu hoàn thành', f'{role} · {user.full_name or user.email}')
    orders, bookings = list(orders), list(bookings)
    food = sum(o.subtotal for o in orders)
    fees = sum(o.delivery_fee for o in orders)
    discount = sum(o.discount for o in orders)
    chef = sum(b.total for b in bookings)
    story.append(_summary(st, [(f'Đơn đặt món hoàn thành: {group(len(orders))}', vnd(food), False),
                               ('Phí giao hàng', vnd(fees), False), ('Giảm giá đã áp dụng', '−' + vnd(discount), False),
                               (f'Lịch đầu bếp hoàn thành: {group(len(bookings))}', vnd(chef), False),
                               ('Tổng giá trị', vnd(food + fees - discount + chef), True)]))
    if orders:
        story.append(Paragraph('Chi tiết đơn đặt món', st['h2']))
        rows = [['Mã đơn', 'Ngày', 'Nhà hàng', 'Tiền món', 'Phí giao', 'Giảm']]
        rows += [[o.code, timezone.localtime(o.created_at).strftime('%d/%m/%Y'), _p(o.restaurant.name, st['base']),
                  vnd(o.subtotal), vnd(o.delivery_fee), vnd(o.discount)] for o in orders]
        story.append(_grid(rows, [30 * mm, 22 * mm, 52 * mm, 28 * mm, 24 * mm, 24 * mm], align_right_from=3))
    if bookings:
        story.append(Paragraph('Chi tiết lịch đầu bếp', st['h2']))
        rows = [['Mã lịch', 'Ngày phục vụ', 'Đầu bếp', 'Gói', 'Tổng']]
        rows += [[b.code, timezone.localtime(b.starts_at).strftime('%d/%m/%Y'), _p(b.chef.name, st['base']),
                  _p(b.package_name, st['base']), vnd(b.total)] for b in bookings]
        story.append(_grid(rows, [30 * mm, 24 * mm, 45 * mm, 51 * mm, 30 * mm], align_right_from=4))
    if not orders and not bookings:
        story.append(_p('Chưa có giao dịch hoàn thành.', st['muted']))
    return _build(story, 'Báo cáo DavidFood')
