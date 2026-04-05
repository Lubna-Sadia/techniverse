"""
Techland BD Scraper (Updated for new Tailwind-based site)
==========================================================
Techland rebuilt their site with Tailwind CSS.
New structure uses <article> tags inside .product-grid-optimized

Data shape produced:
{
    "Title": str,
    "URL": str,
    "Image URL": str,
    "Regular Price": str,
    "Offer Price": str,
    "Brand": str,
    "Category": str,
    "Sub Category": str,
    "Specs": list,
    "Offer Deadline": "",
}
"""
import logging
from .base_scraper import BaseScraper

logger = logging.getLogger(__name__)


class TechlandScraper(BaseScraper):
    retailer_name = 'Techland'
    base_url = 'https://www.techlandbd.com/'

    categories = [
        'brand-laptops',
        'desktop-computer',
        'pc-components',
        'computer-monitor',
        'ups',
        'shop-cameras',
        'security-surveillance',
        'server-networking',
        'accessories',
        'shop-software',
        'tv-home-entertainment',
        'smart-watch-gadget',
        'gaming-chair-table',
    ]

    def scrape_category(self, category: str) -> list[dict]:
        products = []

        for page in range(1, self.MAX_PAGES + 1):
            url = f'{self.base_url}{category}?page={page}'
            soup = self.get(url)

            if soup is None:
                break

            grid = soup.find('div', class_='product-grid-optimized')
            if not grid:
                logger.warning(f"Techland: no product grid found on {url}")
                break

            items = grid.find_all('article')
            if not items:
                break

            for item in items:
                try:
                    product = self._parse_item(item, category)
                    if product:
                        products.append(product)
                except Exception as e:
                    logger.warning(f"Techland: failed to parse item: {e}")

            next_page = soup.find('a', attrs={'rel': 'next'})
            if not next_page:
                break

        self._enrich_from_detail_pages(products)
        return products

    def _parse_item(self, item, category: str) -> dict | None:
        try:
            h4 = item.find('h4')
            if not h4:
                return None
            a_tag = h4.find('a')
            if not a_tag:
                return None

            title = a_tag.get_text(strip=True)
            url = a_tag.get('href', '').strip()
            if not url.startswith('http'):
                url = self.base_url.rstrip('/') + '/' + url.lstrip('/')

            img = item.find('img')
            image_url = ''
            if img:
                image_url = img.get('src', img.get('data-src', ''))

            offer_price = ''
            regular_price = ''

            price_spans = item.find_all('span')
            for span in price_spans:
                classes = ' '.join(span.get('class', []))
                text = span.get_text(strip=True)
                if not text or '৳' not in text:
                    continue
                # Skip "Save : ৳ X" badge
                if 'save' in text.lower():
                    continue
                if 'line-through' in classes:
                    regular_price = text
                elif 'font-bold' in classes and not offer_price:
                    offer_price = text

            if not offer_price:
                offer_price = regular_price
            if not regular_price:
                regular_price = offer_price

            return {
                'Title': title,
                'URL': url,
                'Image URL': image_url,
                'Regular Price': regular_price or offer_price,
                'Offer Price': offer_price,
                'Brand': '',
                'Category': category,
                'Sub Category': '',
                'Specs': [],
                'Offer Deadline': '',
            }
        except Exception as e:
            logger.warning(f"Techland: item parse error: {e}")
            return None

    def _enrich_from_detail_pages(self, products: list[dict]):
        for p in products:
            if not p.get('URL'):
                continue
            soup = self.get(p['URL'])
            if soup is None:
                continue

            try:
                brand = ''
                brand_meta = soup.find('meta', attrs={'property': 'product:brand'})
                if brand_meta:
                    brand = brand_meta.get('content', '')

                if not brand:
                    for row in soup.find_all('tr'):
                        cells = row.find_all('td')
                        if len(cells) >= 2:
                            key = cells[0].get_text(strip=True).lower()
                            if 'brand' in key:
                                brand = cells[1].get_text(strip=True)
                                break

                if brand:
                    p['Brand'] = brand

                specs = []
                spec_section = (
                    soup.find('div', id='specification') or
                    soup.find('div', class_=lambda c: c and 'spec' in c.lower())
                )

                if spec_section:
                    rows = spec_section.find_all('tr')
                    for row in rows:
                        cells = row.find_all('td')
                        if len(cells) >= 2:
                            key = cells[0].get_text(strip=True)
                            val = cells[1].get_text(strip=True)
                            if key and val:
                                specs.append(f'{key}: {val}')

                if specs:
                    p['Specs'] = specs

            except Exception as e:
                logger.warning(f"Techland: detail page error for {p.get('URL')}: {e}")
