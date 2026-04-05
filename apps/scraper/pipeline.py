"""
Data Pipeline
=============
Handles cleaning, normalization, and database upsert of scraped product data.

Takes raw product dicts (as produced by the scrapers) and either:
- Creates a new Product row
- Updates an existing one (matched by retailer + source_url)
- Records a PriceHistory entry if price changed

Also handles:
- Price string cleaning: "৳1,200" → 1200
- Specs normalization: list of strings (Techland) → key/value dict
- Category mapping: raw scraper category → Category model instance
"""
import re
import logging
from datetime import datetime
from typing import Optional, Tuple
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.products.models import Product, Retailer, Category, PriceHistory, ScrapeLog

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Category mapping: maps each retailer's raw category string → canonical slug
# ---------------------------------------------------------------------------
CATEGORY_MAP = {
    # Laptops
    'laptop-notebook':      'laptops',
    'brand-laptops':        'laptops',

    # Desktops
    'desktops':             'desktops',
    'desktop-computer':     'desktops',

    # Components
    'component':            'components',
    'pc-components':        'components',

    # Monitors
    'monitor':              'monitors',
    'computer-monitor':     'monitors',

    # UPS / IPS
    'ups-ips':              'ups-ips',
    'ups':                  'ups-ips',

    # Tablets
    'tablet-pc':            'tablets',

    # Office
    'office-equipment':     'office',
    'office-solution':      'office',

    # Cameras
    'camera':               'cameras',
    'shop-cameras':         'cameras',

    # Security
    'Security-Camera':      'security',
    'security-surveillance':'security',

    # Networking
    'networking':           'networking',
    'server-networking':    'networking',

    # Accessories
    'accessories':          'accessories',

    # Software
    'software':             'software',
    'shop-software':        'software',

    # TV / Entertainment
    'television-shop':      'tv-entertainment',
    'tv-home-entertainment':'tv-entertainment',

    # Gadgets
    'gadget':               'gadgets',
    'smart-watch-gadget':   'gadgets',
    'shop-graphics-tablet': 'gadgets',

    # Gaming
    'gaming':               'gaming',
    'gaming-chair-table':   'gaming',
}


def clean_price(price_str: str) -> int:
    """
    Convert a Bengali/English price string to integer BDT.
    Examples:
        "৳1,200"   → 1200
        "1,200৳"   → 1200
        "40,500৳"  → 40500
        "৳ 1,320"  → 1320
        ""          → 0
    """
    if not price_str:
        return 0
    # Remove taka symbol (Bengali ৳ = U+09F3), commas, spaces
    cleaned = re.sub(r'[৳,\s]', '', str(price_str))
    try:
        return int(float(cleaned))
    except (ValueError, TypeError):
        logger.warning(f"Could not parse price: {price_str!r}")
        return 0


def normalize_specs(specs) -> dict:
    """
    Normalize specs to a consistent dict format.

    StarTech scraper returns a dict already:
        {"RAM": "8GB", "Storage": "512GB SSD"}

    Techland scraper returns a list of strings:
        ["Intel Core i3-1115G4 Processor", "8GB DDR4 RAM", "512GB SSD", ...]

    For lists, we convert to:
        {"spec_1": "Intel Core i3...", "spec_2": "8GB DDR4 RAM", ...}

    Or try to split on ":" if the string contains it:
        "Processor: Intel Core i3" → {"Processor": "Intel Core i3"}
    """
    if isinstance(specs, dict):
        # StarTech style — already good, just clean up whitespace in keys/values
        return {
            k.strip(): str(v).strip()
            for k, v in specs.items()
            if k and v
        }

    if isinstance(specs, list):
        result = {}
        for i, spec in enumerate(specs):
            spec = spec.strip()
            if not spec:
                continue
            # Try splitting on colon or unicode colon
            if ':' in spec or '\uff1a' in spec:
                parts = re.split(r'[:：]', spec, maxsplit=1)
                if len(parts) == 2:
                    key = parts[0].strip().rstrip('\xa0')
                    val = parts[1].strip().lstrip('\xa0')
                    if key and val:
                        result[key] = val
                        continue
            # No colon — just use indexed key
            result[f'spec_{i+1}'] = spec
        return result

    return {}


def parse_offer_deadline(deadline_str: str):
    """
    Parse StarTech's offer deadline strings.
    e.g. "March 7, 2022 23:59:00" → datetime object
    """
    if not deadline_str:
        return None
    try:
        # Try Django's parser first
        dt = parse_datetime(deadline_str)
        if dt:
            return dt
        # Try strptime with StarTech's format
        dt = datetime.strptime(deadline_str.strip(), "%B %d, %Y %H:%M:%S")
        return timezone.make_aware(dt)
    except (ValueError, TypeError):
        return None


