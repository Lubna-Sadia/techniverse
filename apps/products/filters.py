import django_filters
from .models import Product


class ProductFilter(django_filters.FilterSet):
    # Price range
    min_price = django_filters.NumberFilter(field_name='offer_price', lookup_expr='gte')
    max_price = django_filters.NumberFilter(field_name='offer_price', lookup_expr='lte')

    # Brand (case-insensitive)
    brand = django_filters.CharFilter(field_name='brand', lookup_expr='iexact')

    # Category by slug
    category = django_filters.CharFilter(field_name='category__slug', lookup_expr='exact')

    # Retailer by slug
    retailer = django_filters.CharFilter(field_name='retailer__slug', lookup_expr='exact')

    # Only show products with a discount
    on_sale = django_filters.BooleanFilter(method='filter_on_sale')

    # Only available products (default True)
    is_available = django_filters.BooleanFilter(field_name='is_available')

    def filter_on_sale(self, queryset, name, value):
        if value:
            from django.db.models import F
            return queryset.filter(offer_price__lt=F('regular_price'))
        return queryset

    class Meta:
        model = Product
        fields = ['brand', 'category', 'retailer', 'is_available']
