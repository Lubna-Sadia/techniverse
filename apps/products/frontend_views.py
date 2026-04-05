"""
Frontend views using Django Templates.
These power the HTML pages users see.
Data comes from the DB directly (not via the API) for speed.
"""
import json
from django.shortcuts import render, get_object_or_404
from django.core.paginator import Paginator
from django.db.models import F, ExpressionWrapper, FloatField, Q
from django.views.decorators.cache import cache_page

from .models import Product, Category, Retailer


def home(request):
    """Homepage: featured deals, recent products, categories."""
    # Top deals (biggest discounts)
    top_deals = Product.objects.select_related('retailer', 'category').filter(
        is_available=True,
        regular_price__gt=0,
        offer_price__gt=0,
    ).annotate(
        discount_val=ExpressionWrapper(
            (F('regular_price') - F('offer_price')) * 100.0 / F('regular_price'),
            output_field=FloatField()
        )
    ).filter(discount_val__gte=5).order_by('-discount_val')[:12]

    # Recently added
    recent = Product.objects.select_related('retailer', 'category').filter(
        is_available=True
    ).order_by('-last_scraped_at')[:12]

    categories = Category.objects.all()
    retailers = Retailer.objects.filter(is_active=True)

    return render(request, 'home.html', {
        'top_deals': top_deals,
        'recent': recent,
        'categories': categories,
        'retailers': retailers,
    })


def product_list(request):
    """Product listing page with search, filter, and sort."""
    qs = Product.objects.select_related('retailer', 'category').filter(is_available=True)

    # Search
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(
            Q(title__icontains=q) |
            Q(brand__icontains=q)
        )

    # Filters
    category_slug = request.GET.get('category', '')
    retailer_slug = request.GET.get('retailer', '')
    brand = request.GET.get('brand', '')
    min_price = request.GET.get('min_price', '')
    max_price = request.GET.get('max_price', '')
    on_sale = request.GET.get('on_sale', '')

    if category_slug:
        qs = qs.filter(category__slug=category_slug)
    if retailer_slug:
        qs = qs.filter(retailer__slug=retailer_slug)
    if brand:
        qs = qs.filter(brand__iexact=brand)
    if min_price:
        qs = qs.filter(offer_price__gte=int(min_price))
    if max_price:
        qs = qs.filter(offer_price__lte=int(max_price))
    if on_sale == '1':
        qs = qs.filter(offer_price__lt=F('regular_price'))

    # Sort
    sort = request.GET.get('sort', '-last_scraped_at')
    allowed_sorts = {
        'price_asc': 'offer_price',
        'price_desc': '-offer_price',
        'newest': '-last_scraped_at',
        'discount': '-discount_val',
        'name': 'title',
    }
    if sort == 'discount':
        qs = qs.annotate(
            discount_val=ExpressionWrapper(
                (F('regular_price') - F('offer_price')) * 100.0 / F('regular_price'),
                output_field=FloatField()
            )
        ).order_by('-discount_val')
    else:
        order_by = allowed_sorts.get(sort, '-last_scraped_at')
        qs = qs.order_by(order_by)

    # Pagination
    paginator = Paginator(qs, 24)
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)

    categories = Category.objects.all()
    retailers = Retailer.objects.filter(is_active=True)

    # Unique brands for filter dropdown
    brands = (
        Product.objects.filter(is_available=True)
        .values_list('brand', flat=True)
        .distinct()
        .exclude(brand='')
        .order_by('brand')
    )

    return render(request, 'products/list.html', {
        'page_obj': page_obj,
        'categories': categories,
        'retailers': retailers,
        'brands': brands,
        'current_filters': {
            'q': q,
            'category': category_slug,
            'retailer': retailer_slug,
            'brand': brand,
            'min_price': min_price,
            'max_price': max_price,
            'on_sale': on_sale,
            'sort': sort,
        },
        'total_count': qs.count(),
    })


def product_detail(request, slug):
    """Product detail page with specs and price history chart."""
    product = get_object_or_404(
        Product.objects.select_related('retailer', 'category').prefetch_related('price_history'),
        slug=slug,
        is_available=True
    )

    # Price history for chart (last 30 records)
    price_history = list(
        product.price_history.order_by('scraped_at')[:30].values(
            'offer_price', 'scraped_at'
        )
    )
    # Serialize dates for JS
    price_history_json = json.dumps([
        {
            'price': entry['offer_price'],
            'date': entry['scraped_at'].strftime('%Y-%m-%d'),
        }
        for entry in price_history
    ])

    # Similar products (same category, different products)
    similar = Product.objects.select_related('retailer').filter(
        category=product.category,
        is_available=True
    ).exclude(id=product.id)[:6]

    return render(request, 'products/detail.html', {
        'product': product,
        'price_history_json': price_history_json,
        'similar': similar,
    })


def compare_view(request):
    """Side-by-side product comparison page."""
    ids = request.GET.getlist('ids')
    products = []
    if ids:
        products = list(
            Product.objects.select_related('retailer', 'category').filter(
                id__in=ids[:5], is_available=True
            )
        )

    # Collect all spec keys across all products for the comparison table
    all_spec_keys = []
    for p in products:
        for key in p.specs.keys():
            if key not in all_spec_keys:
                all_spec_keys.append(key)

    return render(request, 'products/compare.html', {
        'products': products,
        'all_spec_keys': all_spec_keys,
    })
