import re
from collections import deque
from urllib.parse import urldefrag, urljoin, urlparse
import requests
from bs4 import BeautifulSoup

ASSET_RE = re.compile(
    r"\.(pdf|zip|rar|7z|gz|tar|docx?|xlsx?|pptx?|csv|png|jpe?g|gif|svg|webp|ico|bmp|tiff?|"
    r"mp4|webm|mov|avi|mp3|wav|ogg|woff2?|ttf|otf|eot|dmg|exe|pkg|apk|bin)(\?|#|$)",
    re.I,
)


def is_asset_url(url: str) -> bool:
    return bool(ASSET_RE.search(urlparse(url).path))


class AutonomousCrawler:
    def __init__(self, max_pages: int, max_depth: int, timeout: int = 12):
        self.max_pages = max_pages
        self.max_depth = max_depth
        self.timeout = timeout

    def crawl(self, root_url: str, exclusions: list[str] | None = None, priority_pages: list[str] | None = None) -> list[dict]:
        exclusions = exclusions or []
        parsed_root = urlparse(root_url)
        self._allowed_host = self._base_host(parsed_root.netloc)
        self._canonical = self._resolve_canonical(root_url, parsed_root.netloc)
        allowed_host = self._allowed_host
        visited: set[str] = set()
        queue: deque[tuple[str, str | None, int]] = deque()

        for page in priority_pages or []:
            queue.append((page, None, 0))
        queue.append((root_url, None, 0))

        sitemap: list[dict] = []
        while queue and len(visited) < self.max_pages:
            url, parent, depth = queue.popleft()
            normalized = self._normalize(url)
            if normalized in visited or depth > self.max_depth or self._excluded(normalized, exclusions):
                continue
            if self._base_host(urlparse(normalized).netloc) != allowed_host:
                continue
            if is_asset_url(normalized):
                continue

            visited.add(normalized)
            html, status_code = self._fetch(normalized)
            metadata = self._extract_metadata(normalized, html) if html else {"status_code": status_code, "links": []}
            metadata["status_code"] = status_code
            sitemap.append({"url": normalized, "parent_url": parent, "depth": depth, "metadata": metadata})

            for href in metadata.get("links", []):
                child = self._normalize(urljoin(normalized, href))
                if child not in visited:
                    queue.append((child, normalized, depth + 1))

        return sitemap

    def _fetch(self, url: str) -> tuple[str | None, int | None]:
        try:
            response = requests.get(url, timeout=self.timeout, headers={"User-Agent": "AIRegressionTestingCopilot/1.0"})
            content_type = response.headers.get("content-type", "")
            if "text/html" not in content_type:
                return None, response.status_code
            return response.text, response.status_code
        except requests.RequestException:
            return None, None

    def _extract_metadata(self, url: str, html: str) -> dict:
        soup = BeautifulSoup(html, "html.parser")
        links = [a.get("href") for a in soup.find_all("a", href=True)]
        forms = [{"action": form.get("action"), "method": form.get("method", "get"), "inputs": [i.get("name") or i.get("type") for i in form.find_all("input")]} for form in soup.find_all("form")]
        return {
            "title": soup.title.string.strip() if soup.title and soup.title.string else url,
            "links": [link for link in links if link],
            "forms": forms,
            "buttons": [button.get_text(" ", strip=True) for button in soup.find_all("button")],
            "images": [{"src": img.get("src"), "alt": img.get("alt")} for img in soup.find_all("img")],
            "tables": len(soup.find_all("table")),
            "menus": [nav.get_text(" ", strip=True)[:120] for nav in soup.find_all(["nav", "aside"])],
            "search_inputs": len(soup.select("input[type=search], input[name*=search i], input[placeholder*=search i]")),
        }

    def _normalize(self, url: str) -> str:
        url, _ = urldefrag(url)
        parsed = urlparse(url)
        netloc = parsed.netloc
        # Collapse apex/www to the host the site actually serves (its redirect
        # target), so we neither test the same page twice nor hit a dead host.
        if netloc and getattr(self, "_allowed_host", None) and self._base_host(netloc) == self._allowed_host:
            netloc = getattr(self, "_canonical", netloc) or netloc
        return parsed._replace(netloc=netloc, path=parsed.path or "/", query=parsed.query.rstrip("&")).geturl().rstrip("/")

    def _resolve_canonical(self, root_url: str, default_host: str) -> str:
        try:
            response = requests.get(root_url, timeout=self.timeout, headers={"User-Agent": "AIRegressionTestingCopilot/1.0"}, allow_redirects=True)
            return urlparse(response.url).netloc or default_host
        except requests.RequestException:
            return default_host

    def _excluded(self, url: str, exclusions: list[str]) -> bool:
        return any(pattern and pattern in url for pattern in exclusions)

    def _base_host(self, netloc: str) -> str:
        return netloc.lower().removeprefix("www.")
