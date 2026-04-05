from rest_framework import serializers
from .models import Product, Category, Retailer, PriceHistory


class RetailerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Retailer
        fields = ['id', 'name', 'slug', 'base_url', 'logo_url']


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ['id', 'name', 'slug', 'parent']


class PriceHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = PriceHistory
        fields = ['regular_price', 'offer_price', 'scraped_at']


class ProductListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for list views — no price history."""
    retailer = RetailerSerializer(read_only=True)
    category = CategorySerializer(read_only=True)
    discount_percent = serializers.IntegerField(read_only=True)
    has_offer = serializers.BooleanField(read_only=True)
    display_price = serializers.IntegerField(read_only=True)

    class Meta:
        model = Product
        fields = [
            'id', 'title', 'slug', 'brand',
            'retailer', 'category',
            'source_url', 'image_url',
            'regular_price', 'offer_price', 'display_price',
            'discount_percent', 'has_offer',
            'offer_deadline', 'is_available',
            'last_scraped_at',
        ]


class ProductDetailSerializer(serializers.ModelSerializer):
    """Full serializer for detail views — includes specs and price history."""
    retailer = RetailerSerializer(read_only=True)
    category = CategorySerializer(read_only=True)
    discount_percent = serializers.IntegerField(read_only=True)
    has_offer = serializers.BooleanField(read_only=True)
    display_price = serializers.IntegerField(read_only=True)
    savings = serializers.IntegerField(read_only=True)
    price_history = PriceHistorySerializer(many=True, read_only=True)

    class Meta:
        model = Product
        fields = [
            'id', 'title', 'slug', 'brand',
            'retailer', 'category',
            'source_url', 'image_url',
            'regular_price', 'offer_price', 'display_price',
            'discount_percent', 'has_offer', 'savings',
            'specs', 'offer_deadline',
            'is_available', 'created_at', 'updated_at', 'last_scraped_at',
            'price_history',
        ]
