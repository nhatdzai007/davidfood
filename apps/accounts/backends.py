from django.contrib.auth.backends import ModelBackend
from .models import User


class EmailBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        try:
            user = User.objects.get(email__iexact=username)
        except User.DoesNotExist:
            User().set_password(password)
            return None
        # A locked (inactive) account with the right password is returned so the login form can say
        # "Tài khoản đã bị khóa" instead of "wrong password"; LoginForm.confirm_login_allowed still refuses it,
        # and get_user() keeps rejecting inactive users for existing sessions.
        if user.check_password(password):
            return user
        return None
