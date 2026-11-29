"""A shipper may hold at most `shipper_max_active` unfinished deliveries. The old demo seed gave every order still
on the road (FHDEMO…, 'delivering') to shipper@foodiehome.local, which would leave the demo shipper unable to claim
anything; those orders are spread over the other demo shippers of the same district."""
from django.db import migrations

ACTIVE = ('ready_for_pickup', 'picked_up', 'delivering')
LIMIT = 5


def forwards(apps, schema_editor):
    SystemSetting = apps.get_model('core', 'SystemSetting')
    Order = apps.get_model('commerce', 'Order')
    DeliveryAssignment = apps.get_model('commerce', 'DeliveryAssignment')
    OrderHistory = apps.get_model('commerce', 'OrderHistory')
    User = apps.get_model('accounts', 'User')
    SystemSetting.objects.get_or_create(key='shipper_max_active', defaults={'value': str(LIMIT), 'description': 'Số đơn một người giao hàng giữ cùng lúc'})
    demo = User.objects.filter(email='shipper@foodiehome.local').first()
    if not demo:
        return
    others = list(User.objects.filter(role='shipper', email__startswith='shipper', email__endswith='@foodiehome.local', is_active=True)
                  .exclude(pk=demo.pk).order_by('email'))
    if not others:
        return
    for i, order in enumerate(Order.objects.filter(shipper=demo, status__in=ACTIVE, code__startswith='FHDEMO').order_by('pk')):
        courier = others[i % len(others)]
        Order.objects.filter(pk=order.pk).update(shipper=courier)
        DeliveryAssignment.objects.filter(order=order, shipper=demo).update(shipper=courier)
        OrderHistory.objects.filter(order=order, actor=demo, status__in=('picked_up', 'delivering', 'delivered')).update(actor=courier)


class Migration(migrations.Migration):
    dependencies = [('core', '0002_fix_demo_branding_and_vouchers'), ('commerce', '0003_alter_deliveryprofile_district')]

    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
