"""
Celery Tasks
============
Periodic scraping and maintenance tasks.
"""
import logging
from celery import shared_task
from django.utils import timezone
from datetime import timedelta

from apps.products.models import Retailer, ScrapeLog, PriceHistory
from .pipeline import run_pipeline
from .startech import StarTechScraper

logger = logging.getLogger(__name__)

SCRAPER_REGISTRY = {
    'startech': (StarTechScraper, {
        'name': 'StarTech',
        'base_url': 'https://www.startech.com.bd/',
    }),
}


def _get_or_create_retailer(slug: str, defaults: dict) -> Retailer:
    retailer, created = Retailer.objects.get_or_create(slug=slug, defaults=defaults)
    if created:
        logger.info(f"Created retailer: {retailer.name}")
    return retailer


@shared_task(bind=True, max_retries=2, default_retry_delay=300)
def scrape_retailer(self, retailer_slug: str):
    """Scrape a single retailer and push to DB via pipeline."""
    if retailer_slug not in SCRAPER_REGISTRY:
        logger.error(f"Unknown retailer slug: {retailer_slug!r}")
        return

    ScraperClass, defaults = SCRAPER_REGISTRY[retailer_slug]
    retailer = _get_or_create_retailer(retailer_slug, defaults)

    if not retailer.is_active:
        logger.info(f"Retailer {retailer.name} is inactive, skipping.")
        return

    scrape_log = ScrapeLog.objects.create(
        retailer=retailer,
        status='running',
        started_at=timezone.now(),
    )

    try:
        logger.info(f"Starting scrape for {retailer.name}")
        scraper = ScraperClass()
        raw_products = scraper.scrape_all()
        summary = run_pipeline(retailer, raw_products, scrape_log)
        logger.info(f"Scrape complete for {retailer.name}: {summary}")
        return summary

    except Exception as exc:
        scrape_log.status = 'failed'
        scrape_log.error_message = str(exc)
        scrape_log.finished_at = timezone.now()
        scrape_log.save()
        logger.error(f"Scrape failed for {retailer.name}: {exc}", exc_info=True)
        raise self.retry(exc=exc)


@shared_task
def scrape_all_retailers():
    """Master task: triggers scraping for all active retailers."""
    logger.info("Starting scheduled scrape for all retailers")
    for slug in SCRAPER_REGISTRY:
        scrape_retailer.delay(slug)
    logger.info(f"Queued scrape tasks for: {list(SCRAPER_REGISTRY.keys())}")


@shared_task
def cleanup_old_price_history():
    """
    Deletes PriceHistory records older than 90 days.
    Keeps the database lean — we only show 90 days in the chart anyway.
    """
    cutoff = timezone.now() - timedelta(days=90)
    deleted_count, _ = PriceHistory.objects.filter(scraped_at__lt=cutoff).delete()

    if deleted_count:
        logger.info(f"Price history cleanup: deleted {deleted_count} records older than 90 days")
    else:
        logger.info("Price history cleanup: nothing to delete")

    return deleted_count