"""
Management command: python manage.py setup_scraper_schedule

Run this once after migrations to:
1. Register all retailers in the DB
2. Create all categories
3. Set up Celery Beat periodic task schedule
"""
from django.core.management.base import BaseCommand
from django.conf import settings
from django_celery_beat.models import PeriodicTask, IntervalSchedule
from apps.products.models import Retailer, Category
from apps.scraper.pipeline import CATEGORY_MAP
import json


RETAILERS = [
    {
        'name': 'StarTech',
        'slug': 'startech',
        'base_url': 'https://www.startech.com.bd/',
    },
    {
        'name': 'Techland',
        'slug': 'techland',
        'base_url': 'https://www.techlandbd.com/',
    },
    {
        'name': 'Ryans',
        'slug': 'ryans',
        'base_url': 'https://www.ryanscomputers.com/',
    },
]

# Canonical categories with display names
CANONICAL_CATEGORIES = {
    'laptops': 'Laptops & Notebooks',
    'desktops': 'Desktop Computers',
    'components': 'PC Components',
    'monitors': 'Monitors',
    'ups-ips': 'UPS & IPS',
    'tablets': 'Tablets',
    'office': 'Office Equipment',
    'cameras': 'Cameras',
    'security': 'Security & CCTV',
    'networking': 'Networking',
    'accessories': 'Accessories',
    'software': 'Software',
    'tv-entertainment': 'TV & Entertainment',
    'gadgets': 'Gadgets & Smartwatches',
    'gaming': 'Gaming',
}


class Command(BaseCommand):
    help = 'Seeds retailers, categories and sets up Celery Beat schedule'

    def handle(self, *args, **options):
        self.stdout.write(self.style.MIGRATE_HEADING('Setting up DealFinder...'))

        self._seed_retailers()
        self._seed_categories()
        self._setup_beat_schedule()

        self.stdout.write(self.style.SUCCESS('Setup complete!'))

    def _seed_retailers(self):
        self.stdout.write('  → Seeding retailers...')
        for data in RETAILERS:
            retailer, created = Retailer.objects.get_or_create(
                slug=data['slug'],
                defaults={
                    'name': data['name'],
                    'base_url': data['base_url'],
                    'is_active': True,
                }
            )
            status = 'created' if created else 'already exists'
            self.stdout.write(f'     {retailer.name}: {status}')

    def _seed_categories(self):
        self.stdout.write('  → Seeding categories...')
        # Build retailer_category_map for each canonical category
        reverse_map = {}  # canonical_slug → {retailer_slug: raw_category}
        for raw_cat, canonical_slug in CATEGORY_MAP.items():
            if canonical_slug not in reverse_map:
                reverse_map[canonical_slug] = {}
            # Determine retailer from the raw category name convention
            # (StarTech uses kebab-case, Techland has unique names)
            # We'll store all raw names that map here
            reverse_map[canonical_slug][raw_cat] = raw_cat

        for slug, name in CANONICAL_CATEGORIES.items():
            category, created = Category.objects.get_or_create(
                slug=slug,
                defaults={
                    'name': name,
                    'retailer_category_map': reverse_map.get(slug, {}),
                }
            )
            status = 'created' if created else 'already exists'
            self.stdout.write(f'     {name}: {status}')

    def _setup_beat_schedule(self):
        self.stdout.write('  → Setting up Celery Beat schedule...')
        hours = getattr(settings, 'SCRAPE_INTERVAL_HOURS', 6)

        schedule, _ = IntervalSchedule.objects.get_or_create(
            every=hours,
            period=IntervalSchedule.HOURS,
        )

        task, created = PeriodicTask.objects.get_or_create(
            name='Scrape all retailers',
            defaults={
                'task': 'apps.scraper.tasks.scrape_all_retailers',
                'interval': schedule,
                'args': json.dumps([]),
                'enabled': True,
            }
        )
        if not created:
            task.interval = schedule
            task.enabled = True
            task.save()

        status = 'created' if created else 'updated'
        self.stdout.write(
            f'     Periodic task {status}: runs every {hours} hours'
        )
