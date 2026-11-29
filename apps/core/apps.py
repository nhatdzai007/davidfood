from django.apps import AppConfig


class CoreConfig(AppConfig):
    name = 'apps.core'

    def ready(self):
        # Django's Vietnamese catalogue renders "lớn hơn hoặc bằng với 0 ." (stray space before the period).
        from django.core import validators
        validators.MinValueValidator.message = 'Giá trị phải lớn hơn hoặc bằng %(limit_value)s.'
        validators.MaxValueValidator.message = 'Giá trị phải nhỏ hơn hoặc bằng %(limit_value)s.'
