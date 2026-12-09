import json

from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout
from django.forms.models import model_to_dict
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.csrf import csrf_exempt, ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .forms import UserProfileUpdateForm
from .models import UserProfile

PROFILE_FIELDS = [
    'health_goal',
    'activity_level',
    'daily_calorie_target',
    'daily_water_intake_target',
    'dietary_restrictions',
    'location',
    'bio',
]


def _profile_payload(user):
    profile, _ = UserProfile.objects.get_or_create(user=user)
    data = {
        'status': True,
        'username': user.username,
        'first_name': user.first_name,
        'last_name': user.last_name,
        'email': user.email,
    }
    for field in PROFILE_FIELDS:
        data[field] = getattr(profile, field)
    return data


@csrf_exempt
@require_POST
def login_api(request):
    username = request.POST.get('username', '').strip()
    password = request.POST.get('password', '')
    user = authenticate(request, username=username, password=password)
    if user is None:
        return JsonResponse(
            {'status': False, 'message': 'Username atau password salah.'},
            status=401,
        )
    if not user.is_active:
        return JsonResponse(
            {'status': False, 'message': 'Akun ini tidak aktif.'},
            status=401,
        )
    auth_login(request, user)
    return JsonResponse({
        'status': True,
        'message': f'Selamat datang kembali, {user.username}!',
        'username': user.username,
    })


@csrf_exempt
@require_POST
def logout_api(request):
    username = request.user.username if request.user.is_authenticated else ''
    auth_logout(request)
    return JsonResponse({
        'status': True,
        'message': 'Kamu telah berhasil keluar.',
        'username': username,
    })


@csrf_exempt
@require_http_methods(['GET', 'POST'])
def profile_api(request):
    if not request.user.is_authenticated:
        return JsonResponse(
            {'status': False, 'message': 'Silakan masuk terlebih dahulu.'},
            status=401,
        )

    if request.method == 'GET':
        return JsonResponse(_profile_payload(request.user))

    if request.content_type != 'application/json':
        return JsonResponse(
            {'status': False, 'message': 'Data harus dikirim sebagai JSON.'},
            status=415,
        )
    try:
        payload = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse(
            {'status': False, 'message': 'Format JSON tidak valid.'},
            status=400,
        )
    if not isinstance(payload, dict):
        return JsonResponse(
            {'status': False, 'message': 'Format JSON tidak valid.'},
            status=400,
        )

    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    data = model_to_dict(profile, fields=PROFILE_FIELDS)
    data.update({key: payload[key] for key in PROFILE_FIELDS if key in payload})
    form = UserProfileUpdateForm(data, instance=profile)
    if not form.is_valid():
        return JsonResponse(
            {
                'status': False,
                'message': 'Data preferensi tidak valid.',
                'errors': form.errors,
            },
            status=400,
        )
    form.save()
    return JsonResponse({
        'status': True,
        'message': 'Preferensi berhasil disimpan.',
    })


@ensure_csrf_cookie
@require_GET
def csrf_api(request):
    return JsonResponse({'status': True, 'csrfToken': get_token(request)})
