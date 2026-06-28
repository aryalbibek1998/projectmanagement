from django.contrib.auth import authenticate
from django.views.decorators.csrf import csrf_exempt

from .jwt import create_token
from .serializers import user_data
from .utils import api_error, api_response, json_body, method_required


@csrf_exempt
@method_required("POST")
def login(request):
    data = json_body(request)
    user = authenticate(request, username=data.get("username"), password=data.get("password"))
    if not user:
        return api_error("Invalid username or password.", status=401)
    token, expires_at = create_token(user)
    return api_response({
        "access": token,
        "token_type": "Bearer",
        "expires_at": expires_at,
        "user": user_data(user),
    })
