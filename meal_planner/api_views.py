from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from .forms import MealForm
from .models import Meal


def serialize_meal(meal):
    return {
        'id': meal.id,
        'date': meal.date.isoformat(),
        'meal_type': meal.meal_type,
        'name': meal.name,
        'estimated_cost': meal.estimated_cost,
        'calories': meal.calories,
        'is_homemade': meal.is_homemade,
        'packaging_used': meal.packaging_used,
        'notes': meal.notes,
    }


@require_GET
def plan_list_api(request):
    if not request.user.is_authenticated:
        return JsonResponse({'status': False, 'message': 'Silakan login dulu.'}, status=401)
    meals = Meal.objects.filter(user=request.user)
    return JsonResponse({'status': True, 'plans': [serialize_meal(meal) for meal in meals]})


@csrf_exempt
@require_POST
def plan_create_api(request):
    if not request.user.is_authenticated:
        return JsonResponse({'status': False, 'message': 'Silakan login dulu.'}, status=401)
    form = MealForm(request.POST)
    if not form.is_valid():
        return JsonResponse({
            'status': False,
            'message': 'Data menu tidak valid.',
            'errors': form.errors,
        }, status=400)
    meal = form.save(commit=False)
    meal.user = request.user
    meal.save()
    return JsonResponse({
        'status': True,
        'message': 'Menu berhasil ditambahkan.',
        'plan': serialize_meal(meal),
    }, status=201)
