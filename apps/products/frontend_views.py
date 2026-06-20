"""
Frontend Views
==============
Powers all Django template pages.
"""
import json
from django.shortcuts import render, get_object_or_404
from django.core.paginator import Paginator
from django.db.models import F, ExpressionWrapper, FloatField, Q
from django.utils import timezone
from datetime import timedelta

from .models import Product, Category, Retailer
from .key_specs import get_key_specs


def _base_context():
    """Shared context injected into every page — footer retailers."""
    return {
        'footer_retailers': Retailer.objects.filter(is_active=True),
    }


def _effective_price(offer_price, regular_price):
    """
    Returns the price to use for display/sorting purposes.
    Null-safe: treats None as "no value" instead of crashing on comparison.
    Returns None if neither price is set.
    """
    if offer_price is not None and offer_price > 0:
        return offer_price
    if regular_price is not None and regular_price > 0:
        return regular_price
    return None


def home(request):
    base_qs = Product.objects.select_related('retailer', 'category').filter(is_available=True)

    top_deals = base_qs.filter(
        price_available=True, regular_price__gt=0, offer_price__gt=0,
    ).annotate(
        discount_val=ExpressionWrapper(
            (F('regular_price') - F('offer_price')) * 100.0 / F('regular_price'),
            output_field=FloatField()
        )
    ).filter(discount_val__gte=5).order_by('-discount_val')[:12]

    recent = base_qs.order_by('-last_scraped_at')[:12]

    budget = base_qs.filter(
        price_available=True, offer_price__lte=50000, offer_price__gt=0,
    ).annotate(
        discount_val=ExpressionWrapper(
            (F('regular_price') - F('offer_price')) * 100.0 / F('regular_price'),
            output_field=FloatField()
        )
    ).filter(discount_val__gte=3).order_by('-discount_val')[:12]

    categories = Category.objects.all()
    retailers = Retailer.objects.filter(is_active=True)
    product_count = Product.objects.filter(is_available=True).count()
    category_count = Category.objects.count()

    ctx = _base_context()
    ctx.update({
        'top_deals': top_deals,
        'recent': recent,
        'budget': budget,
        'categories': categories,
        'retailers': retailers,
        'product_count': product_count,
        'category_count': category_count,
    })
    return render(request, 'home.html', ctx)


def product_list(request):
    qs = Product.objects.select_related('retailer', 'category').filter(is_available=True)

    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(brand__icontains=q))

    category_slug = request.GET.get('category', '')
    retailer_slug = request.GET.get('retailer', '')
    brand = request.GET.get('brand', '')
    on_sale = request.GET.get('on_sale', '')

    try:
        min_price = int(request.GET.get('min_price', '')) if request.GET.get('min_price') else None
        max_price = int(request.GET.get('max_price', '')) if request.GET.get('max_price') else None
    except (ValueError, TypeError):
        min_price = max_price = None

    if category_slug:
        qs = qs.filter(category__slug=category_slug)
    if retailer_slug:
        qs = qs.filter(retailer__slug=retailer_slug)
    if brand:
        qs = qs.filter(brand__iexact=brand)
    if min_price:
        qs = qs.filter(price_available=True, offer_price__gte=min_price)
    if max_price:
        qs = qs.filter(price_available=True, offer_price__lte=max_price)
    if on_sale == '1':
        qs = qs.filter(price_available=True, offer_price__lt=F('regular_price'))

    sort = request.GET.get('sort', 'newest')
    if sort == 'price_asc':
        qs = qs.order_by(F('offer_price').asc(nulls_last=True))
    elif sort == 'price_desc':
        qs = qs.order_by(F('offer_price').desc(nulls_last=True))
    elif sort == 'discount':
        qs = qs.filter(price_available=True, regular_price__gt=0).annotate(
            discount_val=ExpressionWrapper(
                (F('regular_price') - F('offer_price')) * 100.0 / F('regular_price'),
                output_field=FloatField()
            )
        ).order_by('-discount_val')
    elif sort == 'name':
        qs = qs.order_by('title')
    else:
        qs = qs.order_by('-last_scraped_at')

    total_count = qs.count()
    paginator = Paginator(qs, 24)
    page_obj = paginator.get_page(request.GET.get('page', 1))

    categories = Category.objects.all()
    retailers = Retailer.objects.filter(is_active=True)
    brands = (
        Product.objects.filter(is_available=True)
        .values_list('brand', flat=True)
        .distinct().exclude(brand='').order_by('brand')
    )

    ctx = _base_context()
    ctx.update({
        'page_obj': page_obj,
        'categories': categories,
        'retailers': retailers,
        'brands': brands,
        'total_count': total_count,
        'current_filters': {
            'q': q,
            'category': category_slug,
            'retailer': retailer_slug,
            'brand': brand,
            'min_price': min_price or '',
            'max_price': max_price or '',
            'on_sale': on_sale,
            'sort': sort,
        },
    })
    return render(request, 'products/list.html', ctx)


