"""
Ryans BD Scraper
================
Scrapes product listings from ryanscomputers.com

Data shape produced (matches pipeline expectations):
{
    "Title": str,
    "URL": str,
    "Image URL": str,
    "Regular Price": str,
    "Offer Price": str,
    "Brand": str,
    "Category": str,
    "Specs": list,   # list of spec strings, pipeline normalizes to dict
    "Offer Deadline": str,
}

NOTE: Ryans site structure may differ. These selectors should be verified
against the live site and updated if needed. The base class handles retries.
"""
import logging
from .base_scraper import BaseScraper

logger = logging.getLogger(__name__)


class RyansScraper(BaseScraper):
    retailer_name = 'Ryans'
    base_url = 'https://www.ryanscomputers.com/'

    # Ryans category slugs — verify these against the live site
    categories = [
        'laptop',
        'desktop',
        'components',
        'monitor',
        'ups',
        'tablet',
        'office',
        'camera',
        'cctv-camera',
        'networking',
        'accessories',
        'software',
        'tv',
        'gadget',
        'gaming',
    ]

    def scrape_category(self, category: str) -> list[dict]:
        products = []

        for page in range(1, self.MAX_PAGES + 1):
            url = f'{self.base_url}category/{category}?page={page}'
            soup = self.get(url)

            if soup is None:
                break

            # Ryans uses a card-based product grid
            items = soup.find_all('div', class_='card-body')

            if not items:
                break

            for item in items:
                try:
                    product = self._parse_list_item(item, category)
                    if product:
                        products.append(product)
                except Exception as e:
                    logger.warning(f"Ryans: failed to parse list item: {e}")

            # Check if there's a next page
            next_btn = soup.find('a', attrs={'rel': 'next'})
            if not next_btn:
                break

        self._enrich_from_detail_pages(products)
        return products

    def _parse_list_item(self, item, category: str) -> dict | None:
        """Extract basic product info from listing card."""
        try:
            title_tag = item.find('p', class_='card-text')
            if not title_tag:
                title_tag = item.find('h5')
            if not title_tag:
                return None

            a_tag = title_tag.find('a') or item.find('a')
            if not a_tag:
                return None

            title = a_tag.get_text(strip=True)
            url = a_tag.get('href', '')
            if url and not url.startswith('http'):
                url = self.base_url.rstrip('/') + '/' + url.lstrip('/')

            # Image
            img = item.find('img')
            image_url = ''
            if img:
                image_url = img.get('src', img.get('data-src', ''))

            # Price — Ryans shows both new/old price
            price_tag = item.find('p', class_='price')
            offer_price = ''
            regular_price = ''
            if price_tag:
                new_price = price_tag.find('span', class_='new-price')
                old_price = price_tag.find('span', class_='old-price')
                offer_price = (new_price or price_tag).get_text(strip=True)
                regular_price = old_price.get_text(strip=True) if old_price else offer_price

            return {
                'Title': title,
                'URL': url,
                'Image URL': image_url,
                'Regular Price': regular_price or offer_price,
                'Offer Price': offer_price,
                'Brand': '',
                'Category': category,
                'Specs': [],
                'Offer Deadline': '',
            }
        except Exception as e:
            logger.warning(f"Ryans: list item parse error: {e}")
            return None

    def _enrich_from_detail_pages(self, products: list[dict]):
        """Visit detail pages for brand and specs."""
        for p in products:
            if not p.get('URL'):
                continue
            soup = self.get(p['URL'])
            if soup is None:
                continue

            try:
                # Brand — usually in a breadcrumb or product meta
                brand_tag = soup.find('span', class_='brand-name') or \
                            soup.find('a', attrs={'data-type': 'brand'})
                if brand_tag:
                    p['Brand'] = brand_tag.get_text(strip=True)

                # Specs table
                specs = []
                spec_table = soup.find('table', class_='table-spec') or \
                             soup.find('div', class_='specification')
                if spec_table:
                    rows = spec_table.find_all('tr')
                    for row in rows:
                        cells = row.find_all(['td', 'th'])
                        if len(cells) >= 2:
                            key = cells[0].get_text(strip=True)
                            val = cells[1].get_text(strip=True)
                            if key and val:
                                specs.append(f'{key}: {val}')
                p['Specs'] = specs

            except Exception as e:
                logger.warning(f"Ryans: detail page error for {p.get('URL')}: {e}")
