from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from bs4 import BeautifulSoup
import time
import re
import os
import argparse
import sys
from urllib.parse import urljoin, urlparse
import html2text
import requests


def get_existing_urls(output_dir):
    """Get URLs from existing markdown files"""
    existing_urls = set()
    
    if not os.path.exists(output_dir):
        return existing_urls
    
    for filename in os.listdir(output_dir):
        if filename.endswith('.md'):
            filepath = os.path.join(output_dir, filename)
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    content = f.read()
                    # Extract URL from the **Source URL:** line
                    match = re.search(r'\*\*Source URL:\*\* (.+)', content)
                    if match:
                        existing_urls.add(match.group(1).strip())
            except:
                continue
    
    return existing_urls

def filter_new_urls(post_links, existing_urls):
    """Filter out URLs that already exist"""
    if not existing_urls:
        return post_links
    
    new_links = []
    for url in post_links:
        if url not in existing_urls:
            new_links.append(url)
    
    skipped = len(post_links) - len(new_links)
    if skipped > 0:
        print(f"♻️  Skipping {skipped} posts that already exist")
    
    return new_links


def setup_driver(headless=False):
    """Setup Chrome driver with options"""
    chrome_options = Options()
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    
    if headless:
        chrome_options.add_argument("--headless")
        print("🔇 Running in headless mode")
    
    driver = webdriver.Chrome(options=chrome_options)
    return driver

def sanitize_filename(title):
    """Convert title to valid filename"""
    # Remove HTML tags if any
    title = re.sub('<.*?>', '', title)
    # Replace invalid characters
    title = re.sub(r'[<>:"/\\|?*]', '', title)
    # Replace spaces and multiple spaces with single dash
    title = re.sub(r'\s+', '-', title.strip())
    # Remove multiple dashes
    title = re.sub(r'-+', '-', title)
    # Limit length
    title = title[:100]
    # Remove trailing dash
    title = title.rstrip('-')
    
    return title if title else "untitled-post"

def get_domain_from_url(url):
    """Extract domain from URL"""
    try:
        parsed = urlparse(url)
        return parsed.netloc.lower().strip()
    except:
        return ""

def normalize_domain(domain):
    """Normalize domain by removing www and common prefixes"""
    if not domain:
        return ""
    domain = domain.lower().strip()
    if domain.startswith('www.'):
        domain = domain[4:]
    return domain

def is_same_domain_strict(url, target_url):
    """STRICT domain checking with debug output"""
    try:
        url_domain = normalize_domain(get_domain_from_url(url))
        target_domain = normalize_domain(get_domain_from_url(target_url))
        
        is_same = url_domain == target_domain
        
        # Debug output for first few checks
        if not hasattr(is_same_domain_strict, 'debug_count'):
            is_same_domain_strict.debug_count = 0
        
        if is_same_domain_strict.debug_count < 5:
            print(f"   🔍 Domain check: '{url_domain}' == '{target_domain}' ? {is_same}")
            is_same_domain_strict.debug_count += 1
        
        return is_same
    except Exception as e:
        print(f"   ❌ Domain check error: {e}")
        return False

def is_valid_internal_url(url, target_url):
    """Check if URL is valid and from target domain"""
    
    # FIRST: Domain check - this is the most important
    if not is_same_domain_strict(url, target_url):
        return False, "external_domain"
    
    # Parse URL
    try:
        parsed = urlparse(url)
        path = parsed.path.lower()
    except:
        return False, "invalid_url"
    
    # Skip image files
    image_extensions = ['.jpg', '.jpeg', '.png', '.gif', '.webp', '.svg', '.bmp', '.ico']
    if any(path.endswith(ext) for ext in image_extensions):
        return False, "image_file"
    
    # Skip other file types
    file_extensions = ['.pdf', '.doc', '.docx', '.zip', '.mp4', '.mp3', '.css', '.js', '.xml']
    if any(path.endswith(ext) for ext in file_extensions):
        return False, "other_file"
    
    # Skip wp-content uploads
    if '/wp-content/uploads/' in path:
        return False, "wp_upload"
    
    # Skip admin and system pages
    skip_paths = [
        '/wp-admin/', '/wp-login/', '/wp-json/', '/feed/', '/rss/',
        '/xmlrpc.php', '/wp-cron.php', '/robots.txt', '/sitemap'
    ]
    if any(skip_path in path for skip_path in skip_paths):
        return False, "system_page"
    
    # Skip homepage
    if path in ['/', '']:
        return False, "homepage"
    
    # Skip redirect URLs
    if 'url=' in parsed.query or 'redirect' in parsed.query.lower():
        return False, "redirect_url"
    
    return True, "valid"

