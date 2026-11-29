import os
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django
django.setup()
from django.apps import apps

models = [m for m in apps.get_models() if m._meta.app_label in ['accounts', 'catalog', 'commerce', 'chefs', 'intelligence', 'core']]
lines = ['# Thiết kế cơ sở dữ liệu thực tế', '', f'{len(models)} model nghiệp vụ; các bảng M2M tự sinh bổ sung. Engine MySQL 8/InnoDB, utf8mb4.', '',
    'Các bảng user và giao dịch dùng khóa ngoại; dữ liệu quan trọng được bảo toàn bằng PROTECT. Tiền dùng Decimal(12,0) cho VND. Timestamps có timezone. Migrations nằm trong mỗi app và đã thực thi.', '',
    'Giỏ/topping và order snapshot được tách: đổi giá món không thay đổi đơn đã đặt. Booking lưu current_quote và toàn bộ các phiên bản Quote.', '',
    'Customer profile được gộp vào Custom User; thành phần và dị ứng là text khai báo trong Dish; topping là một danh sách DishOption. DeliveryAssignment + OrderHistory lưu người giao và tiến độ, không cần nhân đôi bảng delivery status.', '']
erd = ['# ERD sinh từ Django models', '', '```mermaid', 'erDiagram']
known = set(models)
for model in models:
    meta = model._meta
    lines += [f'## {meta.label} — `{meta.db_table}`', '', '| Cột | Kiểu | Null | Quan hệ / ràng buộc |', '|---|---|---|---|']
    erd.append(f'    {meta.app_label}_{meta.object_name} {{')
    for field in meta.fields:
        relation = f'→ {field.related_model._meta.label}' if field.is_relation else ''
        traits = ', '.join(filter(None, [relation, 'PK' if field.primary_key else '', 'UNIQUE' if field.unique else '', 'INDEX' if field.db_index else '']))
        lines.append(f'| {field.name} | {field.get_internal_type()} | {field.null} | {traits} |')
        erd.append(f'        {field.get_internal_type()} {field.name}')
    erd.append('    }')
    for field in meta.fields:
        if field.is_relation and field.related_model in known:
            parent_cardinality = '|o' if field.null else '||'
            child_cardinality = 'o|' if field.one_to_one else 'o{'
            erd.append(f'    {field.related_model._meta.app_label}_{field.related_model._meta.object_name} {parent_cardinality}--{child_cardinality} {meta.app_label}_{meta.object_name} : "{field.name}"')
    for field in meta.many_to_many:
        lines.append(f'| {field.name} | ManyToMany | — | → {field.related_model._meta.label}; bảng `{field.remote_field.through._meta.db_table}` |')
        if field.related_model in known:
            erd.append(f'    {meta.app_label}_{meta.object_name} }}o--o{{ {field.related_model._meta.app_label}_{field.related_model._meta.object_name} : "{field.name}"')
    if meta.constraints:
        lines += ['', 'Ràng buộc: ' + ', '.join(f'`{c.name}`' for c in meta.constraints) + '.']
    lines.append('')
erd += ['```', '', 'Quan hệ current_quote tạo vòng tham chiếu có chủ đích với Quote.booking. Quote cũ được PROTECT. M2M được biểu diễn trực tiếp; Django sinh bảng nối.']
(ROOT / 'docs/DATABASE_DESIGN.md').write_text('\n'.join(lines), encoding='utf-8')
(ROOT / 'docs/ERD.md').write_text('\n'.join(erd), encoding='utf-8')
from scripts.fetch_assets import PHOTOS
credits = ['# Nguồn ảnh và thư viện', '', 'Ảnh minh họa tải một lần từ Unsplash và lưu trong static/images. Bộ ảnh được dùng chung theo nhóm món và hồ sơ demo. Dùng ảnh riêng của đối tác khi triển khai thực tế.', '', '| Tệp | Nguồn |', '|---|---|']
for key, photo in PHOTOS.items():
    credits.append(f'| {key}.jpg | https://images.unsplash.com/{photo} |')
credits += ['', 'Bootstrap, Lucide, Chart.js và SweetAlert2 được lưu tại static/vendor; các file vendor giữ thông tin license gốc. Google Fonts Be Vietnam Pro tải theo CSS khi có internet; Arial hỗ trợ tiếng Việt là fallback offline.', '',
    'Django LTS và hỗ trợ Python: https://docs.djangoproject.com/en/5.2/releases/5.2/ .']
(ROOT / 'docs/ASSET_CREDITS.md').write_text('\n'.join(credits), encoding='utf-8')
print(f'Documented {len(models)} models')
