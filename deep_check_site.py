import asyncio
from playwright.async_api import async_playwright

async def deep_check_site(url, name):
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)  # Visible browser
        page = await browser.new_page()
        
        try:
            print(f"\n{'='*60}")
            print(f"Deep checking: {name}")
            print(f"URL: {url}")
            print('='*60)
            
            await page.goto(url, timeout=30000)
            await page.wait_for_timeout(3000)  # Wait for JS
            
            # Take screenshot
            await page.screenshot(path=f"{name.replace(' ', '_')}_screenshot.png")
            print(f"Screenshot saved: {name.replace(' ', '_')}_screenshot.png")
            
            # Get page content
            content = await page.content()
            
            # Save HTML for analysis
            with open(f"{name.replace(' ', '_')}_page.html", 'w') as f:
                f.write(content)
            print(f"HTML saved: {name.replace(' ', '_')}_page.html")
            
            # Try to find any article-like structures
            print("\nSearching for content patterns...")
            
            # Look for links with substantial text
            links = await page.locator('a').all()
            article_links = []
            
            for link in links[:50]:  # Check first 50 links
                try:
                    text = await link.text_content()
                    href = await link.get_attribute('href')
                    
                    if text and href and len(text.strip()) > 20:  # Substantial text
                        parent = link
                        # Check parent elements for article structure
                        for _ in range(3):  # Go up 3 levels
                            parent_tag = await parent.evaluate('el => el.parentElement?.tagName')
                            parent_class = await parent.evaluate('el => el.parentElement?.className')
                            
                            if parent_tag:
                                article_links.append({
                                    'text': text.strip()[:50],
                                    'href': href,
                                    'parent': f"{parent_tag}.{parent_class}"
                                })
                                break
                            
                            parent = await parent.evaluate('el => el.parentElement')
                except:
                    continue
            
            if article_links:
                print(f"\nFound {len(article_links)} potential article links:")
                for i, link in enumerate(article_links[:5]):
                    print(f"{i+1}. {link['text']}...")
                    print(f"   Parent: {link['parent']}")
                    print(f"   URL: {link['href'][:50]}...")
            
            # Wait for user to see the browser
            print("\nCheck the browser window for visual inspection...")
            await page.wait_for_timeout(5000)
            
        except Exception as e:
            print(f"❌ Error: {e}")
        finally:
            await browser.close()

async def main():
    sites_to_check = [
        ('https://www.academia.edu/', 'Academia.edu'),
        ('https://aibusiness.com/', 'AI Business')
    ]
    
    for url, name in sites_to_check:
        await deep_check_site(url, name)

asyncio.run(main())