def scroll_to_load_all_posts(driver, base_url, test_mode=False, max_scrolls=None):
    """Scroll through infinite scroll site to load all posts"""
    if test_mode:
        print("🧪 LIMITED MODE: Loading minimal posts...")
        actual_max_scrolls = 3  # Only 3 scrolls when max_posts is set
    else:
        print("📜 Starting to scroll and load all posts...")
        actual_max_scrolls = max_scrolls if max_scrolls is not None else 999999
    
    print(f"📜 Max scrolls set to: {actual_max_scrolls}")
    
    driver.get(base_url)
    time.sleep(3)
    
    last_height = driver.execute_script("return document.body.scrollHeight")
    posts_loaded = 0
    scroll_attempts = 0
    
    while scroll_attempts < actual_max_scrolls:
        print(f"📜 Scroll attempt {scroll_attempts + 1}/{actual_max_scrolls}")
        
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(2 if test_mode else 3)
        
        current_posts = len(driver.find_elements(By.CSS_SELECTOR, 
            "article, .post, .entry, .blog-post, .post-item, .hentry"))
        
        if current_posts > posts_loaded:
            print(f"📊 Loaded {current_posts} posts...")
            posts_loaded = current_posts
        
        new_height = driver.execute_script("return document.body.scrollHeight")
        
        if new_height == last_height:
            print("📜 Reached bottom of page")
            break
        
        last_height = new_height
        scroll_attempts += 1
    
    if scroll_attempts >= actual_max_scrolls:
        print(f"📜 FORCED STOP: Reached maximum scroll limit ({actual_max_scrolls})")
    
    print(f"✅ Finished loading. Total posts found: {posts_loaded}")
    return posts_loaded

def extract_post_links_strict(driver, target_url, max_links=None):
    """Extract post links with ULTRA STRICT filtering"""
    soup = BeautifulSoup(driver.page_source, 'html.parser')
    
    target_domain = normalize_domain(get_domain_from_url(target_url))
    print(f"🎯 Target domain: '{target_domain}'")
    print(f"🎯 Target URL: '{target_url}'")
    
    # Reset debug counter
    if hasattr(is_same_domain_strict, 'debug_count'):
        is_same_domain_strict.debug_count = 0
    
    valid_links = []
    filter_stats = {
        'external_domain': 0,
        'invalid_url': 0,
        'image_file': 0,
        'other_file': 0,
        'wp_upload': 0,
        'system_page': 0,
        'homepage': 0,
        'redirect_url': 0,
        'duplicate': 0,
        'valid': 0
    }
    
    # More targeted selectors - focus on post titles
    post_selectors = [
        '.entry-title a[href]',
        '.post-title a[href]',
        'h1.entry-title a[href]',
        'h2.entry-title a[href]',
        'h3.entry-title a[href]',
        'article h1 a[href]',
        'article h2 a[href]',
        'article h3 a[href]'
    ]
    
    print("🔍 Extracting links with ULTRA STRICT filtering...")
    
    all_found_links = []
    
    for selector in post_selectors:
        elements = soup.select(selector)
        print(f"   Selector '{selector}': found {len(elements)} elements")
        
        for element in elements:
            href = element.get('href')
            if not href:
                continue
                
            # Convert to absolute URL
            full_url = urljoin(driver.current_url, href)
            all_found_links.append(full_url)
            
            # Validate URL
            is_valid, reason = is_valid_internal_url(full_url, target_url)
            filter_stats[reason] += 1
            
            if is_valid:
                if full_url not in valid_links:
                    valid_links.append(full_url)
                    filter_stats['valid'] += 1
                else:
                    filter_stats['duplicate'] += 1
    
    # Print detailed filtering results
    print(f"\n📊 FILTERING RESULTS:")
    print(f"   🔗 Total links found: {len(all_found_links)}")
    print(f"   ✅ Valid internal links: {filter_stats['valid']}")
    print(f"   🚫 External domains: {filter_stats['external_domain']}")
    print(f"   🚫 Image files: {filter_stats['image_file']}")
    print(f"   🚫 Other files: {filter_stats['other_file']}")
    print(f"   🚫 WP uploads: {filter_stats['wp_upload']}")
    print(f"   🚫 System pages: {filter_stats['system_page']}")
    print(f"   🚫 Homepage: {filter_stats['homepage']}")
    print(f"   🚫 Redirect URLs: {filter_stats['redirect_url']}")
    print(f"   🚫 Duplicates: {filter_stats['duplicate']}")
    print(f"   🚫 Invalid URLs: {filter_stats['invalid_url']}")
    
    # Show first few valid links found
    if valid_links:
        print(f"\n✅ First few valid links found:")
        for i, link in enumerate(valid_links[:5], 1):
            print(f"   {i}. {link}")
    else:
        print(f"\n❌ NO VALID LINKS FOUND!")
        print(f"💡 First 10 links found on page (for debugging):")
        for i, link in enumerate(all_found_links[:10], 1):
            is_valid, reason = is_valid_internal_url(link, target_url)
            print(f"   {i}. {link} -> {reason}")
    
    # Limit if requested
    if max_links and len(valid_links) > max_links:
        valid_links = valid_links[:max_links]
        print(f"🔢 Limited to {len(valid_links)} links for processing")
    
    return valid_links

