import re
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth import views as auth
from django.urls import path, re_path
from django.views.static import serve
from apps.accounts import views as accounts
from apps.accounts.forms import LoginForm, ChangePasswordForm
from apps.catalog import views as catalog
from apps.commerce import views as commerce
from apps.chefs import views as chefs
from apps.messaging import views as messaging
from apps.intelligence import views as intelligence
from apps.intelligence import llm_views as llm_api
from apps.core import views as core
from apps.core import pwa
from apps.core import mobile

def media_urlpatterns():
    """Uploads: nginx serves /media/ in production; runserver in DEBUG; Django itself only with SERVE_MEDIA (demo)."""
    if settings.SERVE_MEDIA and not settings.DEBUG:
        prefix = re.escape(settings.MEDIA_URL.lstrip('/'))
        return [re_path(rf'^{prefix}(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT}, name='media')]
    return static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)  # empty list unless DEBUG


urlpatterns = [
    path('', catalog.home, name='home'),
    path('mon-an/', catalog.dishes, name='dishes'),
    path('mon-an/<slug:slug>/', catalog.dish_detail, name='dish_detail'),
    path('nha-hang/', catalog.restaurants, name='restaurants'),
    path('nha-hang/<slug:slug>/', catalog.restaurant_detail, name='restaurant_detail'),
    path('ban-do-quanh-day/', catalog.nearby_map, name='nearby_map'),
    path('api/quanh-day/', catalog.nearby_api, name='nearby_api'),
    path('api/dia-chi/tim/', core.geo_search, name='geo_search'),
    path('api/dia-chi/vi-tri/', core.geo_reverse, name='geo_reverse'),
    path('dau-bep/', chefs.chefs, name='chefs'),
    path('dau-bep/<slug:slug>/', chefs.chef_detail, name='chef_detail'),
    path('goi-y-mon-an/', intelligence.recommendations, name='recommendations'),
    path('goi-y-mon-an/phan-hoi/<int:pk>/', intelligence.feedback, name='recommendation_feedback'),
    path('api/tro-ly/lich-su/', intelligence.chat_history, name='chat_history'),
    path('api/tro-ly/gui/', intelligence.chat_send, name='chat_send'),
    path('api/tro-ly/moi/', intelligence.chat_reset, name='chat_reset'),
    path('api/chat', llm_api.api_chat, name='llm_chat'),
    path('api/health', llm_api.api_health, name='llm_health'),
    path('khuyen-mai/', core.promotions, name='promotions'),
    path('gioi-thieu/', core.about, name='about'),
    path('tai-khoan/', accounts.account, name='account'),
    path('tai-khoan/dang-nhap/', auth.LoginView.as_view(template_name='registration/login.html', authentication_form=LoginForm, redirect_authenticated_user=True), name='login'),
    path('tai-khoan/dang-ky/', accounts.register, name='register'),
    path('tai-khoan/dang-xuat/', auth.LogoutView.as_view(), name='logout'),
    path('tai-khoan/xac-thuc-email/', accounts.verify_pending, name='verify_pending'),
    path('tai-khoan/xac-thuc-email/gui-lai/', accounts.resend_verification, name='resend_verification'),
    path('tai-khoan/xac-thuc-email/trang-thai/', accounts.verify_status, name='verify_status'),
    path('tai-khoan/xac-thuc-email/<str:token>/', accounts.verify_email, name='verify_email'),
    path('tai-khoan/ho-so/', accounts.profile, name='profile'),
    path('tai-khoan/dia-chi/', accounts.addresses, name='addresses'),
    path('tai-khoan/dia-chi/<int:pk>/xoa/', accounts.delete_address, name='delete_address'),
    path('tai-khoan/so-thich/', accounts.preferences, name='preferences'),
    path('tai-khoan/doi-mat-khau/', auth.PasswordChangeView.as_view(template_name='registration/password_form.html', form_class=ChangePasswordForm, success_url='/tai-khoan/doi-mat-khau/thanh-cong/'), name='password_change'),
    path('tai-khoan/doi-mat-khau/thanh-cong/', auth.PasswordChangeDoneView.as_view(template_name='registration/password_done.html'), name='password_change_done'),
    path('tai-khoan/quen-mat-khau/', auth.PasswordResetView.as_view(template_name='registration/password_reset.html', email_template_name='registration/reset_email.txt', subject_template_name='registration/reset_subject.txt'), name='password_reset'),
    path('tai-khoan/quen-mat-khau/da-gui/', auth.PasswordResetDoneView.as_view(template_name='registration/reset_done.html'), name='password_reset_done'),
    path('tai-khoan/dat-lai/<uidb64>/<token>/', auth.PasswordResetConfirmView.as_view(template_name='registration/password_form.html'), name='password_reset_confirm'),
    path('tai-khoan/dat-lai/hoan-tat/', auth.PasswordResetCompleteView.as_view(template_name='registration/password_done.html'), name='password_reset_complete'),
    path('yeu-thich/', catalog.favorites, name='favorites'),
    path('yeu-thich/<int:pk>/', catalog.favorite_toggle, name='favorite_toggle'),
    path('gio-hang/', commerce.cart, name='cart'),
    path('gio-hang/them/<int:pk>/', commerce.add_cart, name='add_cart'),
    path('gio-hang/cap-nhat/<int:pk>/', commerce.update_cart, name='update_cart'),
    path('gio-hang/dat-giong/', commerce.copy_person, name='copy_person'),
    path('thanh-toan/', commerce.checkout, name='checkout'),
    path('thanh-toan/tinh-tien/', commerce.checkout_quote, name='checkout_quote'),
    path('don-hang-cua-toi/', commerce.orders, name='orders'),
    path('don-hang/<int:pk>/', commerce.order_detail, name='order_detail'),
    path('don-hang/<int:pk>/trang-thai/', commerce.order_status, name='order_status'),
    path('don-hang/<int:pk>/cap-nhat/', commerce.order_action, name='order_action'),
    path('don-hang/<int:pk>/thanh-toan/', commerce.payment, name='payment'),
    path('don-hang/<int:pk>/hoa-don.pdf', commerce.order_pdf, name='order_pdf'),
    path('don-hang/<int:pk>/dat-lai/', commerce.reorder, name='reorder'),
    path('don-hang/<int:pk>/danh-gia/', commerce.review_order, name='review_order'),
    path('don-hang/<int:pk>/khieu-nai/', commerce.complaint_order, name='complaint_order'),
    path('dat-dau-bep/<slug:slug>/', chefs.book, name='book_chef'),
    path('api/dau-bep/<slug:slug>/kiem-tra-lich/', chefs.check_slot, name='check_chef_slot'),
    path('lich-dat-dau-bep/', chefs.bookings, name='bookings'),
    path('lich-dat/<int:pk>/', chefs.booking_detail, name='booking_detail'),
    path('lich-dat/<int:pk>/phieu.pdf', chefs.booking_pdf, name='booking_pdf'),
    path('lich-dat/<int:pk>/bao-gia/', chefs.quote, name='quote'),
    path('lich-dat/<int:pk>/xac-nhan/', chefs.confirm, name='confirm_booking'),
    path('lich-dat/<int:pk>/cap-nhat/', chefs.action, name='booking_action'),
    path('lich-dat/<int:pk>/danh-gia/', chefs.review_booking, name='review_booking'),
    path('lich-dat/<int:pk>/khieu-nai/', chefs.complaint_booking, name='complaint_booking'),
    path('quan-ly-nha-hang/', core.restaurant_dashboard, name='restaurant_dashboard'),
    path('quan-ly-nha-hang/ho-so/', core.restaurant_profile, name='restaurant_profile'),
    path('quan-ly-nha-hang/thuc-don/', core.restaurant_menu, name='restaurant_menu'),
    path('quan-ly-nha-hang/mon-an/them/', core.edit_dish, name='create_dish'),
    path('quan-ly-nha-hang/mon-an/<int:pk>/', core.edit_dish, name='edit_dish'),
    path('quan-ly-dau-bep/', core.chef_dashboard, name='chef_dashboard'),
    path('quan-ly-dau-bep/ho-so/', core.chef_profile, name='chef_profile'),
    path('quan-ly-dau-bep/goi-dich-vu/', core.packages, name='packages'),
    path('quan-ly-dau-bep/goi-dich-vu/<int:pk>/', core.packages, name='edit_package'),
    path('quan-ly-dau-bep/lich/', core.chef_calendar, name='chef_calendar'),
    path('quan-ly-dau-bep/ngay-nghi/<int:pk>/xoa/', core.delete_dayoff, name='delete_dayoff'),
    path('quan-ly-dau-bep/ngay-nghi/<int:pk>/doi-ngay/', core.move_dayoff, name='move_dayoff'),
    path('quan-ly-doi-tac/<slug:kind>/', core.partner_settings, name='partner_settings'),
    path('giao-hang/', commerce.delivery_dashboard, name='delivery_dashboard'),
    path('giao-hang/san-sang/', commerce.delivery_toggle, name='delivery_toggle'),
    path('giao-hang/vi-tri/', commerce.delivery_location, name='delivery_location'),
    path('giao-hang/<int:pk>/nhan/', commerce.delivery_claim, name='delivery_claim'),
    path('giao-hang/<int:pk>/da-den/', commerce.delivery_arrive, name='delivery_arrive'),
    path('quan-tri/', core.admin_dashboard, name='admin_dashboard'),
    path('quan-tri/doi-tac/<int:pk>/', core.partner_approve, name='partner_approve'),
    path('quan-tri/quan-ly/<slug:kind>/', core.manage_list, name='manage_list'),
    path('quan-tri/quan-ly/<slug:kind>/them/', core.manage_edit, name='manage_create'),
    path('quan-tri/quan-ly/<slug:kind>/<int:pk>/', core.manage_edit, name='manage_edit'),
    path('bao-cao/xuat/', core.report_csv, name='report_csv'),
    path('bao-cao/xuat-pdf/', core.report_pdf, name='report_pdf'),
    path('tin-nhan/', messaging.inbox, name='messages'),
    path('tin-nhan/nha-hang/<slug:slug>/', messaging.start_restaurant, name='message_restaurant'),
    path('tin-nhan/dau-bep/<slug:slug>/', messaging.start_chef, name='message_chef'),
    path('tin-nhan/<int:pk>/', messaging.thread_view, name='message_thread'),
    path('tin-nhan/<int:pk>/gui/', messaging.send, name='message_send'),
    path('tin-nhan/<int:pk>/che-do/', messaging.change_mode, name='message_mode'),
    path('api/tin-nhan/<int:pk>/', messaging.poll, name='message_poll'),
    path('thong-bao/', core.notifications, name='notifications'),
    path('thong-bao/doc-tat-ca/', core.read_notification, name='read_notifications'),
    path('thong-bao/<int:pk>/doc/', core.read_notification, name='read_notification'),
    path('api/thong-bao/', core.notification_count, name='notification_count'),
    path('lich-su-thanh-toan/', core.payments, name='payments'),
    path('khieu-nai/', core.complaints, name='complaints'),
    path('django-admin/', admin.site.urls),
    path('manifest.webmanifest', pwa.manifest, name='manifest'),
    path('sw.js', pwa.service_worker, name='service_worker'),
    path('ngoai-tuyen/', pwa.offline, name='offline'),
    path('nguon-anh/', core.image_credits, name='image_credits'),
    path('ung-dung/', mobile.app_page, name='app_download'),
    path('ung-dung/davidfood.apk', mobile.app_apk, name='app_apk'),
] + media_urlpatterns()

handler403 = 'apps.core.views.error_403'
handler404 = 'apps.core.views.error_404'
handler500 = 'apps.core.views.error_500'
