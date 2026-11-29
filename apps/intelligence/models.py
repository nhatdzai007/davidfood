import uuid
from django.conf import settings
from django.db import models


class ChatConversation(models.Model):
    """One conversation with the AI consultant.

    `messages` is the exact Claude Messages API history (content blocks included) and is only ever appended to:
    thinking blocks stay valid only while earlier turns are unchanged. `transcript` is the readable copy shown in the UI.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE, related_name='chat_conversations')
    session_key = models.CharField(max_length=40, db_index=True)
    messages = models.JSONField(default=list)
    transcript = models.JSONField(default=list)
    turns = models.PositiveIntegerField(default=0)
    prompt_hash = models.CharField(max_length=16, blank=True)   # system prompt + tools the stored history was built with
    input_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f'Hội thoại #{self.pk} · {self.user or "khách"}'


    class Meta:
        verbose_name = 'Hội thoại trợ lý'
        verbose_name_plural = 'Hội thoại trợ lý'


class ChatUsageDay(models.Model):
    """Token usage per day, to cap what the public chat can spend."""
    date = models.DateField(unique=True)
    requests = models.PositiveIntegerField(default=0)
    input_tokens = models.PositiveBigIntegerField(default=0)
    output_tokens = models.PositiveBigIntegerField(default=0)

    def __str__(self):
        return f'Lượt dùng trợ lý {self.date:%d/%m/%Y}'


class RecommendationQuery(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    criteria = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'Lượt gợi ý #{self.pk} · {self.user or "khách"}'


class RecommendationResult(models.Model):
    query = models.ForeignKey(RecommendationQuery, on_delete=models.CASCADE, related_name='results')
    dish = models.ForeignKey('catalog.Dish', on_delete=models.PROTECT)
    score = models.DecimalField(max_digits=6, decimal_places=3)
    components = models.JSONField(default=dict)
    reasons = models.JSONField(default=list)
    warning = models.CharField(max_length=250, blank=True)

    def __str__(self):
        return f'{self.dish} · {self.score}'


class RecommendationFeedback(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    result = models.ForeignKey(RecommendationResult, on_delete=models.CASCADE)
    liked = models.BooleanField('Phù hợp')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.result} · {"thích" if self.liked else "không thích"}'


    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'result'], name='unique_recommendation_feedback')]


class Interaction(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    dish = models.ForeignKey('catalog.Dish', on_delete=models.CASCADE)
    kind = models.CharField(max_length=20, choices=[('view', 'Xem'), ('cart', 'Thêm giỏ'), ('like', 'Yêu thích')])
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    def __str__(self):
        return f'{self.user} · {self.get_kind_display()} · {self.dish}'


class ApiChatHistory(models.Model):
    """Conversation history of the public /api/chat endpoint, kept across server restarts.

    `key` is a SHA-256 of "caller IP:session_id", so the raw IP address is never stored."""
    key = models.CharField(max_length=64, unique=True)
    messages = models.JSONField(default=list)
    updated_at = models.DateTimeField(auto_now=True, db_index=True)

    def __str__(self):
        return self.key
