import asyncio
from playwright.async_api import async_playwright
import re

async def analyze_site(url, name):
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        
        try:
            print(f"\n{'='*60}")
            print(f"Analyzing: {name}")
            print(f"URL: {url}")
            print('='*60)
            
            # Set realistic headers
            await page.set_extra_http_headers({
                'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
                'Accept-Language': 'en-US,en;q=0.9'
            })
            
            await page.goto(url, timeout=30000, wait_until='networkidle')
            await page.wait_for_timeout(3000)
            
            # Get all text content
            all_text = await page.evaluate('() => document.body.innerText')
            
            # Look for AI/ML related content
            ai_keywords = ['AI', 'artificial intelligence', 'machine learning', 'deep learning', 
                          'neural', 'GPT', 'LLM', 'model', 'algorithm', 'data science']
            
            found_ai_content = False
            for keyword in ai_keywords:
                if keyword.lower() in all_text.lower():
                    found_ai_content = True
                    break
            
            print(f"AI-related content found: {'Yes' if found_ai_content else 'No'}")
            
            # Look for date patterns
            date_patterns = [
                r'\d{4}-\d{2}-\d{2}',
                r'\d{1,2}/\d{1,2}/\d{4}',
                r'(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{1,2},?\s+\d{4}',
                r'\d+\s+(hours?|days?|weeks?)\s+ago'
            ]
            
            dates_found = []
            for pattern in date_patterns:
                matches = re.findall(pattern, all_text, re.IGNORECASE)
                dates_found.extend(matches[:3])
            
            if dates_found:
                print(f"Date patterns found: {dates_found[:5]}")
            
            # Try different container strategies
            strategies = [
                # Strategy 1: Look for semantic HTML5
                {
                    'name': 'Semantic HTML5',
                    'container': 'article, section[role="main"] > *, main > article',
                    'title': 'h1, h2, header h1, header h2',
                    'link': 'a[href]'
                },
                # Strategy 2: Look for cards/tiles
                {
                    'name': 'Card-based layout',
                    'container': '[class*="card"], [class*="tile"], [class*="item"], [class*="post"]',
                    'title': 'h1, h2, h3, h4, [class*="title"], [class*="heading"]',
                    'link': 'a[href]'
                },
                # Strategy 3: List items
                {
                    'name': 'List-based layout',
                    'container': 'li:has(a), ul > li, ol > li, [role="listitem"]',
                    'title': 'a, h1, h2, h3, h4',
                    'link': 'a[href]'
                },
                # Strategy 4: Divs with specific patterns
                {
                    'name': 'Div-based layout',
                    'container': 'div:has(h2):has(a), div:has(h3):has(a)',
                    'title': 'h2, h3, h4',
                    'link': 'a[href]'
                }
            ]
            
            best_strategy = None
            best_count = 0
            
            for strategy in strategies:
                count = await page.locator(strategy['container']).count()
                if count > 0:
                    print(f"\n{strategy['name']}: Found {count} containers")
                    
                    # Check if containers have both title and link
                    valid_containers = 0
                    for i in range(min(3, count)):
                        container = page.locator(strategy['container']).nth(i)
                        has_title = await container.locator(strategy['title']).count() > 0
                        has_link = await container.locator(strategy['link']).count() > 0
                        
                        if has_title and has_link:
                            valid_containers += 1
                            
                            # Get sample content
                            try:
                                title_text = await container.locator(strategy['title']).first.text_content()
                                link_href = await container.locator(strategy['link']).first.get_attribute('href')
                                print(f"  Sample {i+1}: {title_text[:50] if title_text else 'No title'}...")
                                print(f"  Link: {link_href[:50] if link_href else 'No link'}...")
                            except:
                                pass
                    
                    print(f"  Valid containers (with title & link): {valid_containers}")
                    
                    if valid_containers > best_count:
                        best_count = valid_containers
                        best_strategy = strategy
            
            if best_strategy:
                print(f"\n✅ Best strategy: {best_strategy['name']}")
                print(f"Recommended selectors:")
                print(f'  "container": "{best_strategy["container"]}"')
                print(f'  "title": "{best_strategy["title"]}"')
                print(f'  "link": "{best_strategy["link"]}"')
            else:
                print("\n❌ No suitable content structure found")
                print("This might not be a news/blog site or uses heavy JavaScript")
            
        except Exception as e:
            print(f"❌ Error: {e}")
        finally:
            await browser.close()

async def main():
    sites_to_check = [
        ('https://www.academia.edu/', 'Academia.edu'),
        ('https://aibusiness.com/', 'AI Business'),
        ('https://ambient.ai/blog/', 'Ambient AI Blog'),
        ('https://aichief.com/news/', 'AI Chief News')
    ]
    
    for url, name in sites_to_check:
        await analyze_site(url, name)

asyncio.run(main())