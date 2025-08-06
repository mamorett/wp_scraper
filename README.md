# WordPress Blog Scraper

A Python script to scrape articles from a WordPress blog (or similarly structured websites) and save them as individual Markdown files. It uses Selenium to handle dynamic content loading, like infinite scroll, and BeautifulSoup for parsing HTML.

The script is designed to be robust, with strict domain filtering to prevent crawling external sites and intelligent content cleaning to produce clean, readable Markdown files.

## Features

- **Infinite Scroll Handling**: Automatically scrolls down the main blog page to load all posts.
- **Strict Domain Filtering**: Ensures that only links from the target domain are processed, preventing the scraper from wandering off-site.
- **Intelligent Content Cleaning**: Removes common clutter like ads, share buttons, related post sections, comments, and sidebars before converting to Markdown.
- **HTML to Markdown Conversion**: Converts the cleaned article HTML into well-formatted Markdown.
- **Individual File Output**: Saves each post as a separate `.md` file with a sanitized, readable filename.
- **Metadata Header**: Includes useful metadata (Source URL, Domain, Scrape Date) at the top of each Markdown file.
- **Headless Browsing**: Supports running in headless mode for server-based execution.
- **Test Mode**: Allows you to scrape a limited number of posts for testing purposes.
- **Resumable Scraping**: Checks the output directory and skips posts that have already been downloaded.

## Requirements

- **Python 3.7+**: The script is written in Python.
- **Python Packages**: All required Python packages are listed in the `requirements.txt` file. You can install them using `pip install -r requirements.txt`.

### A Note on Web Drivers (ChromeDriver)

This script uses the **Selenium** library to control a web browser.
- **Modern Selenium (version 4.6.0+):** If you install the dependencies using the provided `requirements.txt`, the latest version of Selenium will be installed. This version includes **Selenium Manager**, which automatically downloads and manages the necessary browser driver (e.g., ChromeDriver for Google Chrome) for you. You do not need to manually install anything else.
- **Older Setups:** If you are using an older version of Selenium, you may need to manually download ChromeDriver and ensure it is accessible in your system's PATH.

The script is configured to use Google Chrome, so you must have it installed on your system.

## Installation

1.  **Clone the repository:**
    ```bash
    git clone <repository-url>
    cd wp_scraper
    ```

2.  **Install Google Chrome:**
    - Make sure you have Google Chrome installed on your system.

3.  **Install the required Python packages:**
    - This will install `selenium` and other necessary libraries. If you have a modern version of `selenium` (4.6.0+), it will automatically manage the browser driver for you.
    ```bash
    pip install -r requirements.txt
    ```

## Usage

The script is run from the command line, with the target URL as the main argument.

---

### Basic Usage

**Scrape all posts from a blog:**

The script will ask for confirmation before starting a full scrape.

```bash
python scraper.py https://exampleblog.com
```

**Run in test mode (scrape the first 5 posts):**

This is useful for quickly testing if the scraper works on a target site without performing a full scrape.

```bash
python scraper.py https://exampleblog.com --max-posts 5
```

**Run in headless mode and specify an output directory:**

```bash
python scraper.py https://exampleblog.com --output my_articles --headless
```

### Command-line Options

| Argument | Short | Description | Default |
|---|---|---|---|
| `url` | | **(Required)** The full URL of the blog's main page. | |
| `--max-posts` | `-p` | Limits the number of posts to scrape (enables test mode). | `None` |
| `--output` | `-o` | The directory where Markdown files will be saved. | `blog_posts` |
| `--max-scrolls` | `-s` | The maximum number of times to scroll down the page. | `None` |
| `--headless` | | Runs the Chrome browser in headless mode (no GUI). | `False` |
| `--version` | `-v` | Shows the script version and exits. | |

## Output Example

The script will create a directory (e.g., `blog_posts/`) and save each article as a Markdown file. The filename is a sanitized version of the article's title.

**File: `blog_posts/my-first-awesome-post.md`**
```markdown
# My First Awesome Post

**Source URL:** https://exampleblog.com/my-first-awesome-post/
**Domain:** exampleblog.com
**Scraped on:** 2023-10-27 10:30:00

---

This is the main content of the blog post, converted to clean Markdown.

It will include headings, lists, links, and other formatting from the original article.
```

## Disclaimer

Please use this script responsibly. Always respect the website's `robots.txt` and terms of service. Web scraping can place a significant load on a website's servers, so avoid running it excessively or for malicious purposes. The author is not responsible for any misuse of this script.
