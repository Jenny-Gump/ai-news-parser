import asyncio
from playwright.async_api import async_playwright

async def check_site(url, name):
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        
        try:
            print(f"\n{'='*60}")
            print(f"Checking: {name}")
            print(f"URL: {url}")
            print('='*60)
            
            await page.goto(url, timeout=15000)
            await page.wait_for_timeout(2000)  # Wait for JS
            
            # Common selectors to check
            selectors_to_check = {
                # AI Business patterns
                '.post-item': 'AI Business post item',
                '.article-item': 'Article item',
                '.news-card': 'News card',
                '.entry': 'Entry',
                '.blog-item': 'Blog item',
                
                # Common patterns
                'article': 'Article tag',
                'main article': 'Article in main',
                '.post': 'Post class',
                'div[class*="article"]': 'Div with article class',
                'div[class*="post"]': 'Div with post class',
                'div[class*="news"]': 'Div with news class',
                'div[class*="story"]': 'Div with story class',
                
                # List patterns
                '.list-item': 'List item',
                '.content-item': 'Content item',
                '.feed-item': 'Feed item',
                
                # Grid patterns
                '.grid-item': 'Grid item',
                '.card': 'Card',
                '.tile': 'Tile'
            }
            
            found_selectors = []
            
            for selector, description in selectors_to_check.items():
                count = await page.locator(selector).count()
                if count > 0:
                    found_selectors.append(f"  ✓ {selector} - {count} items ({description})")
                    
                    # Check first item structure
                    if count > 0:
                        first_item = page.locator(selector).first
                        
                        # Check for links
                        links = await first_item.locator('a').count()
                        if links > 0:
                            first_link = await first_item.locator('a').first.get_attribute('href')
                            print(f"    → First link: {first_link[:50]}...")
                        
                        # Check for titles
                        for title_sel in ['h1', 'h2', 'h3', 'h4', '.title', '.headline']:
                            title_count = await first_item.locator(title_sel).count()
                            if title_count > 0:
                                title_text = await first_item.locator(title_sel).first.text_content()
                                if title_text and title_text.strip():
                                    print(f"    → Title ({title_sel}): {title_text.strip()[:50]}...")
                                    break
            
            if found_selectors:
                print("\nFound selectors:")
                for s in found_selectors:
                    print(s)
            else:
                print("\n❌ No common selectors found!")
                
                # Try to find any links
                all_links = await page.locator('a').all()
                print(f"\nTotal links on page: {len(all_links)}")
                
                # Check page structure
                print("\nPage structure hints:")
                for tag in ['main', 'section', 'div']:
                    count = await page.locator(tag).count()
                    if count > 0:
                        print(f"  - {tag}: {count} elements")
                
        except Exception as e:
            print(f"❌ Error: {e}")
        finally:
            await browser.close()

async def main():
    sites_to_check = [
        ('https://aibusiness.com/', 'AI Business'),
        ('https://www.academia.edu/', 'Academia.edu'),
        ('https://ambient.ai/blog/', 'Ambient AI Blog'),
        ('https://www.analyticsvidhya.com/blog/', 'Analytics Vidhya'),
        ('https://aleph-alpha.com/blog/', 'Aleph Alpha Blog')
    ]
    
    for url, name in sites_to_check:
        await check_site(url, name)
        await asyncio.sleep(1)  # Be nice to servers

asyncio.run(main())