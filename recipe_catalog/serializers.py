from rest_framework import serializers

from .models import EducationArticle, Recipe


class RecipeSummarySerializer(serializers.ModelSerializer):
    estimated_cost = serializers.SerializerMethodField()
    estimated_cost_formatted = serializers.SerializerMethodField()

    class Meta:
        model = Recipe
        fields = [
            'id',
            'external_api_id',
            'title',
            'description',
            'image_url',
            'prep_time_minutes',
            'estimated_cost',
            'estimated_cost_formatted',
            'protein_grams',
            'tag',
        ]

    def get_estimated_cost(self, recipe):
        return float(recipe.estimated_cost)

    def get_estimated_cost_formatted(self, recipe):
        return f"Rp{recipe.estimated_cost:,.0f}".replace(',', '.')


class RecipeDetailSerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()
    estimated_cost_formatted = serializers.ReadOnlyField()

    class Meta:
        model = Recipe
        fields = [
            'id',
            'title',
            'description',
            'image_url',
            'prep_time_minutes',
            'estimated_cost_formatted',
            'protein_grams',
            'tag',
            'ingredients',
            'equipments',
            'instructions',
        ]

    def get_image_url(self, recipe):
        return recipe.image_url or '/static/images/placeholder-recipe.jpg'


class EducationArticleSerializer(serializers.ModelSerializer):
    created_at = serializers.DateTimeField(format='%d %b %Y', read_only=True)

    class Meta:
        model = EducationArticle
        fields = [
            'id',
            'title',
            'snippet',
            'content',
            'read_time_minutes',
            'category',
            'created_at',
        ]
