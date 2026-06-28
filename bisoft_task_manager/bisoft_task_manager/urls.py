from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path
from workspace.views import RememberMeLoginView, organization_register

urlpatterns = [
    path("admin/", admin.site.urls),
    path("login/", RememberMeLoginView.as_view(), name="login"),
    path("organizations/register/", organization_register, name="organization_register"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("api/", include("workspace.api.urls")),
    path("", include("workspace.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
