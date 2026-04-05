"""
Celery Tasks
============
Defines periodic scraping tasks that Celery Beat will schedule.

To set up the schedule, run this once after migrations:
    python manage.py setup_scraper_schedule

Or add it to your post-deploy script.
"""
import logging
from celery import shared_task
from django.utils import timezone

from apps.products.models import Retailer, ScrapeLog
from .pipeline import run_pipeline
from .startech import StarTechScraper
from .techland import TechlandScraper
from .ryans import RyansScraper

logger = logging.getLogger(__name__)

# Maps retailer slug → (scraper class, retailer defaults)
SCRAPER_REGISTRY = {
    'startech': (StarTechScraper, {
        'name': 'StarTech',
        'base_url': 'https://www.startech.com.bd/',
    }),
    'techland': (TechlandScraper, {
        'name': 'Techland',
        'base_url': 'https://www.techlandbd.com/',
    }),
    'ryans': (RyansScraper, {
        'name': 'Ryans',
        'base_url': 'https://www.ryanscomputers.com/',
    }),
}


def _get_or_create_retailer(slug: str, defaults: dict) -> Retailer:
    retailer, created = Retailer.objects.get_or_create(
        slug=slug,
        defaults=defaults
    )
    if created:
        logger.info(f"Created retailer: {retailer.name}")
    return retailer


@shared_task(bind=True, max_retries=2, default_retry_delay=300)
def scrape_retailer(self, retailer_slug: str):
    """
    Celery task: scrape a single retailer and push to DB via pipeline.
    Retries up to 2 times on failure with a 5-minute delay.
    """
    if retailer_slug not in SCRAPER_REGISTRY:
        logger.error(f"Unknown retailer slug: {retailer_slug!r}")
        return

    ScraperClass, defaults = SCRAPER_REGISTRY[retailer_slug]
    retailer = _get_or_create_retailer(retailer_slug, defaults)

    if not retailer.is_active:
        logger.info(f"Retailer {retailer.name} is inactive, skipping.")
        return

    # Start a scrape log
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

        # Retry
        raise self.retry(exc=exc)


@shared_task
def scrape_all_retailers():
    """
    Master task: triggers scraping for all active retailers.
    This is what Celery Beat calls on the schedule.
    """
    logger.info("Starting scheduled scrape for all retailers")
    for slug in SCRAPER_REGISTRY:
        scrape_retailer.delay(slug)
    logger.info(f"Queued scrape tasks for: {list(SCRAPER_REGISTRY.keys())}")
