"""
StarTech BD Scraper
===================
Scrapes product listings from startech.com.bd

Data shape produced (matches pipeline expectations):
{
    "Title": str,
    "URL": str,
    "Image URL": str,
    "Regular Price": str,   # "৳1,200" — pipeline will clean
    "Offer Price": str,
    "Brand": str,
    "Category": str,        # raw category slug e.g. "laptop-notebook"
    "Specs": dict,          # {"RAM": "8GB", ...}
    "Offer Deadline": str,  # "March 7, 2022 23:59:00" or ""
}
"""
import logging
from .base_scraper import BaseScraper

logger = logging.getLogger(__name__)


class StarTechScraper(BaseScraper):
    retailer_name = 'StarTech'
    base_url = 'https://www.startech.com.bd/'

    categories = [
        'laptop-notebook',
        'desktops',
        'component',
        'monitor',
        'ups-ips',
        'tablet-pc',
        'office-equipment',
        'camera',
        'Security-Camera',
        'networking',
        'accessories',
        'software',
        'server-networking',
        'television-shop',
        'gadget',
        'gaming',
    ]

# !! IMPORTANT:
# This is the actual code for a full scrape. 
# Currently using the one below to only scrape 
# 10 products of each catagory for testing phase 

    # def scrape_category(self, category: str) -> list[dict]:
    #     products = []

    #     for page in range(1, self.MAX_PAGES + 1):
    #         url = f'{self.base_url}{category}?page={page}'
    #         soup = self.get(url)

    #         if soup is None:
    #             break

    #         items = soup.find_all('div', class_='p-item')

    #         if not items:
    #             # No more pages
    #             break

    #         for item in items:
    #             try:
    #                 product = self._parse_list_item(item, category)
    #                 if product:
    #                     products.append(product)
    #             except Exception as e:
    #                 logger.warning(f"StarTech: failed to parse list item: {e}")

    #     # Enrich with detail page data (brand, specs, regular price, deadline)
    #     self._enrich_from_detail_pages(products)
    #     return products


# Temporary smaller scrapping for testing

    def scrape_category(self, category: str) -> list[dict]:
        products = []

        # 1. HARD CAP: For local testing and presentation, only pull page 1
        for page in range(1, min(2, self.MAX_PAGES + 1)):
            url = f'{self.base_url}{category}?page={page}'
            soup = self.get(url)

            if soup is None:
                break

            items = soup.find_all('div', class_='p-item')

            if not items:
                break

            for item in items:
                try:
                    product = self._parse_list_item(item, category)
                    if product:
                        products.append(product)
                except Exception as e:
                    logger.warning(f"StarTech: failed to parse list item: {e}")

        # 2. HARD CAP: Only enrich the first 10 items per category for the presentation
        showcase_products = products[:10]

        logger.info(f"StarTech: Capping enrichment to {len(showcase_products)} products for category '{category}' to protect disk storage.")
        
        # Enrich only the capped subset with detail page data
        self._enrich_from_detail_pages(showcase_products)
        
        return showcase_products



    def _parse_list_item(self, item, category: str) -> dict | None:
        """Extract basic product info from a listing card."""
        try:
            # Title and URL
            name_tag = item.find('h4', class_='p-item-name')
            if not name_tag:
                return None
            a_tag = name_tag.find('a')
            if not a_tag:
                return None
            title = a_tag.get_text(strip=True)
            url = a_tag.get('href', '').strip()

            # Image
            img_div = item.find('div', class_='p-item-img')
            image_url = ''
            if img_div:
                img = img_div.find('img')
                if img:
                    image_url = img.get('src', img.get('data-src', ''))

            # Price
            price_div = item.find('div', class_='p-item-price')
            offer_price = ''
            if price_div:
                span = price_div.find('span')
                if span:
                    offer_price = span.get_text(strip=True)

            # Short specs from listing
            specs_list = []
            short_desc = item.find('div', class_='short-description')
            if short_desc:
                for li in short_desc.find_all('li'):
                    text = li.get_text(strip=True)
                    if text:
                        specs_list.append(text)

            return {
                'Title': title,
                'URL': url,
                'Image URL': image_url,
                'Regular Price': offer_price,
                'Offer Price': offer_price,
                'Brand': '',
                'Category': category,
                'Specs': specs_list,
                'Offer Deadline': '',
            }
        except Exception as e:
            logger.warning(f"StarTech: list item parse error: {e}")
            return None

    def _enrich_from_detail_pages(self, products: list[dict]):
        """
        Visit each product's detail page to get:
        - Actual regular price (vs discounted)
        - Brand
        - Full specs dict
        - Offer deadline (countdown)
        """
        for p in products:
            if not p.get('URL'):
                continue
            soup = self.get(p['URL'])
            if soup is None:
                continue

            try:
                # Offer deadline (countdown timer)
                countdown = soup.find('div', class_='countdown')
                if countdown and countdown.get('data-date'):
                    p['Offer Deadline'] = countdown['data-date']

                # Regular price
                reg_price_td = soup.find(
                    'td',
                    attrs={'class': 'product-info-data product-regular-price'}
                )
                if reg_price_td:
                    p['Regular Price'] = reg_price_td.get_text(strip=True)

                # Brand
                brand_tr = soup.find(
                    'tr',
                    attrs={'class': 'product-info-group', 'itemprop': 'brand'}
                )
                if brand_tr:
                    brand_td = brand_tr.find(
                        'td',
                        attrs={'class': 'product-info-data product-brand'}
                    )
                    if brand_td:
                        p['Brand'] = brand_td.get_text(strip=True)

                # Specs (key/value table in #specification section)
                spec_section = soup.find('section', attrs={'id': 'specification'})
                if spec_section:
                    keys = [
                        td.get_text(strip=True)
                        for td in spec_section.find_all('td', attrs={'class': 'name'})
                    ]
                    values = [
                        td.get_text(strip=True)
                        for td in spec_section.find_all('td', attrs={'class': 'value'})
                    ]
                    p['Specs'] = dict(zip(keys, values))

            except Exception as e:
                logger.warning(f"StarTech: detail page error for {p.get('URL')}: {e}")
