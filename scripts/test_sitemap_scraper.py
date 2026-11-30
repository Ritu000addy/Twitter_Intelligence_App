from backend.collectors.sitemap_scraper import extract_sitemap_urls

sitemap_url = "https://www.djangoproject.com/sitemap.xml"

urls = extract_sitemap_urls(sitemap_url)

print("Total URLs found:", len(urls))

print("\nFirst 20 URLs:")

for url in urls[:20]:
    print(url)