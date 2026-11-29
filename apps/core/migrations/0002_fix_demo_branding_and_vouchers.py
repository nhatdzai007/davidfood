"""Demo data fixes: the old FoodieHome name left in banners and the admin account, and seeded vouchers whose
discount did not match the number in their code (ANNGON10, TRUA15, FOODIE30… all gave 20%).
Only rows still holding the old seeded values are touched, so anything edited by an admin is left alone."""
from django.db import migrations


def voucher_name(code, kind, percent):
    if kind == 'shipping':
        return 'Miễn phí giao demo'
    if kind == 'fixed':
        return 'Gia đình sum vầy · giảm 50.000đ'
    if code == 'NEWUSER':
        return f'Chào bạn mới · giảm {percent}%'
    return f'Bữa ngon, giá xinh · giảm {percent}%'


SEEDED_NAMES = {'Bữa ngon, giá xinh', 'Miễn phí giao demo', 'Chào bạn mới', 'Gia đình sum vầy'}


def forwards(apps, schema_editor):
    Banner = apps.get_model('core', 'Banner')
    Voucher = apps.get_model('commerce', 'Voucher')
    User = apps.get_model('accounts', 'User')
    Banner.objects.filter(subtitle='Ăn ngon mỗi ngày cùng FoodieHome.').update(subtitle='Ăn ngon mỗi ngày cùng DavidFood.')
    User.objects.filter(role='admin', full_name='Quản trị FoodieHome').update(full_name='Quản trị DavidFood')
    for voucher in Voucher.objects.filter(name__in=SEEDED_NAMES):
        digits = ''.join(c for c in voucher.code if c.isdigit())
        if voucher.kind == 'percent' and digits and voucher.value == 20:
            voucher.value = int(digits)
        voucher.name = voucher_name(voucher.code, voucher.kind, int(voucher.value) if voucher.kind == 'percent' else 0)
        voucher.save(update_fields=['value', 'name'])


class Migration(migrations.Migration):
    dependencies = [
        ('core', '0001_initial'),
        ('commerce', '0003_alter_deliveryprofile_district'),
        ('accounts', '0005_user_email_code'),
    ]

    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
