# sAIgent Codebase Documentation

## Table of Contents
1. [Overview](#overview)
2. [Project Structure](#project-structure)
3. [Scrapers Module - Detailed Analysis](#scrapers-module---detailed-analysis)
4. [Frontend Application](#frontend-application)
5. [Crawler System - Deep Dive](#crawler-system---deep-dive)
6. [API Integration Points](#api-integration-points)
7. [Future API Development](#future-api-development)

---

## Overview

The sAIgent project consists of two main components:
- **Backend Scrapers**: A Python-based intelligent web crawler system for extracting product data from e-commerce websites
- **Frontend Application**: A Next.js-based dashboard for managing conversations, leads, knowledge base, and scrapers

The scrapers module uses **Crawl4AI** for web crawling and **Ollama** (local LLM) for intelligent product detection and data extraction.

---

## Project Structure

```
saigent-backend/
├── scrapers/
│   ├── auto/                    # Core crawler module
│   │   ├── __init__.py
│   │   ├── config.py           # Configuration management
│   │   ├── crawler.py          # Main crawler logic
│   │   ├── extractor.py        # Product extraction orchestration
│   │   ├── llm_integration.py  # Ollama LLM integration
│   │   ├── image_utils.py      # Image extraction & validation
│   │   ├── dynamic_filter.py   # Smart image filtering
│   │   ├── utils.py            # Helper functions
│   │   └── README.md
│   ├── main.py                 # CLI entry point
│   └── demo.py                 # Demo script
└── saigent-frontend/           # Next.js frontend (separate directory)
    ├── app/                    # Next.js app router
    │   ├── dashboard/          # Dashboard pages
    │   ├── auth/               # Authentication
    │   └── onboarding/        # Onboarding flow
    └── components/             # React components
```

---

## Scrapers Module - Detailed Analysis

### 1. `main.py` - CLI Entry Point

**Purpose**: Command-line interface for running the crawler with various configuration options.

**Key Features**:
- Argument parsing for all crawler parameters
- Ollama connection validation before crawling
- Model availability checking
- Graceful error handling and checkpoint saving on interruption

**Main Functions**:
- `parse_arguments()`: Parses command-line arguments
- `main()`: Async entry point that:
  1. Validates Ollama connection
  2. Checks if the specified model is available
  3. Initializes and runs the crawler
  4. Saves results to JSON file

**Usage Example**:
```bash
python scrapers/main.py https://example-store.com --strategy bfs --max-pages 50 --model llama3.1:8b
```

---

### 2. `demo.py` - Demo Script

**Purpose**: Quick demonstration script with pre-configured settings for testing.

**Configuration**:
- Uses DFS (Depth-First Search) strategy
- Tests on `https://www.aeronore.com.pk/`
- Limited to 10 pages with depth 6
- Outputs to `demo_catalog.json`

**Use Case**: Quick testing and validation of the crawler on a known e-commerce site.

---

### 3. `auto/config.py` - Configuration Management

**Purpose**: Centralized configuration using dataclasses and environment variables.

**Key Classes**:

#### `TraversalStrategy` (Enum)
- `DFS`: Depth-First Search - explores deep paths first
- `BFS`: Breadth-First Search - explores level by level

#### `CrawlerConfig` (Dataclass)
Comprehensive configuration with defaults:

**Core Settings**:
- `base_url`: Starting URL (required)
- `traversal_strategy`: DFS or BFS (default: BFS)
- `max_depth`: Maximum crawl depth (default: 3)
- `max_pages`: Maximum pages to crawl (default: 100)

**Crawling Behavior**:
- `request_delay`: Delay between requests in seconds (default: 1.5)
- `max_concurrent_requests`: Concurrent request limit (default: 3)
- `headless`: Run browser in headless mode (default: True)
- `enable_javascript`: Enable JavaScript execution (default: True)

**URL Filtering**:
- `include_patterns`: Regex patterns for URLs to include
  - Default: `/product/`, `/p/`, `/item/`, `/shop/`, `/store/`, `/products/`
- `exclude_patterns`: Regex patterns for URLs to exclude
  - Default: `/cart`, `/checkout`, `/account`, `/login`, etc.
- `stay_within_domain`: Restrict crawling to base domain (default: True)
- `allowed_domains`: Set of allowed domains (auto-populated from base_url)

**LLM Configuration**:
- `ollama_host`: Ollama server URL (default: `http://localhost:11434`)
- `ollama_model`: Model name (default: `llama3.1:8b`)

**Output & State**:
- `output_file`: JSON output file path (default: `product_catalog.json`)
- `checkpoint_file`: Checkpoint file path (default: `crawler_checkpoint.json`)
- `enable_checkpointing`: Enable progress saving (default: True)

**Logging**:
- `log_level`: Logging level (default: INFO)
- `verbose`: Verbose logging mode (default: False)

**Special Features**:
- `__post_init__()`: Automatically sets allowed_domains from base_url
- `from_dict()`: Create config from dictionary
- `to_dict()`: Export config to dictionary

---

### 4. `auto/crawler.py` - Main Crawler Logic

**Purpose**: Core crawling engine that orchestrates page traversal, product detection, and data extraction.

**Class: `ProductCrawler`**

#### Initialization
```python
def __init__(self, config: CrawlerConfig)
```

**State Management**:
- `visited_urls`: Set of crawled URLs (prevents duplicates)
- `product_urls`: Set of URLs identified as product pages
- `products`: List of extracted product data
- `stats`: Dictionary tracking crawl statistics
- `calibration_buffer`: Buffer for products during image filter calibration

**Components**:
- `extractor`: ProductExtractor instance
- `llm`: OllamaLLM client
- `detector`: LLMProductDetector for page classification
- `image_filter`: DynamicImageFilter for smart image filtering

#### Main Methods

##### `async def crawl() -> List[Dict[str, Any]]`
Main entry point that:
1. Displays crawl configuration
2. Loads checkpoint if available
3. Executes traversal (DFS or BFS)
4. Flushes calibration buffer
5. Closes resources and prints statistics

##### `async def _crawl_dfs()`
Depth-First Search implementation:
- Uses a **stack** (LIFO - Last In, First Out)
- Pops URLs from stack and processes them
- Adds new links in **reversed order** to maintain depth-first behavior
- Shows progress bar with Rich library
- Saves checkpoint every 10 pages

**Flow**:
```
1. Start with base_url at depth 0
2. Pop URL from stack
3. Crawl page and extract links
4. If product found, extract data
5. Filter and add new links to stack (reversed)
6. Continue until stack empty or max_pages reached
```

##### `async def _crawl_bfs()`
Breadth-First Search implementation:
- Uses a **queue** (FIFO - First In, First Out)
- Processes URLs level by level
- Explores all pages at depth N before moving to depth N+1

**Flow**:
```
1. Start with base_url at depth 0
2. Dequeue URL from queue
3. Crawl page and extract links
4. If product found, extract data
5. Filter and add new links to queue
6. Continue until queue empty or max_pages reached
```

**When to use BFS vs DFS**:
- **BFS**: Better for finding products quickly across the site (explores broadly)
- **DFS**: Better for deep category exploration (follows paths to end)

##### `async def _crawl_page(url: str) -> tuple[List[str], Optional[Dict]]`
Crawls a single page and returns:
- List of discovered links
- Extracted product data (if product page)

**Process**:
1. Uses **Crawl4AI** with Playwright backend
2. Configures browser (headless, wait for images)
3. Extracts HTML and markdown content
4. Extracts all links from HTML
5. Checks if page is a product page (URL pattern or LLM detection)
6. If product page, extracts product data
7. Returns links and product data

**Browser Configuration**:
- `CacheMode.BYPASS`: Always fetch fresh content
- `wait_for_images=True`: Wait for lazy-loaded images
- `remove_overlay_elements=True`: Remove popups/modals

##### `async def _is_product_page_llm(content: str, url: str) -> bool`
Uses LLM to determine if a page contains product information.

**Process**:
1. Truncates content to 4000 characters (for efficiency)
2. Sends to LLM with system prompt
3. LLM analyzes content for product indicators:
   - Product name
   - Price information
   - Description
   - Images
   - Buy/add-to-cart buttons
4. Returns True if LLM identifies as product page

##### `def _filter_links(base_url: str, links: List[str]) -> List[str]`
Filters discovered links based on:
- Already visited URLs
- Domain restrictions
- Include/exclude patterns
- URL validity

**Limitation**: Returns maximum 20 links per page to prevent explosion

##### `async def _process_product(product: Dict, url: str)`
Handles product data processing with image filter calibration:

**Calibration Process**:
1. First 5 products are buffered for calibration
2. Image filter learns from these products:
   - Identifies common images (logos, icons)
   - Determines size thresholds
3. After calibration, filters are applied to all subsequent products
4. Buffered products are processed and added to results

**Why Calibration?**
- Different e-commerce sites have different image patterns
- Calibration adapts the filter to each site's characteristics
- Prevents filtering out valid product images

##### Checkpointing Methods
- `_save_checkpoint()`: Saves crawl state to JSON file
- `_load_from_checkpoint()`: Restores crawl state from file

**Checkpoint Data**:
- Visited URLs
- Product URLs
- Extracted products
- Statistics

**Benefits**:
- Resume interrupted crawls
- No data loss on crashes
- Can pause and continue later

---

### 5. `auto/extractor.py` - Product Extraction

**Purpose**: Orchestrates product data extraction from HTML content.

**Class: `ProductExtractor`**

#### Initialization
- Creates OllamaLLM client
- Initializes LLMProductExtractor

#### Main Method: `async def extract(...)`

**Process**:
1. **HTML Image Extraction**: Uses `extract_images_from_html()` to find images in DOM
2. **LLM Extraction**: Sends markdown/HTML content to LLM for structured extraction
3. **Image Merging**: Combines HTML-extracted and LLM-extracted images
4. **Image Validation**: Validates image URLs and filters invalid ones
5. **Dynamic Filtering**: Applies calibrated image filter (if available)
6. **Limiting**: Keeps maximum 10 images per product

**Why Hybrid Approach?**
- HTML extraction: Fast, finds images in DOM
- LLM extraction: Intelligent, understands context
- Combining both: Maximum coverage

---

### 6. `auto/llm_integration.py` - LLM Integration

**Purpose**: Interfaces with Ollama for intelligent product detection and extraction.

#### Classes

##### `ProductSchema` (Pydantic Model)
Defines the structure of extracted product data:
- `name`: Product name/title
- `price_regular`: Regular price
- `price_sale`: Sale price (if available)
- `currency`: Currency code (USD, PKR, etc.)
- `description`: Product description
- `images`: List of image URLs
- `variants`: Product variants (color, size, etc.)
- `category`: Product category
- `in_stock`: Stock availability
- `brand`: Brand name
- `sku`: Stock keeping unit

##### `OllamaLLM`
Client for communicating with Ollama API.

**Methods**:
- `__init__(host, model)`: Initialize with Ollama server URL and model name
- `async generate(prompt, system_prompt)`: Generate text response
  - Uses low temperature (0.1) for consistent extraction
  - 120-second timeout for large models
- `async close()`: Close HTTP client

##### `LLMProductDetector`
Uses LLM to classify pages as product pages or not.

**Method**: `async is_product_page(content, url)`
- Analyzes page content
- Returns True if page contains product information
- Uses truncated content (4000 chars) for efficiency

##### `LLMProductExtractor`
Extracts structured product data from page content.

**Method**: `async extract_product(content, url)`

**Process**:
1. Creates extraction prompt with:
   - Page URL
   - Truncated content (6000 chars)
   - JSON schema instructions
2. Sends to LLM with system prompt
3. Parses JSON response (handles malformed JSON)
4. Validates against ProductSchema
5. Cleans and structures data:
   - Validates image URLs
   - Filters placeholder/blank images
   - Structures price information
   - Organizes metadata

**JSON Parsing**:
- First tries direct JSON parsing
- If fails, uses regex to extract JSON from response
- Handles cases where LLM adds extra text

**Image URL Handling**:
- Preserves query parameters (important for CDN URLs)
- Only includes complete URLs (http:// or https://)
- Excludes relative URLs

---

### 7. `auto/image_utils.py` - Image Extraction & Validation

**Purpose**: Specialized utilities for extracting and validating product images from HTML.

#### Key Constants

**PRODUCT_IMAGE_SELECTORS**: CSS selectors for common product image containers:
- `.product-image img`
- `.product-gallery img`
- `.woocommerce-product-gallery img`
- `[itemprop="image"]`
- And many more...

**EXCLUDE_PATTERNS**: Regex patterns for non-product images:
- `logo`, `icon`, `banner`, `badge`
- `payment`, `social`, `placeholder`
- `loading`, `spinner`, `arrow`
- And more...

#### Main Functions

##### `extract_images_from_html(html_content, base_url) -> List[str]`
Multi-strategy image extraction:

1. **Selector-based Extraction**:
   - Tries all PRODUCT_IMAGE_SELECTORS
   - Extracts from `src`, `data-src`, `data-original`, `data-zoom-image`
   - Handles `srcset` attributes

2. **Meta Tag Extraction**:
   - Checks `og:image` (Open Graph)
   - Checks `twitter:image`

3. **Fallback Extraction**:
   - If < 3 images found, searches main content area
   - Uses semantic selectors: `main`, `[role="main"]`, `.product-content`

**Filtering**:
- Validates image URLs
- Excludes based on patterns (logo, icon, etc.)
- Deduplicates

##### `normalize_image_url(url, base_url) -> str`
Normalizes image URLs:
- Converts relative URLs to absolute
- Handles protocol-relative URLs (`//example.com/image.jpg`)
- Special handling for Shopify CDN

##### `is_valid_image_url(url) -> bool`
Validates if URL points to an image:
- Checks for image extensions (`.jpg`, `.jpeg`, `.png`, `.webp`, `.gif`, `.svg`)
- Recognizes CDN domains (Cloudinary, Shopify, AWS, etc.)

##### `should_exclude_image(url, alt_text, css_classes) -> bool`
Checks if image should be excluded based on:
- URL patterns
- Alt text
- CSS classes

##### `async validate_image_url_accessibility(url) -> bool`
Checks if image URL is accessible:
- Sends HEAD request
- Returns True if status 200

##### `async filter_and_validate_images(image_urls, validate_accessibility) -> List[str]`
Comprehensive image filtering:
1. Validates URL format
2. Optionally checks accessibility
3. Deduplicates

##### `async get_image_dimensions(url) -> Tuple[Optional[int], Optional[int]]`
Fetches image and determines dimensions:
- Streams image data (max 5MB)
- Uses PIL (Pillow) to read dimensions
- Returns (width, height) tuple

**Use Case**: Used by DynamicImageFilter to determine size thresholds

---

### 8. `auto/dynamic_filter.py` - Smart Image Filtering

**Purpose**: Dynamically filters images based on learned patterns from the crawled site.

**Class: `DynamicImageFilter`**

#### How It Works

**Calibration Phase** (First 5 products):
1. Collects image URLs from multiple products
2. Analyzes patterns:
   - **Common Images**: Images appearing in multiple products are likely site assets (logos, icons)
   - **Size Analysis**: Samples image dimensions to determine typical product image size
3. Sets thresholds:
   - `common_images`: Set of URLs to always exclude
   - `min_width`/`min_height`: Minimum size thresholds (25% of median)

**Filtering Phase** (After calibration):
- Excludes common images
- Excludes images smaller than thresholds
- Allows variations but filters tiny icons (16x16, 32x32, etc.)

#### Methods

##### `add_calibration_data(image_urls)`
Adds product images to calibration buffer.

##### `async calibrate()`
Performs calibration:
1. Counts image occurrences across products
2. Identifies common images (appearing in ≥2 products)
3. Samples unique images to determine size statistics
4. Calculates median width/height
5. Sets minimum thresholds (25% of median, min 50x50)

**Example**:
- If product images are typically 800x800
- Threshold becomes 200x200 (25% of 800)
- Filters out 16x16 icons, 32x32 badges, etc.

##### `async should_keep(url) -> bool`
Determines if image should be kept:
- Returns True if not calibrated (pass-through)
- Returns False if image is in common_images set
- Returns False if image is smaller than thresholds
- Returns True otherwise

**Benefits**:
- Adapts to each site's characteristics
- No hardcoded rules
- Learns from actual data

---

### 9. `auto/utils.py` - Helper Functions

**Purpose**: General utility functions for URL handling, logging, and file operations.

#### Key Functions

##### `setup_logging(log_level, verbose) -> Logger`
Configures Python logging:
- Sets log level
- Configures format (includes file/line in verbose mode)
- Returns configured logger

##### `normalize_url(url, base_url) -> str`
Normalizes URLs:
- Converts relative to absolute
- Lowercases domain
- Removes trailing slashes
- Removes fragments

##### `is_valid_url(url) -> bool`
Validates URL format (has scheme and netloc).

##### `is_same_domain(url, allowed_domains) -> bool`
Checks if URL belongs to allowed domains.

##### `matches_patterns(url, patterns) -> bool`
Checks if URL matches any regex pattern.

##### `should_crawl_url(url, base_url, allowed_domains, include_patterns, exclude_patterns, visited) -> bool`
Comprehensive URL filtering logic:
1. Normalizes URL
2. Checks if already visited
3. Validates URL format
4. Checks domain restrictions
5. Applies exclude patterns
6. Applies include patterns (if any)

##### `is_product_page_url(url, product_patterns) -> bool`
Heuristic check for product pages:
- Checks URL against common product patterns
- Patterns: `/product/`, `/p/`, `/item/`, `/dp/`, `/products/`, etc.

##### `extract_links_from_html(html, base_url) -> List[str]`
Extracts all links from HTML:
- Uses BeautifulSoup to parse
- Finds all `<a href="...">` tags
- Converts to absolute URLs
- Normalizes and validates

##### `save_checkpoint(data, checkpoint_file)`
Saves crawl state to JSON file with timestamp.

##### `load_checkpoint(checkpoint_file) -> Optional[dict]`
Loads crawl state from JSON file.

##### `save_catalog(products, output_file, base_url)`
Saves extracted products to JSON file:
```json
{
  "store_url": "...",
  "crawled_at": "2024-01-01T12:00:00",
  "total_products": 10,
  "products": [...]
}
```

---

## Frontend Application

### Overview

The frontend is a **Next.js 16** application using:
- **App Router** (Next.js 13+ routing)
- **TypeScript**
- **Tailwind CSS** for styling
- **Radix UI** components
- **React 19**

### Structure

#### `app/` Directory
Next.js App Router structure:

- **`layout.tsx`**: Root layout with metadata and analytics
- **`dashboard/`**: Protected dashboard area
  - `page.tsx`: Main dashboard with KPIs
  - `inbox/`: Conversation management
  - `leads/`: Lead management
  - `connectors/`: Integration management
  - `knowledge/`: Knowledge base
  - `smarttune/`: AI tuning
  - `scraper/`: Scraper interface (in Implementation/Frontend)
  - `settings/`: Settings page
  - `notifications/`: Notifications

- **`auth/`**: Authentication pages
- **`onboarding/`**: User onboarding flow

#### `components/` Directory
Reusable React components:
- UI components (buttons, cards, dialogs, etc.)
- Feature components (inbox, leads, connectors, etc.)
- Layout components (sidebar, topbar)

### Key Technologies

- **Next.js 16**: React framework with App Router
- **Radix UI**: Accessible component primitives
- **Tailwind CSS**: Utility-first CSS
- **Lucide React**: Icon library
- **Recharts**: Charting library
- **Zod**: Schema validation
- **React Hook Form**: Form management

---

## Crawler System - Deep Dive

### Architecture Overview

```
┌─────────────────────────────────────────────────────────┐
│                    User/CLI Input                       │
│              (URL, strategy, max_pages, etc.)            │
└────────────────────┬────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────┐
│                  CrawlerConfig                          │
│         (Configuration & Settings)                      │
└────────────────────┬────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────┐
│                 ProductCrawler                          │
│  ┌──────────────────────────────────────────────────┐  │
│  │  Traversal Strategy (BFS/DFS)                    │  │
│  └──────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────┐  │
│  │  Page Crawling (Crawl4AI + Playwright)           │  │
│  └──────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────┐  │
│  │  Product Detection (URL Pattern + LLM)           │  │
│  └──────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────┐  │
│  │  Product Extraction (LLM + HTML Parsing)         │  │
│  └──────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────┐  │
│  │  Image Filtering (Dynamic Filter)                 │  │
│  └──────────────────────────────────────────────────┘  │
└────────────────────┬────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────┐
│              ProductExtractor                           │
│  ┌──────────────────┐  ┌────────────────────────────┐  │
│  │  HTML Parser    │  │  LLM Extractor            │  │
│  │  (BeautifulSoup)│  │  (Ollama)                 │  │
│  └──────────────────┘  └────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────┐  │
│  │  Image Utils (Extraction & Validation)           │  │
│  └──────────────────────────────────────────────────┘  │
└────────────────────┬────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────┐
│              Output (JSON Catalog)                      │
└─────────────────────────────────────────────────────────┘
```

### Crawling Flow

#### 1. Initialization Phase
```
1. Parse configuration (CLI args or programmatic)
2. Validate Ollama connection
3. Check model availability
4. Initialize ProductCrawler with config
5. Load checkpoint (if exists)
```

#### 2. Traversal Phase
```
For each URL in queue/stack:
  1. Check if already visited or exceeds max_depth
  2. Mark as visited
  3. Crawl page (Crawl4AI)
     - Fetch HTML
     - Execute JavaScript (if enabled)
     - Wait for images
     - Extract links
  4. Determine if product page
     - Check URL patterns
     - OR use LLM detection
  5. If product page:
     - Extract product data
     - Process images
     - Add to products list
  6. Filter discovered links
  7. Add valid links to queue/stack
  8. Save checkpoint (every 10 pages)
  9. Sleep (request_delay)
```

#### 3. Extraction Phase (Product Page)
```
1. Extract images from HTML (CSS selectors)
2. Send content to LLM for extraction
3. LLM returns structured JSON:
   {
     "name": "...",
     "price_regular": "...",
     "images": [...],
     ...
   }
4. Merge HTML and LLM images
5. Validate image URLs
6. Apply dynamic filter (if calibrated)
7. Limit to 10 images
8. Return product data
```

#### 4. Image Filtering Phase
```
Calibration (First 5 products):
  1. Collect all images
  2. Identify common images (appearing in multiple products)
  3. Sample image dimensions
  4. Calculate size thresholds

Filtering (After calibration):
  1. Exclude common images
  2. Exclude images smaller than thresholds
  3. Keep remaining images
```

#### 5. Completion Phase
```
1. Flush calibration buffer
2. Close resources (LLM client, extractor)
3. Save final catalog
4. Print statistics
5. Return products list
```

### Key Design Decisions

#### 1. Why BFS by Default?
- BFS explores broadly first
- Better for finding products across categories
- More predictable crawl pattern

#### 2. Why LLM for Detection?
- URL patterns can miss products
- LLM understands page content
- More accurate than heuristics alone

#### 3. Why Hybrid Image Extraction?
- HTML parsing: Fast, finds images in DOM
- LLM extraction: Understands context, finds relevant images
- Combining: Maximum coverage

#### 4. Why Dynamic Image Filtering?
- Different sites have different patterns
- Hardcoded rules don't work for all sites
- Learning adapts to each site

#### 5. Why Checkpointing?
- Long crawls can be interrupted
- Prevents data loss
- Allows resuming

### Performance Considerations

1. **Request Delays**: Default 1.5s prevents overwhelming servers
2. **Link Limiting**: Max 20 links per page prevents explosion
3. **Content Truncation**: LLM receives truncated content (4000-6000 chars)
4. **Image Limiting**: Max 10 images per product
5. **Concurrent Requests**: Configurable (default: 3)
6. **Checkpoint Frequency**: Every 10 pages (balance between safety and performance)

### Error Handling

- **Network Errors**: Logged, page skipped
- **LLM Errors**: Logged, falls back to URL pattern detection
- **Extraction Errors**: Logged, product skipped
- **Invalid URLs**: Filtered out
- **Interruptions**: Checkpoint saved, can resume

---

## API Integration Points

### Current State

The scrapers module is currently **standalone** and runs via CLI. To integrate with the frontend, you'll need to create API endpoints.

### Suggested API Structure

#### 1. Crawler Management APIs

**POST `/api/scrapers/start`**
Start a new crawl job
```json
{
  "base_url": "https://example-store.com",
  "strategy": "bfs",
  "max_pages": 100,
  "max_depth": 3,
  "ollama_model": "llama3.1:8b"
}
```

**Response**:
```json
{
  "job_id": "uuid",
  "status": "running",
  "created_at": "2024-01-01T12:00:00"
}
```

**GET `/api/scrapers/jobs`**
List all crawl jobs
```json
{
  "jobs": [
    {
      "job_id": "uuid",
      "base_url": "...",
      "status": "completed",
      "products_found": 50,
      "created_at": "...",
      "completed_at": "..."
    }
  ]
}
```

**GET `/api/scrapers/jobs/:job_id`**
Get job status and progress
```json
{
  "job_id": "uuid",
  "status": "running",
  "progress": {
    "pages_crawled": 45,
    "products_found": 12,
    "total_pages": 100
  },
  "stats": {
    "pages_crawled": 45,
    "products_found": 12,
    "failed_extractions": 2
  }
}
```

**POST `/api/scrapers/jobs/:job_id/stop`**
Stop a running crawl job

**GET `/api/scrapers/jobs/:job_id/products`**
Get extracted products for a job
```json
{
  "products": [...],
  "total": 50,
  "page": 1,
  "per_page": 20
}
```

**GET `/api/scrapers/jobs/:job_id/catalog`**
Download full catalog as JSON

#### 2. Configuration APIs

**GET `/api/scrapers/config`**
Get default configuration

**POST `/api/scrapers/config`**
Update default configuration

#### 3. Ollama Management APIs

**GET `/api/scrapers/ollama/status`**
Check Ollama connection and available models
```json
{
  "connected": true,
  "host": "http://localhost:11434",
  "models": ["llama3.1:8b", "mistral:latest"]
}
```

**POST `/api/scrapers/ollama/test`**
Test Ollama connection with a specific model

---

## Future API Development

### Recommended Implementation Steps

#### Phase 1: Basic API Wrapper
1. Create FastAPI/Flask application
2. Wrap `ProductCrawler` in async task
3. Implement job queue (Celery or asyncio tasks)
4. Store jobs in database (SQLite/PostgreSQL)
5. Implement basic endpoints:
   - Start crawl
   - Get job status
   - Get products

#### Phase 2: Advanced Features
1. Real-time progress updates (WebSockets)
2. Job scheduling
3. Multiple concurrent crawls
4. Crawl history and analytics
5. Export formats (CSV, Excel, JSON)

#### Phase 3: Integration
1. Connect to frontend
2. Add authentication/authorization
3. User-specific crawl jobs
4. Integration with knowledge base
5. Product data enrichment

### Database Schema Suggestions

```sql
-- Crawl Jobs
CREATE TABLE crawl_jobs (
    id UUID PRIMARY KEY,
    user_id UUID,
    base_url TEXT NOT NULL,
    config JSONB,
    status TEXT, -- 'pending', 'running', 'completed', 'failed', 'stopped'
    created_at TIMESTAMP,
    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    stats JSONB,
    error_message TEXT
);

-- Products
CREATE TABLE products (
    id UUID PRIMARY KEY,
    job_id UUID REFERENCES crawl_jobs(id),
    url TEXT,
    data JSONB,
    extracted_at TIMESTAMP
);

-- Checkpoints
CREATE TABLE checkpoints (
    job_id UUID PRIMARY KEY REFERENCES crawl_jobs(id),
    data JSONB,
    updated_at TIMESTAMP
);
```

### Example FastAPI Implementation

```python
from fastapi import FastAPI, BackgroundTasks
from pydantic import BaseModel
import uuid
from typing import Optional
from scrapers.auto.config import CrawlerConfig, TraversalStrategy
from scrapers.auto.crawler import ProductCrawler

app = FastAPI()

# In-memory job storage (use database in production)
jobs = {}

class CrawlRequest(BaseModel):
    base_url: str
    strategy: str = "bfs"
    max_pages: int = 100
    max_depth: int = 3
    ollama_model: str = "llama3.1:8b"

@app.post("/api/scrapers/start")
async def start_crawl(request: CrawlRequest, background_tasks: BackgroundTasks):
    job_id = str(uuid.uuid4())
    
    config = CrawlerConfig(
        base_url=request.base_url,
        traversal_strategy=TraversalStrategy(request.strategy),
        max_pages=request.max_pages,
        max_depth=request.max_depth,
        ollama_model=request.ollama_model
    )
    
    jobs[job_id] = {
        "job_id": job_id,
        "status": "running",
        "config": config,
        "products": []
    }
    
    # Run crawl in background
    background_tasks.add_task(run_crawl, job_id, config)
    
    return {"job_id": job_id, "status": "running"}

async def run_crawl(job_id: str, config: CrawlerConfig):
    try:
        crawler = ProductCrawler(config)
        products = await crawler.crawl()
        
        jobs[job_id]["products"] = products
        jobs[job_id]["status"] = "completed"
    except Exception as e:
        jobs[job_id]["status"] = "failed"
        jobs[job_id]["error"] = str(e)

@app.get("/api/scrapers/jobs/{job_id}")
async def get_job(job_id: str):
    if job_id not in jobs:
        return {"error": "Job not found"}
    return jobs[job_id]
```

---

## Conclusion

The sAIgent scrapers module is a sophisticated web crawling system that combines:
- **Intelligent traversal** (BFS/DFS)
- **LLM-powered detection** (Ollama)
- **Hybrid extraction** (HTML + LLM)
- **Smart image filtering** (Dynamic calibration)
- **Robust error handling** (Checkpointing, retries)

The frontend provides a modern dashboard interface for managing the platform, and with the suggested API endpoints, you can integrate the crawler into the full-stack application.

For further development, focus on:
1. Creating REST API endpoints
2. Implementing job queue system
3. Adding real-time progress updates
4. Integrating with database
5. Connecting frontend to backend APIs

