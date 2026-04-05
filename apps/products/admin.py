from django.contrib import admin
from django.utils.html import format_html
from .models import Retailer, Category, Product, PriceHistory, ScrapeLog


@admin.register(Retailer)
class RetailerAdmin(admin.ModelAdmin):
    list_display = ['name', 'base_url', 'is_active', 'created_at']
    list_editable = ['is_active']
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug', 'parent']
    prepopulated_fields = {'slug': ('name',)}


class PriceHistoryInline(admin.TabularInline):
    model = PriceHistory
    extra = 0
    readonly_fields = ['regular_price', 'offer_price', 'scraped_at']
    can_delete = False
    max_num = 10


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = [
        'title', 'brand', 'retailer', 'category',
        'regular_price', 'offer_price', 'discount_percent',
        'is_available', 'last_scraped_at'
    ]
    list_filter = ['retailer', 'category', 'brand', 'is_available']
    search_fields = ['title', 'brand']
    readonly_fields = ['id', 'slug', 'created_at', 'updated_at', 'last_scraped_at', 'discount_percent']
    inlines = [PriceHistoryInline]

    def discount_percent(self, obj):
        pct = obj.discount_percent
        if pct > 0:
            return format_html('<span style="color:green;font-weight:bold;">{}% OFF</span>', pct)
        return '-'
    discount_percent.short_description = 'Discount'


@admin.register(PriceHistory)
class PriceHistoryAdmin(admin.ModelAdmin):
    list_display = ['product', 'regular_price', 'offer_price', 'scraped_at']
    list_filter = ['scraped_at']
    readonly_fields = ['product', 'regular_price', 'offer_price', 'scraped_at']


@admin.register(ScrapeLog)
class ScrapeLogAdmin(admin.ModelAdmin):
    list_display = [
        'retailer', 'status', 'started_at', 'finished_at',
        'products_scraped', 'products_created', 'products_updated'
    ]
    list_filter = ['retailer', 'status']
    readonly_fields = [f.name for f in ScrapeLog._meta.fields]
