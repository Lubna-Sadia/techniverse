from django.utils.decorators import method_decorator
from django.views.decorators.cache import cache_page
from rest_framework import viewsets, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend

from .models import Product, Category, Retailer
from .serializers import (
    ProductListSerializer, ProductDetailSerializer,
    CategorySerializer, RetailerSerializer,
)
from .filters import ProductFilter

# Cache timeout: 10 minutes for list views
CACHE_TTL = 60 * 10


class ProductViewSet(viewsets.ReadOnlyModelViewSet):
    """
    API endpoint for products.

    List: GET /api/products/
      ?search=rtx          — full-text search on title/brand
      ?category=laptops    — filter by category slug
      ?retailer=startech   — filter by retailer slug
      ?brand=Asus          — filter by brand
      ?min_price=10000     — minimum offer price (BDT)
      ?max_price=80000     — maximum offer price (BDT)
      ?on_sale=true        — only products with a discount
      ?ordering=offer_price        — sort ascending by price
      ?ordering=-offer_price       — sort descending by price
      ?ordering=-discount_percent  — biggest discounts first
      ?ordering=-last_scraped_at   — most recently scraped first

    Detail: GET /api/products/{slug}/
    Compare: GET /api/products/compare/?ids=uuid1,uuid2,uuid3
    """
    queryset = Product.objects.select_related('retailer', 'category').filter(is_available=True)
    lookup_field = 'slug'
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = ProductFilter
    search_fields = ['title', 'brand']  # JSONField (specs) can't be searched as plain text
    ordering_fields = ['offer_price', 'regular_price', 'last_scraped_at', 'title', 'brand']
    ordering = ['-last_scraped_at']

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return ProductDetailSerializer
        return ProductListSerializer

    @method_decorator(cache_page(CACHE_TTL))
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @action(detail=False, methods=['get'])
    def compare(self, request):
        """
        Compare multiple products side by side.
        GET /api/products/compare/?ids=uuid1,uuid2,uuid3
        """
        ids_param = request.query_params.get('ids', '')
        ids = [i.strip() for i in ids_param.split(',') if i.strip()]

        if len(ids) < 2:
            return Response({'error': 'Provide at least 2 product IDs to compare.'}, status=400)
        if len(ids) > 5:
            return Response({'error': 'Maximum 5 products can be compared at once.'}, status=400)

        products = Product.objects.select_related('retailer', 'category').filter(id__in=ids)
        serializer = ProductDetailSerializer(products, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def deals(self, request):
        """
        GET /api/products/deals/ — top discounted products.
        Returns products with the highest discount percentage.
        """
        from django.db.models import F, ExpressionWrapper, FloatField
        qs = self.get_queryset().filter(
            regular_price__gt=0,
            offer_price__gt=0,
        ).annotate(
            discount_val=ExpressionWrapper(
                (F('regular_price') - F('offer_price')) * 100.0 / F('regular_price'),
                output_field=FloatField()
            )
        ).filter(discount_val__gte=5).order_by('-discount_val')[:50]

        serializer = ProductListSerializer(qs, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def recent(self, request):
        """GET /api/products/recent/ — most recently scraped products."""
        qs = self.get_queryset().order_by('-last_scraped_at')[:50]
        serializer = ProductListSerializer(qs, many=True)
        return Response(serializer.data)


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    lookup_field = 'slug'

    @method_decorator(cache_page(60 * 60))  # cache categories for 1 hour
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)


class RetailerViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Retailer.objects.filter(is_active=True)
    serializer_class = RetailerSerializer
    lookup_field = 'slug'

    @method_decorator(cache_page(60 * 60))
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)
