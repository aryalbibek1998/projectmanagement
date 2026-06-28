import json
from functools import wraps

from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

from .jwt import authenticate_token


def json_body(request):
    if not request.body:
        return {}
    try:
        return json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError:
        return {}


def api_response(data=None, status=200, **extra):
    payload = {"ok": status < 400}
    if data is not None:
        payload["data"] = data
    payload.update(extra)
    return JsonResponse(payload, status=status)


def api_error(message, status=400):
    return api_response(status=status, error=message)


def jwt_required(view):
    @csrf_exempt
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return api_error("Missing bearer token.", status=401)
        user = authenticate_token(header.removeprefix("Bearer ").strip())
        if not user:
            return api_error("Invalid or expired token.", status=401)
        request.user = user
        try:
            return view(request, *args, **kwargs)
        except PermissionDenied as exc:
            return api_error(str(exc), status=403)
    return wrapper


def method_required(*methods):
    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if request.method not in methods:
                return api_error("Method not allowed.", status=405)
            return view(request, *args, **kwargs)
        return wrapper
    return decorator
