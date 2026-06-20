# run this in a separate terminal from the server terminal to scrape:
# python manage.py run_manual_scrape 

import logging
from django.core.management.base import BaseCommand
from django.utils import timezone
from apps.products.models import Retailer, ScrapeLog
# Adjust these imports if your pipelines/scrapers are inside a different folder name
from apps.scraper.startech import StarTechScraper
from apps.scraper.pipeline import run_pipeline

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = 'Manually runs StarTech scraper and collects 10 items per category directly into the DB.'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS("Starting manual presentation scraper loop..."))

        # 1. Setup Retailer configuration
        retailer, created = Retailer.objects.get_or_create(
            slug='startech',
            defaults={
                'name': 'StarTech',
                'base_url': 'https://www.startech.com.bd/',
                'is_active': True
            }
        )

        # 2. Open a clean log tracking session
        scrape_log = ScrapeLog.objects.create(
            retailer=retailer,
            status='running',
            started_at=timezone.now(),
        )

        try:
            scraper = StarTechScraper()
            all_collected_products = []

            # 3. Loop through categories manually
            for category in scraper.categories:
                self.stdout.write(f"Scraping category: {category}...")
                category_products = scraper.scrape_category(category)
                all_collected_products.extend(category_products)
                self.stdout.write(self.style.SUCCESS(f"Successfully grabbed {len(category_products)} items from {category}"))

            # 4. Save everything directly to your E-drive database via the pipeline
            self.stdout.write("Processing products through database pipeline...")
            summary = run_pipeline(retailer, all_collected_products, scrape_log)
            
            self.stdout.write(self.style.SUCCESS(f"Done! Pipeline Summary: {summary}"))

        except Exception as e:
            scrape_log.status = 'failed'
            scrape_log.error_message = str(e)
            scrape_log.finished_at = timezone.now()
            scrape_log.save()
            self.stdout.write(self.style.ERROR(f"Scraper broke: {e}"))