"""Customer <-> restaurant / chef messaging, answered by an auto-reply assistant until a person takes over."""
from django.conf import settings
from django.db import models
from django.db.models import Q

MODES = [('auto', 'Trả lời tự động'), ('human', 'Người thật đang trả lời')]
KINDS = [('customer', 'Khách hàng'), ('partner', 'Đối tác'), ('bot', 'Trả lời tự động'), ('system', 'Hệ thống')]


class Thread(models.Model):
    """One conversation between a customer and one restaurant or one chef."""
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='message_threads')
    restaurant = models.ForeignKey('catalog.Restaurant', null=True, blank=True, on_delete=models.CASCADE, related_name='message_threads')
    chef = models.ForeignKey('chefs.Chef', null=True, blank=True, on_delete=models.CASCADE, related_name='message_threads')
    mode = models.CharField('Chế độ', max_length=10, choices=MODES, default='auto')
    needs_human = models.BooleanField('Khách cần người thật', default=False)   # asked for a person / complaint / bot unsure
    customer_read_at = models.DateTimeField(null=True, blank=True)
    partner_read_at = models.DateTimeField(null=True, blank=True)
    customer_notified_at = models.DateTimeField(null=True, blank=True)
    partner_notified_at = models.DateTimeField(null=True, blank=True)
    last_message_at = models.DateTimeField(auto_now_add=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Cuộc trò chuyện'
        verbose_name_plural = 'Cuộc trò chuyện'
        constraints = [
            models.CheckConstraint(condition=(Q(restaurant__isnull=False, chef__isnull=True) | Q(restaurant__isnull=True, chef__isnull=False)),
                                   name='thread_one_partner'),
            # plain (not conditional) unique keys: MySQL ignores conditions, and it treats NULLs as distinct anyway
            models.UniqueConstraint(fields=['customer', 'restaurant'], name='unique_customer_restaurant_thread'),
            models.UniqueConstraint(fields=['customer', 'chef'], name='unique_customer_chef_thread'),
        ]

    def __str__(self):
        return f'{self.customer} ↔ {self.partner_name}'

    @property
    def partner(self):
        return self.restaurant or self.chef

    @property
    def partner_user(self):
        return self.restaurant.owner if self.restaurant_id else self.chef.user

    @property
    def partner_name(self):
        return self.partner.name

    @property
    def partner_kind(self):
        return 'nhà hàng' if self.restaurant_id else 'đầu bếp'

    def side_of(self, user):
        """'customer', 'partner' or None for anyone else."""
        if user.pk == self.customer_id:
            return 'customer'
        if user.pk == self.partner_user.pk:
            return 'partner'
        return None


class Message(models.Model):
    thread = models.ForeignKey(Thread, on_delete=models.CASCADE, related_name='messages')
    kind = models.CharField(max_length=10, choices=KINDS)
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    body = models.TextField('Nội dung', max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['pk']
        verbose_name = 'Tin nhắn'
        verbose_name_plural = 'Tin nhắn'

    def __str__(self):
        return f'{self.get_kind_display()}: {self.body[:40]}'
