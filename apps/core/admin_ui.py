"""Presentation metadata for the custom administration workspace."""

GROUPS = [
    ('Cộng đồng', 'users-round', [('user', 'users-round'), ('partnerapplication', 'badge-check')]),
    ('Nhà hàng & thực đơn', 'store', [('restaurant', 'store'), ('category', 'grid-2x2'), ('dish', 'utensils-crossed'), ('dishoption', 'list-plus'), ('openinghour', 'clock-3')]),
    ('Dịch vụ đầu bếp', 'chef-hat', [('chef', 'chef-hat'), ('servicepackage', 'cooking-pot'), ('availability', 'calendar-clock'), ('dayoff', 'calendar-minus'), ('booking', 'calendar-check-2'), ('quote', 'file-text')]),
    ('Đơn hàng & giao nhận', 'shopping-bag', [('order', 'shopping-bag'), ('payment', 'wallet'), ('paymentevent', 'history'), ('deliveryprofile', 'bike'), ('deliveryassignment', 'route')]),
    ('Nội dung & chăm sóc', 'heart-handshake', [('voucher', 'ticket-percent'), ('banner', 'panels-top-left'), ('review', 'star'), ('complaint', 'message-circle-warning'), ('notification', 'bell')]),
    ('Hệ thống', 'settings-2', [('auditlog', 'scroll-text'), ('systemsetting', 'settings-2')]),
]

DESCRIPTIONS = {
    'booking': 'Theo dõi lịch hẹn, báo giá và từng bữa ăn được chuẩn bị tại nhà.',
    'order': 'Nắm bắt từng đơn hàng, từ xác nhận đến giao thành công.',
    'user': 'Quản lý cộng đồng khách hàng và các đối tác DavidFood.',
    'partnerapplication': 'Kết nối với những đối tác mới, cùng mang bữa ngon đến mọi nhà.',
    'dish': 'Chăm chút thực đơn với những món ăn ngon và thông tin rõ ràng.',
    'restaurant': 'Quản lý nhà hàng, khu vực phục vụ và tình trạng nhận đơn.',
    'chef': 'Quản lý đội ngũ đầu bếp và thông tin dịch vụ tại nhà.',
    'payment': 'Theo dõi các giao dịch thanh toán mô phỏng trong hệ thống.',
    'complaint': 'Lắng nghe phản hồi và hỗ trợ khách hàng kịp thời.',
}


def metadata(kind):
    for group, _, entries in GROUPS:
        for key, icon in entries:
            if key == kind:
                return {'section_name': group, 'section_icon': icon,
                        'section_description': DESCRIPTIONS.get(kind, 'Quản lý dữ liệu và cập nhật thông tin của nền tảng DavidFood.')}
    return {}