def get_or_create_category(raw_category: str) -> Optional[Category]:
    """
    Map a raw scraper category string to a Category model instance.
    Creates the category if it doesn't exist yet.
    """
    canonical_slug = CATEGORY_MAP.get(raw_category)
    if not canonical_slug:
        logger.warning(f"Unknown category: {raw_category!r} — no mapping defined")
        return None

    # Human-readable name from slug
    name = canonical_slug.replace('-', ' ').title()

    category, created = Category.objects.get_or_create(
        slug=canonical_slug,
        defaults={'name': name}
    )
    if created:
        logger.info(f"Created new category: {name} ({canonical_slug})")
    return category


def upsert_product(retailer: Retailer, raw: dict) -> Tuple[Optional[Product], bool, bool]:
    """
    Insert or update a single product from a raw scraped dict.

    Returns (product, created, price_changed)

    raw dict shape (unified — both scrapers produce this after normalization):
    {
        "Title": str,
        "URL": str,
        "Image URL": str,
        "Regular Price": str,  # "৳1,200"
        "Offer Price": str,    # "৳1,000"
        "Brand": str,
        "Category": str,       # raw scraper category slug
        "Specs": dict or list,
        "Offer Deadline": str, # optional, StarTech only
        "Sub Category": str,   # optional, Techland only
    }
    """
    source_url = raw.get('URL', '').strip()
    if not source_url:
        logger.warning("Skipping product with no URL")
        return None, False, False

    regular_price = clean_price(raw.get('Regular Price', ''))
    offer_price = clean_price(raw.get('Offer Price', ''))

    # If offer_price is 0 or missing, fall back to regular price
    if offer_price == 0:
        offer_price = regular_price

    specs = normalize_specs(raw.get('Specs', {}))
    category = get_or_create_category(raw.get('Category', ''))
    offer_deadline = parse_offer_deadline(raw.get('Offer Deadline', ''))

    # Try to find existing product by retailer + URL (unique combo)
    try:
        product = Product.objects.get(retailer=retailer, source_url=source_url)
        created = False
    except Product.DoesNotExist:
        product = Product(retailer=retailer, source_url=source_url)
        created = True

    # Check if price changed before updating
    price_changed = (
        not created and
        (product.regular_price != regular_price or product.offer_price != offer_price)
    )

    # Update all fields
    product.title = raw.get('Title', '').strip()
    product.brand = raw.get('Brand', '').strip()
    product.image_url = raw.get('Image URL', '').strip()
    product.regular_price = regular_price
    product.offer_price = offer_price
    product.specs = specs
    product.category = category
    product.raw_category = raw.get('Category', '')
    product.offer_deadline = offer_deadline
    product.is_available = True
    product.last_scraped_at = timezone.now()

    product.save()

    # Record price history if price changed (or on first creation)
    if created or price_changed:
        PriceHistory.objects.create(
            product=product,
            regular_price=regular_price,
            offer_price=offer_price,
        )

    return product, created, price_changed


def run_pipeline(retailer: Retailer, raw_products: list[dict], scrape_log: ScrapeLog) -> dict:
    """
    Run the full pipeline for a list of scraped products.
    Updates the ScrapeLog with results.

    Returns summary dict.
    """
    created_count = 0
    updated_count = 0
    error_count = 0

    for raw in raw_products:
        try:
            product, created, price_changed = upsert_product(retailer, raw)
            if product is None:
                error_count += 1
                continue
            if created:
                created_count += 1
            else:
                updated_count += 1
        except Exception as e:
            error_count += 1
            logger.error(f"Pipeline error for product {raw.get('Title', '?')!r}: {e}", exc_info=True)

    # Mark products not seen in this scrape as unavailable
    # (products no longer on site)
    scraped_urls = {r.get('URL', '').strip() for r in raw_products if r.get('URL')}
    if scraped_urls:
        gone = Product.objects.filter(
            retailer=retailer,
            is_available=True
        ).exclude(source_url__in=scraped_urls)
        gone_count = gone.update(is_available=False)
        if gone_count:
            logger.info(f"{retailer.name}: marked {gone_count} products unavailable")

    # Update the scrape log
    scrape_log.products_scraped = len(raw_products)
    scrape_log.products_created = created_count
    scrape_log.products_updated = updated_count
    scrape_log.finished_at = timezone.now()
    scrape_log.status = 'failed' if error_count == len(raw_products) else (
        'partial' if error_count > 0 else 'success'
    )
    if error_count:
        scrape_log.error_message = f'{error_count} products failed to process'
    scrape_log.save()

    summary = {
        'retailer': retailer.name,
        'scraped': len(raw_products),
        'created': created_count,
        'updated': updated_count,
        'errors': error_count,
        'status': scrape_log.status,
    }
    logger.info(f"Pipeline complete: {summary}")
    return summary
