"""
Base Scraper
============
Abstract base class all scrapers inherit from.
Provides shared session management, retry logic, and logging.
"""
import logging
import time
import warnings
from abc import ABC, abstractmethod
from typing import Optional

import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# Suppress bs4 markup warning (fired when parsing URLs accidentally)
warnings.filterwarnings('ignore', category=UserWarning, module='bs4')

logger = logging.getLogger(__name__)

# Mimic a real browser to avoid getting blocked
DEFAULT_HEADERS = {
    'User-Agent': (
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
        'AppleWebKit/537.36 (KHTML, like Gecko) '
        'Chrome/124.0.0.0 Safari/537.36'
    ),
    'Accept-Language': 'en-US,en;q=0.9',
    #'Accept-Encoding': 'gzip, deflate, br',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
}


class BaseScraper(ABC):
    """
    All retailer scrapers extend this class.

    Subclasses must implement:
        - retailer_name: str
        - base_url: str
        - categories: list[str]
        - scrape_category(category: str) -> list[dict]
    """
    retailer_name: str = ''
    base_url: str = ''
    categories: list[str] = []

    # Delay between requests (seconds) — be polite to the servers
    REQUEST_DELAY = 1.0
    # Max pages per category to scrape
    MAX_PAGES = 10

    def __init__(self):
        self.session = self._build_session()
        self._init_session()

    def _build_session(self) -> requests.Session:
        """Create a session with retry logic built in."""
        s = requests.Session()
        s.headers.update(DEFAULT_HEADERS)

        retry = Retry(
            total=3,
            backoff_factor=1.5,
            status_forcelist=[429, 500, 502, 503, 504],
        )
        adapter = HTTPAdapter(max_retries=retry)
        s.mount('http://', adapter)
        s.mount('https://', adapter)
        return s

    def _init_session(self):
        """
        Some sites set cookies on first visit.
        Do a quick POST/GET to the homepage to init the session.
        """
        try:
            self.session.get(self.base_url, timeout=15)
        except Exception as e:
            logger.warning(f"{self.retailer_name}: session init failed: {e}")

    def get(self, url: str, timeout: int = 20) -> Optional[BeautifulSoup]:
        """
        Fetch a URL and return a BeautifulSoup object.
        Returns None on failure.
        """
        try:
            time.sleep(self.REQUEST_DELAY)
            r = self.session.get(url, timeout=timeout)
            r.raise_for_status()
            return BeautifulSoup(r.text, 'lxml')
        except requests.exceptions.RequestException as e:
            logger.error(f"{self.retailer_name}: GET failed for {url}: {e}")
            return None

    def scrape_all(self) -> list[dict]:
        """
        Scrape all configured categories.
        Returns a flat list of raw product dicts.
        """
        all_products = []
        for category in self.categories:
            logger.info(f"{self.retailer_name}: scraping category '{category}'")
            try:
                products = self.scrape_category(category)
                all_products.extend(products)
                logger.info(f"{self.retailer_name}: '{category}' → {len(products)} products")
            except Exception as e:
                logger.error(f"{self.retailer_name}: failed on category '{category}': {e}", exc_info=True)
        return all_products

    @abstractmethod
    def scrape_category(self, category: str) -> list[dict]:
        """Scrape all products from a single category. Return list of raw dicts."""
        pass
