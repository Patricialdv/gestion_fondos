from django.conf import settings
from django.shortcuts import redirect
from django.urls import reverse


class RequireLoginMiddleware:
    """Require an authenticated account for the application and its data."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path_info
        public_paths = {
            reverse("login"),
            reverse("admin:login"),
        }
        if path.startswith(settings.STATIC_URL) or path.startswith("/media/"):
            return self.get_response(request)
        if path not in public_paths and not request.user.is_authenticated:
            return redirect(f"{reverse('login')}?next={request.get_full_path()}")
        return self.get_response(request)
