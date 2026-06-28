from django.shortcuts import redirect

from .models import UserProfile


class ForcePasswordChangeMiddleware:
    allowed_url_names = {"force_password_change", "logout", "login", "organization_register"}

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        user = getattr(request, "user", None)
        if not user or not user.is_authenticated:
            return None
        match = getattr(request, "resolver_match", None)
        if match and match.url_name in self.allowed_url_names:
            return None
        if request.path.startswith("/static/") or request.path.startswith("/media/"):
            return None
        profile, _ = UserProfile.objects.get_or_create(user=user)
        if profile.must_change_password:
            return redirect("force_password_change")
        return None