def clean_content(soup_content):
    """Remove unwanted elements from the content"""
    if not soup_content:
        return soup_content
    
    # Remove advertisement sections
    for ad in soup_content.find_all(['div', 'section', 'aside'], 
        string=re.compile(r'advertisement', re.I)):
        ad.decompose()
    
    for ad in soup_content.find_all(['div', 'section', 'aside'], 
        class_=re.compile(r'ad|advertisement|banner', re.I)):
        ad.decompose()
    
    # Remove privacy settings
    for privacy in soup_content.find_all(['div', 'section'], 
        string=re.compile(r'privacy\s+settings', re.I)):
        privacy.decompose()
    
    # Remove sharing sections
    for share in soup_content.find_all(['div', 'section'], 
        string=re.compile(r'share\s+this', re.I)):
        share.decompose()
    
    for share in soup_content.find_all(['div', 'section'], 
        class_=re.compile(r'share|sharing|social', re.I)):
        share.decompose()
    
    # Remove related posts sections
    for related in soup_content.find_all(['div', 'section'], 
        string=re.compile(r'related', re.I)):
        related.decompose()
    
    for related in soup_content.find_all(['div', 'section'], 
        class_=re.compile(r'related|similar', re.I)):
        related.decompose()
    
    # Remove specific WordPress sharing elements
    for share_elem in soup_content.find_all(['div', 'ul', 'li'], 
        class_=re.compile(r'sharedaddy|sharing|jetpack', re.I)):
        share_elem.decompose()
    
    # Remove email/print/social sharing links
    for link in soup_content.find_all('a', href=re.compile(r'mailto:|print|facebook|twitter|linkedin', re.I)):
        parent = link.find_parent(['div', 'ul', 'li'])
        if parent and any(keyword in parent.get('class', []) for keyword in ['share', 'social'] if parent.get('class')):
            parent.decompose()
        else:
            link.decompose()
    
    # Remove comments sections
    for comment_section in soup_content.find_all(['div', 'section'], 
        class_=re.compile(r'comment|reply', re.I)):
        comment_section.decompose()
    
    # Remove sidebar elements
    for sidebar in soup_content.find_all(['div', 'aside'], 
        class_=re.compile(r'sidebar|widget', re.I)):
        sidebar.decompose()
    
    # Remove navigation elements
    for nav in soup_content.find_all(['nav', 'div'], 
        class_=re.compile(r'nav|pagination|breadcrumb', re.I)):
        nav.decompose()
    
    return soup_content

def extract_post_content(driver, url, target_url):
    """Extract title and content from a single post with domain validation"""
    try:
        # ABSOLUTE FINAL CHECK - refuse to process external domains
        if not is_same_domain_strict(url, target_url):
            target_domain = normalize_domain(get_domain_from_url(target_url))
            url_domain = normalize_domain(get_domain_from_url(url))
            print(f"❌ DOMAIN MISMATCH BLOCKED: '{url_domain}' != '{target_domain}'")
            print(f"   URL: {url}")
            return None, None
            
        driver.get(url)
        time.sleep(2)
        
        soup = BeautifulSoup(driver.page_source, 'html.parser')
        
        # Extract title
        title = None
        title_selectors = [
            'h1.entry-title',
            'h1.post-title', 
            '.entry-title',
            '.post-title',
            'h1',
            'title'
        ]
        
        for selector in title_selectors:
            title_elem = soup.select_one(selector)
            if title_elem:
                title = title_elem.get_text().strip()
                break
        
        if not title:
            title = "Untitled Post"
        
        # Extract main content
        content = None
        content_selectors = [
            '.entry-content',
            '.post-content',
            '.content',
            'article .content',
            '.post-body',
            '.entry',
            'article'
        ]
        
        for selector in content_selectors:
            content_elem = soup.select_one(selector)
            if content_elem:
                content_elem = clean_content(content_elem)
                content = str(content_elem)
                break
        
        return title, content
        
    except Exception as e:
        print(f"❌ Error extracting content from {url}: {e}")
        return None, None

