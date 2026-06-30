from urllib.parse import urldefrag, urljoin, urlparse
from playwright.async_api import async_playwright
from app.engine.crawler import is_asset_url


class BrowserCrawler:
    def __init__(self, max_pages: int, max_depth: int):
        self.max_pages = max_pages
        self.max_depth = max_depth

    async def expand(self, root_url: str, seed_sitemap: list[dict], exclusions: list[str] | None = None) -> list[dict]:
        exclusions = exclusions or []
        allowed_host = self._base_host(urlparse(root_url).netloc)
        known = {self._normalize(node["url"]) for node in seed_sitemap}
        expanded = list(seed_sitemap)
        queue = [(node["url"], node.get("parent_url"), node.get("depth", 0)) for node in seed_sitemap[: self.max_pages]]

        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=True)
            context = await browser.new_context(ignore_https_errors=True)
            while queue and len(known) < self.max_pages:
                url, _parent, depth = queue.pop(0)
                if depth >= self.max_depth:
                    continue
                page = await context.new_page()
                try:
                    await page.goto(url, wait_until="networkidle", timeout=30000)
                    links = await page.locator("a[href]").evaluate_all("(links) => links.map((a) => a.href).filter(Boolean)")
                except Exception:
                    links = []
                finally:
                    await page.close()

                for href in links:
                    child = self._normalize(urljoin(url, href))
                    if child in known or self._excluded(child, exclusions) or self._base_host(urlparse(child).netloc) != allowed_host:
                        continue
                    if is_asset_url(child):
                        continue
                    known.add(child)
                    node = {
                        "url": child,
                        "parent_url": url,
                        "depth": depth + 1,
                        "metadata": {"discovered_by": "browser", "links": []},
                    }
                    expanded.append(node)
                    queue.append((child, url, depth + 1))
            await browser.close()

        return expanded

    def _normalize(self, url: str) -> str:
        url, _ = urldefrag(url)
        parsed = urlparse(url)
        return parsed._replace(path=parsed.path or "/").geturl().rstrip("/")

    def _excluded(self, url: str, exclusions: list[str]) -> bool:
        return any(pattern and pattern in url for pattern in exclusions)

    def _base_host(self, netloc: str) -> str:
        return netloc.lower().removeprefix("www.")
