import json
from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse, HttpResponseForbidden
from django.contrib.auth.decorators import login_required, user_passes_test
from django.views.decorators.http import require_POST, require_GET
from django.views.decorators.csrf import csrf_exempt
from django.core.paginator import Paginator
from .models import Recipe, EducationArticle
from .forms import RecipeForm, EducationArticleForm
from .services import get_or_fetch_recipes
from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.response import Response
from .serializers import EducationArticleSerializer, RecipeDetailSerializer, RecipeSummarySerializer

def is_admin(user):
    return user.is_staff or user.is_superuser

def is_editor_or_superuser(user):
    """
    Memeriksa apakah pengguna sudah login dan merupakan admin
    atau tergabung dalam Group 'Editor'.
    """
    return user.is_authenticated and (
        is_admin(user) or user.groups.filter(name='Editor').exists()
    )


class ArticleEditorPermission(BasePermission):
    def has_permission(self, request, view):
        return is_editor_or_superuser(request.user)


class MobileSessionAuthentication(SessionAuthentication):
    def enforce_csrf(self, request):
        return


def recipe_catalog_view(request):
    recipes = get_or_fetch_recipes(number=24)
    
    editor_choice = recipes[0] if recipes else None
    display_recipes = recipes[1:7] if len(recipes) > 1 else recipes
    articles = EducationArticle.objects.all().order_by('-created_at')[:3]

    is_editor = is_editor_or_superuser(request.user)

    context = {
        'recipes': display_recipes,
        'editor_choice': editor_choice,
        'articles': articles,
        'total_recipes': len(recipes),
        'is_editor': is_editor,
    }
    return render(request, 'recipe_catalog.html', context)

@api_view(['GET'])
@permission_classes([AllowAny])
def recipe_filter_ajax(request):
    search_query = request.GET.get('q', '').strip()
    tag_filter = request.GET.get('tag', '').strip()
    max_cost = request.GET.get('max_cost', None)
    max_time = request.GET.get('max_time', None)
    page_number = request.GET.get('page', 1)

    # Ambil data resep (cukup untuk beberapa halaman)
    recipes = get_or_fetch_recipes(
        query=search_query,
        tag=tag_filter,
        max_ready_time=max_time,
        max_price=max_cost,
        number=24
    )
    
    # Bungkus dengan Paginator (6 resep per halaman)
    paginator = Paginator(recipes, 6)
    page_obj = paginator.get_page(page_number)

    recipes_data = RecipeSummarySerializer(page_obj, many=True).data

    return Response({
        'status': 'success',
        'recipes': recipes_data,
        'pagination': {
            'current_page': page_obj.number,
            'total_pages': paginator.num_pages,
            'has_next': page_obj.has_next(),
            'has_previous': page_obj.has_previous(),
            'total_count': paginator.count,
        }
    })

@login_required
@user_passes_test(is_admin)
def recipe_create_view(request):
    if request.method == 'POST':
        form = RecipeForm(request.POST)
        if form.is_valid():
            recipe = form.save(commit=False)
            recipe.created_by = request.user
            recipe.save()
            return JsonResponse({'status': 'success', 'message': 'Resep berhasil ditambahkan'})
        return JsonResponse({'status': 'error', 'errors': form.errors}, status=400)
    return HttpResponseForbidden()

@login_required
@user_passes_test(is_admin)
@require_POST
def recipe_delete_view(request, recipe_id):
    recipe = get_object_or_404(Recipe, pk=recipe_id)
    recipe.delete()
    return JsonResponse({'status': 'success', 'message': 'Resep berhasil dihapus'})

def recipe_detail_view(request, recipe_id):
    recipe = get_object_or_404(Recipe, pk=recipe_id)
    
    context = {
        'recipe': recipe,
        'ingredients': recipe.ingredients,
        'equipments': recipe.equipments,
        'instructions': recipe.instructions,
    }
    return render(request, 'recipe_detail.html', context)

@api_view(['GET'])
@permission_classes([AllowAny])
def recipe_detail_api(request, recipe_id):
    """
    Endpoint AJAX untuk mengembalikan data detail resep secara lengkap
    (termasuk ingredients, equipments, dan instructions) dalam format JSON.
    """
    recipe = get_object_or_404(Recipe, pk=recipe_id)
    
    return Response({
        'status': 'success',
        'recipe': RecipeDetailSerializer(recipe).data,
    })

@api_view(['GET'])
@permission_classes([AllowAny])
def article_list_api(request):
    articles = EducationArticle.objects.all().order_by('-created_at')
    articles_data = EducationArticleSerializer(articles, many=True).data
    for article in articles_data:
        article.pop('content')
    return Response({
        'status': 'success',
        'is_editor': is_editor_or_superuser(request.user),
        'articles': articles_data,
    })

@api_view(['GET'])
@permission_classes([AllowAny])
def article_detail_api(request, article_id):
    article = get_object_or_404(EducationArticle, pk=article_id)
    return Response({
        'status': 'success',
        'article': EducationArticleSerializer(article).data,
    })

@api_view(['POST'])
@authentication_classes([MobileSessionAuthentication])
@permission_classes([ArticleEditorPermission])
def article_create_api(request):
    serializer = EducationArticleSerializer(data=request.data)
    if serializer.is_valid():
        article = serializer.save()
        return Response({'status': 'success', 'message': 'Artikel berhasil dibuat', 'article_id': article.id})
    return Response({'status': 'error', 'errors': serializer.errors}, status=400)

@api_view(['POST'])
@authentication_classes([MobileSessionAuthentication])
@permission_classes([ArticleEditorPermission])
def article_update_api(request, article_id):
    article = get_object_or_404(EducationArticle, pk=article_id)
    serializer = EducationArticleSerializer(article, data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response({'status': 'success', 'message': 'Artikel berhasil diperbarui'})
    return Response({'status': 'error', 'errors': serializer.errors}, status=400)

@api_view(['POST'])
@authentication_classes([MobileSessionAuthentication])
@permission_classes([ArticleEditorPermission])
def article_delete_api(request, article_id):
    article = get_object_or_404(EducationArticle, pk=article_id)
    article.delete()
    return Response({'status': 'success', 'message': 'Artikel berhasil dihapus'})