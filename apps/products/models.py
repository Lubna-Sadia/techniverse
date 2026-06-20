from django.db import models
from django.utils.text import slugify
from django.utils import timezone
import uuid


class Retailer(models.Model):
    """
    A retailer/shop we scrape from.
    e.g. StarTech, Ryans, Techland
    """
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=100, unique=True)
    base_url = models.URLField()
    logo_url = models.URLField(blank=True, default='')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class Category(models.Model):
    """
    Product categories — matches the scraper category slugs.
    Supports parent/child (e.g. component > GPU).
    """
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=100, unique=True)
    parent = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='children'
    )

    # Maps scraper category strings to canonical categories
    # e.g. 'laptop-notebook' (StarTech) == 'brand-laptops' (Techland) == Category(slug='laptops')
    retailer_category_map = models.JSONField(
        default=dict,
        blank=True,
        help_text="Maps retailer slug -> their category string for this category. e.g. {'startech': 'laptop-notebook', 'techland': 'brand-laptops'}"
    )

    class Meta:
        verbose_name_plural = 'categories'
        ordering = ['name']

    def __str__(self):
        if self.parent:
            return f'{self.parent.name} > {self.name}'
        return self.name


class Product(models.Model):
    """
    A single product listing from a specific retailer.
    The same physical product (e.g. Dell XPS 13) from two different
    retailers will be TWO Product rows — comparison is done in the
    frontend by matching on title/brand/specs.
    """
    # Identity
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=500)
    slug = models.SlugField(max_length=550, unique=True)
    brand = models.CharField(max_length=100, blank=True, default='')

    # Source
    retailer = models.ForeignKey(Retailer, on_delete=models.CASCADE, related_name='products')
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, related_name='products')
    source_url = models.URLField(max_length=1000)           # link to actual retailer page
    image_url = models.URLField(max_length=1000, blank=True, default='')

    # Availability
    is_available = models.BooleanField(default=True)
    availability_note = models.CharField(
        max_length=200,
        blank=True,
        default='',
        help_text="e.g. 'Out of Stock', 'Call for Price' — shown instead of price"
    )

    # Pricing (stored in BDT paisa to avoid float issues — divide by 100 to display)
        # regular_price = models.PositiveIntegerField(default=0, help_text="Price in BDT (whole taka)")
        # offer_price = models.PositiveIntegerField(default=0, help_text="Offer/sale price in BDT")
    regular_price = models.IntegerField(null=True, blank=True)
    offer_price = models.IntegerField(null=True, blank=True)
    price_available = models.BooleanField(default=True)   # was a real number parsed?

    # Offer deadline (StarTech has countdowns)
    offer_deadline = models.DateTimeField(null=True, blank=True)

    # Specs: stored as JSON — StarTech gives dict, Techland gives list, both normalized here
    # Format: {"RAM": "8GB", "Storage": "512GB SSD", ...}
    specs = models.JSONField(default=dict, blank=True)

    # Raw category string from scraper (before mapping to Category)
    raw_category = models.CharField(max_length=200, blank=True, default='')

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_scraped_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-updated_at']
        indexes = [
            models.Index(fields=['brand']),
            models.Index(fields=['category']),
            models.Index(fields=['retailer']),
            models.Index(fields=['offer_price']),
            models.Index(fields=['is_available']),
        ]

    def __str__(self):
        return f'[{self.retailer.name}] {self.title}'

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(f'{self.retailer.slug}-{self.title}')[:540]
            slug = base_slug
            counter = 1
            while Product.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f'{base_slug}-{counter}'
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    @property
    def discount_percent(self):
        """How much % off is the offer price vs regular price."""
        if not self.has_offer or not self.regular_price:
            return 0
        if self.regular_price and self.offer_price and self.regular_price > self.offer_price:
            return round((1 - self.offer_price / self.regular_price) * 100)
        return 0

    @property
    def has_offer(self):
        if not self.price_available or self.regular_price is None or self.offer_price is None:
            return False
        return self.offer_price < self.regular_price

    @property
    def savings(self):
        """How much money saved vs regular price."""
        if self.has_offer:
            return self.regular_price - self.offer_price
        return 0

    @property
    def display_price(self):
        """The price to show users — offer price if on sale, else regular."""
        if not self.price_available or self.offer_price is None:
            return None
        return self.offer_price

class PriceHistory(models.Model):
    """
    Records every price change for a product.
    Every scrape that finds a different price adds a row here.
    This powers price history charts.
    """
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='price_history')
    regular_price = models.IntegerField(null=True, blank=True)
    offer_price = models.IntegerField(null=True, blank=True)
    price_available = models.BooleanField(default=True)
    scraped_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-scraped_at']
        verbose_name_plural = 'price histories'

    def __str__(self):
        return f'{self.product.title} — ৳{self.offer_price} @ {self.scraped_at.date()}'


class ScrapeLog(models.Model):
    """
    Records each scraping run — useful for debugging and monitoring.
    """
    STATUS_CHOICES = [
        ('running', 'Running'),
        ('success', 'Success'),
        ('partial', 'Partial (some failures)'),
        ('failed', 'Failed'),
    ]

    retailer = models.ForeignKey(Retailer, on_delete=models.CASCADE, related_name='scrape_logs')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='running')
    started_at = models.DateTimeField(default=timezone.now)
    finished_at = models.DateTimeField(null=True, blank=True)
    products_scraped = models.IntegerField(default=0)
    products_updated = models.IntegerField(default=0)
    products_created = models.IntegerField(default=0)
    error_message = models.TextField(blank=True, default='')

    class Meta:
        ordering = ['-started_at']

    def __str__(self):
        return f'{self.retailer.name} scrape @ {self.started_at.strftime("%Y-%m-%d %H:%M")} — {self.status}'

    @property
    def duration_seconds(self):
        if self.finished_at:
            return (self.finished_at - self.started_at).seconds
        return None
