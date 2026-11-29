from apps.accounts.models import User, PartnerApplication, AuditLog
from apps.catalog.models import Category, Restaurant, Dish, DishOption, OpeningHour
from apps.commerce.models import Order, Payment, PaymentEvent, Voucher, DeliveryProfile, DeliveryAssignment
from apps.chefs.models import Chef, ServicePackage, Booking, Quote, Availability, DayOff
from .models import Review, Complaint, Notification, Banner, SystemSetting

# Fields are explicit: financial snapshots and account privileges cannot be edited through a generic form.
REGISTRY = {
    'user': (User, 'Người dùng', ['full_name', 'email', 'phone', 'is_active'], ['full_name', 'email', 'role', 'approval', 'is_active']),
    'partnerapplication': (PartnerApplication, 'Phê duyệt đối tác', None, ['user', 'created_at', 'reviewed_at']),
    'restaurant': (Restaurant, 'Nhà hàng', ['owner', 'name', 'slug', 'description', 'address', 'district', 'phone', 'image', 'logo', 'banner', 'cuisine', 'latitude', 'longitude', 'accepting_orders', 'approved', 'service_radius'], ['name', 'owner', 'district', 'accepting_orders']),
    'category': (Category, 'Danh mục món', ['name', 'slug', 'description', 'image', 'emoji'], ['name', 'slug']),
    'dish': (Dish, 'Món ăn', [f.name for f in Dish._meta.fields if f.name not in ('id', 'created_at')], ['name', 'restaurant', 'price', 'stock', 'available']),
    'dishoption': (DishOption, 'Tùy chọn món', ['dish', 'name', 'price', 'available'], ['dish', 'name', 'price']),
    'openinghour': (OpeningHour, 'Giờ nhà hàng', ['restaurant', 'weekday', 'opens', 'closes'], ['restaurant', 'weekday', 'opens', 'closes']),
    'chef': (Chef, 'Đầu bếp', [f.name for f in Chef._meta.fields if f.name != 'id'], ['name', 'specialty', 'base_price', 'approved']),
    'servicepackage': (ServicePackage, 'Gói nấu ăn', [f.name for f in ServicePackage._meta.fields if f.name != 'id'], ['name', 'chef', 'price', 'active']),
    'availability': (Availability, 'Lịch làm việc đầu bếp', ['chef', 'weekday', 'starts', 'ends'], ['chef', 'weekday', 'starts', 'ends']),
    'dayoff': (DayOff, 'Ngày nghỉ đầu bếp', ['chef', 'date', 'note'], ['chef', 'date', 'note']),
    'booking': (Booking, 'Lịch thuê đầu bếp', None, ['code', 'chef', 'starts_at', 'status', 'total']),
    'quote': (Quote, 'Lịch sử báo giá', None, ['booking', 'version', 'total', 'created_at']),
    'order': (Order, 'Đơn hàng', None, ['code', 'restaurant', 'status', 'total', 'created_at']),
    'payment': (Payment, 'Giao dịch thanh toán', None, ['order', 'method', 'amount', 'status']),
    'paymentevent': (PaymentEvent, 'Lịch sử thanh toán', None, ['payment', 'status', 'created_at']),
    'deliveryprofile': (DeliveryProfile, 'Người giao hàng', ['user', 'available', 'district', 'vehicle'], ['user', 'district', 'available']),
    'deliveryassignment': (DeliveryAssignment, 'Phân công giao hàng', None, ['order', 'shipper', 'delivered_at', 'income']),
    'voucher': (Voucher, 'Mã giảm giá', [f.name for f in Voucher._meta.fields if f.name != 'id'], ['code', 'name', 'kind', 'value', 'active']),
    'banner': (Banner, 'Banner', [f.name for f in Banner._meta.fields if f.name != 'id'], ['title', 'position', 'active']),
    'review': (Review, 'Đánh giá', ['visible'], ['user', 'stars', 'content', 'visible']),
    'complaint': (Complaint, 'Khiếu nại', ['status', 'response'], ['user', 'kind', 'status', 'content']),
    'notification': (Notification, 'Thông báo', None, ['user', 'title', 'read', 'created_at']),
    'auditlog': (AuditLog, 'Nhật ký hoạt động', None, ['actor', 'action', 'object_type', 'created_at']),
    'systemsetting': (SystemSetting, 'Cấu hình nền tảng', ['key', 'value', 'description'], ['key', 'value', 'description']),
}