def product_detail(request, slug):
    product = get_object_or_404(
        Product.objects.select_related('retailer', 'category'),
        slug=slug, is_available=True
    )

    key_specs = get_key_specs(product)

    # ── Price history — last 90 days only ──────────────────────────────
    cutoff = timezone.now() - timedelta(days=90)
    price_history_qs = (
        product.price_history
        .filter(scraped_at__gte=cutoff)
        .order_by('scraped_at')
        .values('offer_price', 'regular_price', 'scraped_at')
    )
    price_history_list = list(price_history_qs)

    # Null-safe: skip any history rows that somehow have no usable price
    price_history_json = json.dumps([
        {
            'price': _effective_price(entry['offer_price'], entry['regular_price']),
            'date': entry['scraped_at'].strftime('%b %d'),
        }
        for entry in price_history_list
        if _effective_price(entry['offer_price'], entry['regular_price']) is not None
    ])

    prices = [
        _effective_price(e['offer_price'], e['regular_price'])
        for e in price_history_list
    ]
    prices = [p for p in prices if p is not None]

    price_stats = None
    if prices:
        price_stats = {
            'current': prices[-1],
            'lowest': min(prices),
            'highest': max(prices),
            'average': round(sum(prices) / len(prices)),
            'has_data': len(prices) > 1,
        }

    # ── Similar products — null-safe price comparison ──────────────────
    similar = []
    if product.category:
        display_price = _effective_price(product.offer_price, product.regular_price)

        candidates = list(
            Product.objects.select_related('retailer')
            .filter(category=product.category, is_available=True)
            .exclude(id=product.id)[:20]
        )

        if display_price is not None:
            # Only compare against candidates that also have a real price.
            # Products with no price are pushed to the end rather than
            # crashing the sort.
            def sort_key(p):
                p_price = _effective_price(p.offer_price, p.regular_price)
                if p_price is None:
                    return float('inf')
                return abs(p_price - display_price)

            similar = sorted(candidates, key=sort_key)[:4]
        else:
            # Current product has no price either — just show recent items
            # from the same category, priced ones first.
            similar = sorted(
                candidates,
                key=lambda p: _effective_price(p.offer_price, p.regular_price) is None
            )[:4]

    has_multiple_images = False

    ctx = _base_context()
    ctx.update({
        'product': product,
        'key_specs': key_specs,
        'price_history_json': price_history_json,
        'price_stats': price_stats,
        'similar': similar,
        'has_multiple_images': has_multiple_images,
    })
    return render(request, 'products/detail.html', ctx)


def compare_view(request):
    ids = request.GET.getlist('ids')
    products = []
    all_spec_keys = []
    pricing_rows = []
    general_fields = [
        ('brand', 'Brand'),
        ('category', 'Category'),
        ('retailer', 'Retailer'),
    ]

    if ids:
        products = list(
            Product.objects.select_related('retailer', 'category')
            .filter(id__in=ids[:5], is_available=True)
        )

        pricing_rows = [
            ('Offer Price', [
                ('৳' + _fmt(p.offer_price)) if (p.price_available and p.has_offer) else '—'
                for p in products
            ]),
            ('Regular Price', [
                ('৳' + _fmt(p.regular_price)) if p.price_available else '—'
                for p in products
            ]),
            ('Discount', [
                f'-{p.discount_percent}% OFF' if (p.price_available and p.discount_percent > 0) else '—'
                for p in products
            ]),
        ]

        seen = set()
        for p in products:
            for key in p.specs.keys():
                if key not in seen:
                    all_spec_keys.append(key)
                    seen.add(key)

    ctx = _base_context()
    ctx.update({
        'products': products,
        'all_spec_keys': all_spec_keys,
        'pricing_rows': pricing_rows,
        'general_fields': general_fields,
    })
    return render(request, 'products/compare.html', ctx)


def _fmt(value):
    """Format price integer with commas. Null-safe."""
    if value is None:
        return '—'
    try:
        value = int(value)
        s = str(value)
        if len(s) <= 3:
            return s
        result = s[-3:]
        s = s[:-3]
        while s:
            result = s[-2:] + ',' + result
            s = s[:-2]
        return result.lstrip(',')
    except (ValueError, TypeError):
        return str(value)
