"""
Management command: python manage.py setup_scraper_schedule

Run this once after migrations to:
1. Register all retailers in the DB
2. Create all categories
3. Set up Celery Beat periodic task schedule
   - Scrape all retailers every N hours
   - Clean old price history once daily
"""
from django.core.management.base import BaseCommand
from django.conf import settings
from django_celery_beat.models import PeriodicTask, IntervalSchedule, CrontabSchedule
from apps.products.models import Retailer, Category
from apps.scraper.pipeline import CATEGORY_MAP
import json


RETAILERS = [
    {'name': 'StarTech', 'slug': 'startech', 'base_url': 'https://www.startech.com.bd/'},
]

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
        self._setup_scrape_schedule()
        self._setup_cleanup_schedule()
        self.stdout.write(self.style.SUCCESS('Setup complete!'))

    def _seed_retailers(self):
        self.stdout.write('  → Seeding retailers...')
        for data in RETAILERS:
            retailer, created = Retailer.objects.get_or_create(
                slug=data['slug'],
                defaults={'name': data['name'], 'base_url': data['base_url'], 'is_active': True}
            )
            self.stdout.write(f"     {retailer.name}: {'created' if created else 'exists'}")

    def _seed_categories(self):
        self.stdout.write('  → Seeding categories...')
        for slug, name in CANONICAL_CATEGORIES.items():
            category, created = Category.objects.get_or_create(
                slug=slug, defaults={'name': name}
            )
            self.stdout.write(f"     {name}: {'created' if created else 'exists'}")

    def _setup_scrape_schedule(self):
        self.stdout.write('  → Setting up scrape schedule...')
        hours = getattr(settings, 'SCRAPE_INTERVAL_HOURS', 6)
        schedule, _ = IntervalSchedule.objects.get_or_create(
            every=hours, period=IntervalSchedule.HOURS
        )
        task, created = PeriodicTask.objects.update_or_create(
            name='Scrape all retailers',
            defaults={
                'task': 'apps.scraper.tasks.scrape_all_retailers',
                'interval': schedule,
                'crontab': None,
                'args': json.dumps([]),
                'enabled': True,
            }
        )
        self.stdout.write(f"     Scrape task: {'created' if created else 'updated'} (every {hours}h)")

    def _setup_cleanup_schedule(self):
        self.stdout.write('  → Setting up price history cleanup schedule...')
        # Run at 3 AM every day (low traffic time)
        schedule, _ = CrontabSchedule.objects.get_or_create(
            minute='0', hour='3',
            day_of_week='*', day_of_month='*', month_of_year='*'
        )
        task, created = PeriodicTask.objects.update_or_create(
            name='Clean old price history (90d)',
            defaults={
                'task': 'apps.scraper.tasks.cleanup_old_price_history',
                'crontab': schedule,
                'interval': None,
                'args': json.dumps([]),
                'enabled': True,
            }
        )
        self.stdout.write(f"     Cleanup task: {'created' if created else 'updated'} (daily at 3 AM)")
