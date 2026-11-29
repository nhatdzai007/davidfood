"""Small security headers Django's SecurityMiddleware does not set."""
from django.conf import settings


class PermissionsPolicyMiddleware:
    # GPS is used by our own pages (map, nearby suggestions, chat); camera/microphone/payment never are.
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        policy = getattr(settings, 'PERMISSIONS_POLICY', '')
        if policy:
            response.headers.setdefault('Permissions-Policy', policy)
        return response