def html_to_markdown(html_content):
    """Convert HTML content to Markdown and clean up"""
    if not html_content:
        return ""
    
    h = html2text.HTML2Text()
    h.ignore_links = False
    h.ignore_images = False
    h.ignore_emphasis = False
    h.body_width = 0
    h.unicode_snob = True
    h.skip_internal_links = True
    
    markdown = h.handle(html_content)
    
    lines = markdown.split('\n')
    cleaned_lines = []
    skip_section = False
    
    for line in lines:
        line_lower = line.lower().strip()
        
        if 'advertisement' in line_lower:
            continue
        
        if 'privacy settings' in line_lower:
            continue
        
        if line_lower.startswith('### share this:') or 'share this:' in line_lower:
            skip_section = True
            continue
        
        if line_lower.startswith('### _related_') or line_lower.startswith('### related'):
            skip_section = True
            continue
        
        if line.startswith('# ') or line.startswith('## ') and not line.lower().startswith('### '):
            skip_section = False
        
        if any(keyword in line_lower for keyword in [
            'click to email', 'click to print', 'click to share', 
            'opens in new window', 'facebook', 'twitter', 'linkedin'
        ]):
            continue
        
        if skip_section:
            continue
        
        if line.strip() == '' and cleaned_lines and cleaned_lines[-1].strip() == '':
            continue
        
        cleaned_lines.append(line)
    
    cleaned_markdown = '\n'.join(cleaned_lines)
    cleaned_markdown = re.sub(r'\n\s*\n\s*\n', '\n\n', cleaned_markdown)
    
    return cleaned_markdown.strip()

def save_posts_as_markdown(base_url, output_dir="blog_posts", max_posts=None, 
                          max_scrolls=None, headless=False):
    """Main function to scrape and save posts"""
    
    test_mode = max_posts is not None
    target_domain = normalize_domain(get_domain_from_url(base_url))
    
    if test_mode:
        print(f"🧪 TEST MODE: Will save maximum {max_posts} posts from '{target_domain}'")
    else:
        print(f"🚀 FULL MODE: Will save all posts found from '{target_domain}'")
    
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
        print(f"📁 Created output directory: {output_dir}")
    
    # MINIMAL ADDITION: Check existing files
    existing_urls = get_existing_urls(output_dir)
    if existing_urls:
        print(f"♻️  Found {len(existing_urls)} existing posts to skip")
    
    driver = setup_driver(headless)
    
    try:
        # Step 1: Load posts (UNCHANGED)
        total_posts = scroll_to_load_all_posts(driver, base_url, test_mode, max_scrolls)
        
        # Step 2: Extract links with ULTRA STRICT filtering (UNCHANGED)
        post_links = extract_post_links_strict(driver, base_url, max_posts)
        
        if not post_links:
            print(f"❌ NO VALID INTERNAL LINKS FOUND from '{target_domain}'!")
            print("💡 This could mean:")
            print("   - The site structure is different than expected")
            print("   - The site doesn't have standard blog posts")
            print("   - All links are external (which is unusual)")
            return
        
        # MINIMAL ADDITION: Filter out existing URLs
        post_links = filter_new_urls(post_links, existing_urls)
        
        if not post_links:
            print(f"♻️  All posts already exist - nothing to do!")
            return
        
        # Step 3: Process each post with final validation (UNCHANGED)
        successful_saves = 0
        
        for i, post_url in enumerate(post_links, 1):
            mode_indicator = "🧪" if test_mode else "📝"
            print(f"\n{mode_indicator} Processing post {i}/{len(post_links)}")
            
            # Show URL and do final domain check
            url_domain = normalize_domain(get_domain_from_url(post_url))
            print(f"   URL: {post_url}")
            print(f"   Domain: '{url_domain}' (target: '{target_domain}')")
            
            if url_domain != target_domain:
                print(f"❌ FINAL DOMAIN CHECK FAILED - This should never happen!")
                print(f"   Skipping: {post_url}")
                continue
            
            title, content = extract_post_content(driver, post_url, base_url)
            
            if title and content:
                markdown_content = html_to_markdown(content)
                
                if markdown_content.strip():
                    filename = sanitize_filename(title) + ".md"
                    filepath = os.path.join(output_dir, filename)
                    
                    counter = 1
                    original_filepath = filepath
                    while os.path.exists(filepath):
                        name, ext = os.path.splitext(original_filepath)
                        filepath = f"{name}-{counter}{ext}"
                        counter += 1
                    
                    mode_note = " (TEST MODE)" if test_mode else ""
                    full_content = f"""# {title}

**Source URL:** {post_url}
**Domain:** {target_domain}
**Scraped on:** {time.strftime('%Y-%m-%d %H:%M:%S')}{mode_note}

---

{markdown_content}
"""
                    
                    try:
                        with open(filepath, 'w', encoding='utf-8') as f:
                            f.write(full_content)
                        
                        print(f"✅ Saved: {filename}")
                        successful_saves += 1
                        
                    except Exception as e:
                        print(f"❌ Error saving {filename}: {e}")
                else:
                    print(f"⚠️  Skipped (no content after cleaning): {title}")
            else:
                print(f"⚠️  Skipped (extraction failed)")
            
            time.sleep(1)
        
        # Final summary
        if test_mode:
            print(f"\n🧪 TEST COMPLETED! Successfully saved {successful_saves}/{len(post_links)} posts from '{target_domain}'")
        else:
            print(f"\n🎉 SCRAPING COMPLETED! Successfully saved {successful_saves}/{len(post_links)} posts from '{target_domain}'")
        
        print(f"📁 Files saved to: {output_dir}")
        
    except KeyboardInterrupt:
        print(f"\n⚠️  Scraping interrupted by user")
        print(f"✅ Successfully saved {successful_saves} posts before interruption")
    finally:
        driver.quit()

