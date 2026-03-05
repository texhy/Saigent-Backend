import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import logging
import time

logger = logging.getLogger(__name__)


class WebsiteScraper:
    """Website scraper for extracting content from web pages"""
    
    def __init__(self, base_url, max_pages=50):
        self.base_url = base_url
        self.max_pages = max_pages
        self.visited_urls = set()
        self.domain = urlparse(base_url).netloc
        self.delay = 0.5  # Delay between requests to be polite
    
    def scrape(self):
        """Scrape website and return pages"""
        pages = []
        to_visit = [self.base_url]
        
        logger.info(f"🕷️ Starting scrape of {self.base_url} (max {self.max_pages} pages)")
        
        while to_visit and len(pages) < self.max_pages:
            url = to_visit.pop(0)
            
            if url in self.visited_urls:
                continue
            
            try:
                page_data = self._scrape_page(url)
                if page_data:
                    pages.append(page_data)
                    logger.info(f"✅ Scraped page {len(pages)}/{self.max_pages}: {url}")
                    
                    # Add internal links to queue
                    for link in page_data.get('links', []):
                        if link not in self.visited_urls and len(pages) < self.max_pages:
                            to_visit.append(link)
                
                self.visited_urls.add(url)
                
                # Be polite - delay between requests
                time.sleep(self.delay)
                
            except Exception as e:
                logger.error(f"❌ Error scraping {url}: {e}")
                self.visited_urls.add(url)
        
        logger.info(f"✅ Scraping complete: {len(pages)} pages scraped")
        return pages
    
    def _scrape_page(self, url):
        """Scrape a single page"""
        try:
            response = requests.get(url, timeout=10, headers={
                'User-Agent': 'Mozilla/5.0 (compatible; SAIgentBot/1.0)'
            })
            
            if response.status_code != 200:
                logger.warning(f"⚠️ Page returned status {response.status_code}: {url}")
                return None
            
            # Check content type
            content_type = response.headers.get('content-type', '')
            if 'text/html' not in content_type:
                logger.warning(f"⚠️ Skipping non-HTML content: {url}")
                return None
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Remove unwanted elements
            for element in soup(['script', 'style', 'nav', 'footer', 'header', 'aside', 'iframe']):
                element.decompose()
            
            # Extract text content
            text = soup.get_text(separator=' ', strip=True)
            
            # Clean up whitespace
            text = ' '.join(text.split())
            
            # Skip if content is too short
            if len(text) < 100:
                logger.warning(f"⚠️ Skipping page with insufficient content: {url}")
                return None
            
            # Extract title
            title = soup.find('title')
            title_text = title.get_text().strip() if title else url
            
            # Extract meta description
            meta_desc = soup.find('meta', attrs={'name': 'description'})
            description = meta_desc.get('content', '') if meta_desc else ''
            
            # Extract internal links
            links = []
            for link in soup.find_all('a', href=True):
                href = urljoin(url, link['href'])
                # Only include internal links
                if urlparse(href).netloc == self.domain:
                    # Remove fragments and query params for cleaner URLs
                    clean_href = href.split('#')[0].split('?')[0]
                    if clean_href and clean_href not in links:
                        links.append(clean_href)
            
            return {
                'url': url,
                'title': title_text,
                'description': description,
                'content': text,
                'links': list(set(links)),
                'word_count': len(text.split())
            }
            
        except requests.RequestException as e:
            logger.error(f"❌ Request error for {url}: {e}")
            return None
        except Exception as e:
            logger.error(f"❌ Error scraping page {url}: {e}", exc_info=True)
            return None