def main():
    parser = argparse.ArgumentParser(
        description="🚀 WordPress Blog Scraper v2.3 - STRICT domain filtering",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python scraper.py https://myblog.com --max-posts 2
  python scraper.py https://myblog.com --output my_backup
  python scraper.py https://myblog.com --headless

STRICT MODE: Only posts from the exact target domain will be processed.
External links are completely blocked at multiple checkpoints.
        """
    )
    
    parser.add_argument('url', help='Blog URL to scrape')
    parser.add_argument('--max-posts', '-p', type=int, help='Max posts to scrape (test mode)')
    parser.add_argument('--output', '-o', default='blog_posts', help='Output directory')
    parser.add_argument('--max-scrolls', '-s', type=int, help='Max scroll attempts')
    parser.add_argument('--headless', action='store_true', help='Headless mode')
    parser.add_argument('--version', '-v', action='version', version='WordPress Blog Scraper 2.3')
    
    args = parser.parse_args()
    
    url = args.url.strip()
    if not url:
        print("❌ Error: URL cannot be empty")
        sys.exit(1)
    
    if not url.startswith(('http://', 'https://')):
        url = 'https://' + url
        print(f"🔗 Auto-corrected URL to: {url}")
    
    target_domain = normalize_domain(get_domain_from_url(url))
    print("🚀 WordPress Blog Scraper v2.3 - ULTRA STRICT MODE")
    print("=" * 60)
    print(f"🌐 Target URL: {url}")
    print(f"🎯 Target Domain: '{target_domain}'")
    print(f"📁 Output Directory: {args.output}")
    
    if args.max_posts:
        print(f"🧪 Mode: TEST (max {args.max_posts} posts)")
    else:
        print(f"🚀 Mode: FULL (all posts)")
    
    if args.max_scrolls:
        print(f"📜 Max Scrolls: {args.max_scrolls}")
    
    if args.headless:
        print(f"🔇 Browser: Headless mode")
    
    print("🚫 ULTRA STRICT domain filtering - external links blocked at ALL levels")
    print("=" * 60)
    
    if not args.max_posts:
        try:
            confirm = input(f"\n⚠️  This will scrape ALL posts from '{target_domain}'. Continue? (y/N): ").strip().lower()
            if confirm != 'y':
                print("❌ Operation cancelled.")
                sys.exit(0)
        except KeyboardInterrupt:
            print("\n❌ Operation cancelled.")
            sys.exit(0)
    
    try:
        save_posts_as_markdown(
            base_url=url,
            output_dir=args.output,
            max_posts=args.max_posts,
            max_scrolls=args.max_scrolls,
            headless=args.headless
        )
    except Exception as e:
        print(f"❌ Fatal error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
