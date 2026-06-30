import re
from pathlib import Path
from urllib.parse import urldefrag, urlparse
from PIL import Image, ImageDraw
from playwright.async_api import async_playwright
from app.engine.authentication import attempt_authentication
from app.engine.crawler import is_asset_url
from app.engine.models import AuthInput, BugFinding, PageInventory, Severity

# Labels we must never click while crawling the logged-in app — they would end
# the session or destroy data instead of navigating to a page.
DESTRUCTIVE_LABELS = ("logout", "sign out", "log out", "sign-out", "log-out", "delete", "remove", "deactivate", "close account", "new chat")

# Valid, on-topic dummy questions we type into AI chat / search boxes to see how
# the website responds from a normal user's point of view.
INTERACTIVE_QUESTIONS = [
    "What is a technology readiness level?",
    "Show me prosthetic hand technologies.",
    "How does the technology marketplace work?",
]

# A short, valuable query typed into plain search boxes (not AI chat) to confirm
# searching actually returns results.
SEARCH_TERM = "technology"

# Identity / profile / sensitive inputs we must never type a question into.
_EXCLUDE_INPUT_RE = "password|email|e-mail|otp|one-time|phone|mobile|zip|postal|card|cvv|coupon|promo|first name|last name|full name|your name|username|street|address|city|state|country|summary|yourself|biograph|profile|title|company|organization"

# Finds AI chat / search / question inputs (placeholder or aria-label based).
# Must POSITIVELY look like a search/chat box — we no longer treat every textarea
# as a query target (profile forms also use textareas).
_QUERY_INPUT_RE = "ask|search|message|question|think|chat|prompt|\\bfind\\b|query|explore|deeply"

# Detects "mode" toggles near a chat box (e.g. Thinking, Instant, Deep Search)
# AND which one is currently active. Returns [{text, active}]. We must know the
# active mode because clicking a mode that is ALREADY selected can open its
# config dropdown and hide the input — we only click to genuinely switch modes.
_MODES_JS = r"""
() => {
    const vis = el => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
        return r.width > 2 && r.height > 2 && s.visibility !== 'hidden' && s.display !== 'none'; };
    const box = document.querySelector('textarea, input[type=text], [contenteditable=true], input[type=search], [role=textbox]');
    if (!box) return [];
    let scope = box;
    for (let i = 0; i < 5 && scope.parentElement; i++) scope = scope.parentElement;
    const cands = []; const seen = new Set();
    scope.querySelectorAll('button, [role=button], [role=tab], [role=switch], [role=radio]').forEach(el => {
        if (!vis(el)) return;
        const t = (el.innerText || el.getAttribute('aria-label') || '').trim();
        if (!t || t.length > 20) return;
        if (!/think|instant|deep|reason|fast|search|agent|mode|web/i.test(t)) return;
        if (seen.has(t)) return;
        seen.add(t);
        const cs = getComputedStyle(el);
        const ap = el.getAttribute('aria-pressed'), as = el.getAttribute('aria-selected');
        const ds = (el.getAttribute('data-state') || '').toLowerCase(), ac = el.getAttribute('aria-current');
        let active = null;
        if (ap === 'true' || as === 'true' || ac === 'true' || ds === 'active' || ds === 'on' || ds === 'selected') active = true;
        else if (ap === 'false' || as === 'false') active = false;
        cands.push({ text: t, active, sig: cs.backgroundColor + '|' + cs.borderColor + '|' + cs.color });
    });
    if (!cands.length) return [];
    // No explicit selected-state attribute? The selected pill is the highlighted
    // one — it carries an accent colour (saturated/coloured background or border)
    // while the inactive pills stay neutral grey/white. Score each by colour
    // strength and mark the clear standout active.
    if (!cands.some(c => c.active === true) && cands.length > 1) {
        const score = (col) => {
            const m = (col || '').match(/rgba?\(([^)]+)\)/);
            if (!m) return 0;
            const p = m[1].split(',').map(x => parseFloat(x));
            const a = p.length > 3 ? p[3] : 1;
            if (a < 0.05) return 0;                       // transparent → no colour
            const [r, g, b] = p;
            const saturation = Math.max(r, g, b) - Math.min(r, g, b);
            const nonWhite = Math.min(r, g, b) < 235 ? 10 : 0;  // a solid (non-white) fill
            return saturation + nonWhite;
        };
        let best = -1, bestScore = 0;
        cands.forEach((c, i) => {
            const parts = c.sig.split('|');               // bg | border | color
            const s = Math.max(score(parts[0]), score(parts[1]));
            if (s > bestScore) { bestScore = s; best = i; }
        });
        if (best >= 0 && bestScore >= 25) cands[best].active = true;
    }
    return cands.slice(0, 4).map(c => ({ text: c.text, active: c.active === true }));
}
"""

# After submitting a question, looks for: (1) visible error messages, and
# (2) the answer transcript (content rendered ABOVE the input box — how chat
# answers appear), with the echoed question removed. This site streams answers
# over ~25s and shows a text "Thinking" label rather than a CSS spinner, so we
# measure the transcript text instead of relying on a spinner.
_RESPONSE_JS = r"""
(question) => {
    const vis = el => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
        return r.width > 2 && r.height > 2 && s.visibility !== 'hidden' && s.display !== 'none' && Number(s.opacity || 1) > 0.05; };
    const errRe = /(something went wrong|went wrong|an error occurred|error occurred|failed to (?:load|send|fetch|get|process)|request failed|please try again|try again later|unable to (?:load|send|process|complete)|too many requests|rate limit|timed out|timeout|no response received|server error|network error|internal server error|error 50[0-9]|http 50[0-9])/i;
    const alerts = [];
    document.querySelectorAll('[role=alert], [class*=error i], [class*=toast i], [class*=alert i], [class*=danger i], [class*=warning i]').forEach(el => {
        if (!vis(el)) return;
        const t = (el.innerText || '').trim();
        if (t && t.length <= 200 && errRe.test(t)) alerts.push(t.slice(0, 160));
    });
    if (alerts.length === 0) {
        document.querySelectorAll('p, span, div, li').forEach(el => {
            if (alerts.length >= 3) return;
            if (!vis(el) || el.children.length > 2) return;
            const t = (el.innerText || '').trim();
            if (t && t.length <= 120 && errRe.test(t)) alerts.push(t.slice(0, 160));
        });
    }
    let transcriptLen = -1;
    let generating = false;
    const input = document.querySelector('textarea, input[type=text], [contenteditable=true], input[type=search], [role=textbox]');
    if (input) {
        const ir = input.getBoundingClientRect();
        let txt = '';
        document.querySelectorAll('p, span, div, li, h1, h2, h3, article, [class*=message i], [class*=chat i], [class*=response i], [class*=answer i], [class*=markdown i]').forEach(el => {
            if (!vis(el) || el.children.length > 3) return;
            const r = el.getBoundingClientRect();
            if (r.bottom > ir.top || r.left < 200) return; // only content above the input, outside the left nav
            const t = (el.innerText || '').trim();
            if (t) txt += ' ' + t;
        });
        const q = (question || '').trim().toLowerCase();
        transcriptLen = txt.toLowerCase().split(q).join(' ').replace(/\s+/g, ' ').trim().length;
        // The answer is still streaming while a "Thinking / Generating / Analyzing"
        // status pill is showing in the answer column (above the input, right of the
        // left nav). We skip buttons so the persistent "Thinking" MODE TOGGLE is not
        // mistaken for an in-progress answer.
        const genRe = /^(thinking|generating|analy[sz]ing|searching|processing|reasoning|working on|please wait|loading)\b/i;
        document.querySelectorAll('p, span, div, li').forEach(el => {
            if (generating) return;
            if (!vis(el) || el.children.length > 2) return;
            if (el.closest('button, [role=button], [role=tab], [role=switch]')) return;
            const r = el.getBoundingClientRect();
            if (r.bottom > ir.top || r.left < 200) return;
            const t = (el.innerText || '').trim();
            if (t.length <= 30 && genRe.test(t)) generating = true;
        });
        // A "stop generating" control is the other clear in-progress signal.
        document.querySelectorAll('button, [role=button]').forEach(el => {
            if (generating || !vis(el)) return;
            const lab = (el.getAttribute('aria-label') || el.innerText || '').trim().toLowerCase();
            if (/^stop\b|stop generating|stop response|stop gener-/.test(lab)) generating = true;
        });
    }
    const spinner = Array.from(document.querySelectorAll('[role=progressbar], .spinner, .loader, [class*=loading i], [class*=spinner i]')).filter(vis).length;
    return { errors: [...new Set(alerts)].slice(0, 5), transcriptLen, generating, spinner, bodyLen: (document.body?.innerText || '').length };
}
"""

# Collects visible click-navigation labels (SPA nav is buttons, not <a href>).
_NAV_TEXTS_JS = """
() => {
    const vis = el => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
        return r.width > 2 && r.height > 2 && s.visibility !== 'hidden' && s.display !== 'none'; };
    const out = []; const seen = new Set();
    document.querySelectorAll('a, button, [role=button], [role=tab], [role=menuitem]').forEach(el => {
        if (!vis(el)) return;
        const t = (el.innerText || el.getAttribute('aria-label') || '').trim();
        if (!t || t.length > 30) return;
        if (seen.has(t)) return;
        seen.add(t);
        out.push(t);
    });
    return out;
}
"""


class PlaywrightTestExecutor:
    def __init__(self, artifact_dir: Path):
        self.artifact_dir = artifact_dir

    async def execute(self, run_id: str, target_url: str, sitemap: list[dict], auth: AuthInput | None) -> tuple[list[PageInventory], list[BugFinding], dict]:
        screenshots_dir = self.artifact_dir / run_id / "screenshots"
        screenshots_dir.mkdir(parents=True, exist_ok=True)
        inventories: list[PageInventory] = []
        findings: list[BugFinding] = []

        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=True)
            context = await browser.new_context(viewport={"width": 1920, "height": 1280}, device_scale_factor=2, ignore_https_errors=True)
            page = await context.new_page()
            auth_result = await attempt_authentication(page, target_url, auth)
            if auth and not auth_result.get("authenticated"):
                simple_reason = auth_result.get("reason") or "Authentication timeout"
                findings.append(
                    await self._finding(
                        page,
                        screenshots_dir,
                        "high",
                        "Login could not be completed",
                        f"Login could not be completed because {simple_reason}.",
                        target_url,
                        "Functional Bug",
                        evidence_extra={"auth_reason": simple_reason},
                    )
                )
            await page.close()

            # After a successful login, click through the in-app navigation to
            # discover member-only pages (this SPA navigates via buttons, not
            # links), then test those alongside the public pages.
            pages_to_test = list(sitemap)
            if auth_result.get("authenticated"):
                existing = {self._norm(node["url"]) for node in sitemap}
                # The page the user lands on right after login (e.g. the
                # marketplace / Explore Technologies hub) is where the AI search
                # modes — Thinking / Instant — live. Discovery skips it because
                # clicking its own nav item doesn't change the URL, so add it
                # explicitly: it's the most important page to exercise.
                landing = auth_result.get("final_url")
                if landing and self._norm(landing) not in existing and not is_asset_url(landing):
                    existing.add(self._norm(landing))
                    pages_to_test.append({"url": landing, "parent_url": target_url, "depth": 0, "metadata": {"discovered_by": "post_login_landing"}})
                authed_nodes = await self._discover_authenticated_routes(
                    context, landing or target_url, target_url, existing
                )
                pages_to_test.extend(authed_nodes)

            for node in pages_to_test:
                if is_asset_url(node["url"]):
                    continue
                inventory, page_findings = await self._test_page(context, node["url"], screenshots_dir)
                inventories.append(inventory)
                findings.extend(page_findings)

            await browser.close()
        return inventories, self._dedupe_findings(findings), auth_result

    async def _discover_authenticated_routes(self, context, start_url: str, target_url: str, existing_urls: set, limit: int = 40) -> list[dict]:
        allowed = self._base_host(urlparse(target_url).netloc)
        page = await context.new_page()
        discovered: dict[str, dict] = {}
        try:
            await page.goto(start_url, wait_until="domcontentloaded", timeout=30000)
            try:
                await page.wait_for_load_state("networkidle", timeout=6000)
            except Exception:
                pass
            await page.wait_for_timeout(1200)
            try:
                texts = await page.evaluate(_NAV_TEXTS_JS)
            except Exception:
                texts = []
            nav = [t for t in texts if not any(bad in t.lower() for bad in DESTRUCTIVE_LABELS)]
            for label in nav:
                if len(discovered) >= limit:
                    break
                try:
                    await page.goto(start_url, wait_until="domcontentloaded", timeout=20000)
                    await page.wait_for_timeout(900)
                    locator = page.get_by_role("button", name=label, exact=True).first
                    if not await locator.count():
                        locator = page.get_by_text(label, exact=True).first
                    before = self._norm(page.url)
                    await locator.click(timeout=3500)
                    await page.wait_for_timeout(1800)
                    url = self._norm(page.url)
                    if (
                        url != before
                        and url not in existing_urls
                        and url not in discovered
                        and self._base_host(urlparse(url).netloc) == allowed
                        and not is_asset_url(url)
                    ):
                        discovered[url] = {"url": url, "parent_url": start_url, "depth": 1, "metadata": {"discovered_by": "authenticated_click", "via": label}}
                except Exception:
                    continue
        finally:
            await page.close()
        return list(discovered.values())

    def _base_host(self, netloc: str) -> str:
        return netloc.lower().removeprefix("www.")

    def _norm(self, url: str) -> str:
        url, _ = urldefrag(url)
        return url.rstrip("/")

    async def _test_page(self, context, url: str, screenshots_dir: Path) -> tuple[PageInventory, list[BugFinding]]:
        page = await context.new_page()
        findings: list[BugFinding] = []
        loaded = True

        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=45000)
            try:
                await page.wait_for_load_state("networkidle", timeout=8000)
            except Exception:
                pass
        except Exception:
            loaded = False
            findings.append(
                await self._finding(
                    page,
                    screenshots_dir,
                    "critical",
                    "The page could not be displayed",
                    "The page did not open for the visitor. Instead of seeing the expected content, the user would be left waiting or looking at an unavailable page.",
                    url,
                    "Functional Bug",
                    full_page=True,
                )
            )

        title = await self._safe_title(page, url)
        if loaded:
            findings.extend(await self._visible_page_checks(page, url, screenshots_dir))

        forms = await self._inspect_forms(page)
        links = await page.locator("a[href]").evaluate_all("(els) => els.map((a) => a.href).filter(Boolean)")
        buttons = await page.locator("button, input[type=button], input[type=submit]").evaluate_all("(els) => els.map((b) => b.innerText || b.value || b.getAttribute('aria-label') || 'unnamed')")
        tables = await page.locator("table").count()
        search_inputs = await page.locator("input[type=search], input[placeholder*=search i], input[name*=search i]").count()
        menus = await page.locator("nav, aside, [role=navigation], [aria-label*=menu i]").evaluate_all("(els) => els.map((el) => el.innerText.slice(0, 120))")

        issue_screenshot = next((finding.evidence.get("screenshot_path") for finding in findings if finding.evidence.get("screenshot_path")), None)
        # Coverage evidence: a full-page screenshot of EVERY visited page, in its
        # normal state, captured before any interaction changes the view.
        full_screenshot = None
        if loaded:
            full_screenshot = await self._capture_plain(page, screenshots_dir, f"page-{abs(hash(url))}-{title}")

        # Interaction testing runs LAST because it types into chat/search boxes
        # and may navigate — we don't want it to disturb the page screenshot above.
        interactions: list[dict] = []
        if loaded:
            try:
                interaction_findings, interactions = await self._test_interactive_features(page, url, screenshots_dir)
                findings.extend(interaction_findings)
            except Exception:
                pass

        inventory = PageInventory(
            url=url,
            title=title,
            links=links,
            buttons=buttons,
            forms=forms,
            images=[],
            tables=tables,
            menus=menus,
            search_inputs=search_inputs,
            console_errors=[],
            network_failures=[],
            screenshot_path=issue_screenshot,
            full_screenshot_path=full_screenshot,
            status="issues" if findings else "ok",
            interactions=interactions,
        )

        await page.close()
        return inventory, findings

    async def _test_interactive_features(self, page, url: str, screenshots_dir: Path) -> tuple[list[BugFinding], list[dict]]:
        """Type valid dummy questions/searches into AI chat / search boxes (trying
        each mode such as Thinking / Instant), screenshot what came back, and
        report any visible error a normal user would see. Returns (findings,
        interactions) where each interaction records the query, its result, and a
        screenshot — evidence the feature was exercised."""
        findings: list[BugFinding] = []
        interactions: list[dict] = []

        field = await self._find_query_input(page)
        if not field:
            return findings, interactions
        try:
            hint = await field.evaluate("(el) => (el.getAttribute('placeholder') || el.getAttribute('aria-label') || '').toLowerCase()")
        except Exception:
            hint = ""
        is_chat = bool(re.search("ask|think|chat|message|prompt|deeply|tell|assistant", hint or ""))

        # Each attempt: (mode_label, question, needs_click). needs_click is False
        # for the mode that is ALREADY active (just type — clicking it would open
        # its dropdown and hide the input); True only when switching modes.
        attempts: list[tuple[str | None, str, bool]] = []
        if is_chat:
            try:
                modes = await page.evaluate(_MODES_JS)
            except Exception:
                modes = []
            mode_names = [m["text"] for m in modes] if modes else []
            active_mode = next((m["text"] for m in modes if m.get("active")), None)
            if mode_names:
                # Run the active mode first (no click), then switch to one other.
                ordered = ([active_mode] if active_mode else []) + [n for n in mode_names if n != active_mode]
                for index, name in enumerate(ordered[:2]):
                    attempts.append((name, INTERACTIVE_QUESTIONS[index % len(INTERACTIVE_QUESTIONS)], name != active_mode))
            else:
                attempts.append((None, INTERACTIVE_QUESTIONS[0], False))
        else:
            attempts.append((None, SEARCH_TERM, False))

        for mode, query, needs_click in attempts:
            try:
                result = await self._run_query_attempt(page, url, screenshots_dir, mode, query, is_chat, needs_click)
                if result:
                    interactions.append(result["interaction"])
                    if result["finding"]:
                        findings.append(result["finding"])
            except Exception:
                continue
        return findings, interactions

    async def _has_query_input(self, page) -> bool:
        return bool(await self._find_query_input(page))

    async def _find_query_input(self, page):
        selector = "textarea, input[type=text], input[type=search], [contenteditable=true], [role=textbox]"
        locator = page.locator(selector)
        try:
            count = await locator.count()
        except Exception:
            return None
        for index in range(min(count, 15)):
            candidate = locator.nth(index)
            try:
                if not await candidate.is_visible(timeout=400):
                    continue
                hint = await candidate.evaluate(
                    "(el) => (el.getAttribute('placeholder') || el.getAttribute('aria-label') || el.getAttribute('name') || el.getAttribute('type') || el.tagName).toLowerCase()"
                )
            except Exception:
                continue
            if re.search(_EXCLUDE_INPUT_RE, hint or ""):
                continue
            is_search_type = await candidate.evaluate("(el) => el.getAttribute('type') === 'search'")
            # Only target inputs that positively look like a search/chat box, or
            # are an explicit search field — never blind profile/form textareas.
            if is_search_type or re.search(_QUERY_INPUT_RE, hint or ""):
                return candidate
        return None

    async def _run_query_attempt(self, page, url: str, screenshots_dir: Path, mode: str | None, question: str, is_chat: bool, needs_click: bool = True) -> dict | None:
        kind = "AI Chat" if is_chat else "Search"
        mode_label = f" ({mode})" if mode else ""
        label = f"{kind}{mode_label}: \"{question}\""

        # Only click a mode toggle when we actually need to SWITCH to it. Clicking
        # the already-active mode can open its dropdown and hide the input box.
        if mode and needs_click:
            try:
                toggle = page.get_by_role("button", name=mode, exact=True).first
                if not await toggle.count():
                    toggle = page.get_by_text(mode, exact=True).first
                if await toggle.count():
                    await toggle.click(timeout=2500)
                    await page.wait_for_timeout(600)
            except Exception:
                pass

        field = await self._find_query_input(page)
        if not field:
            # A toggle may have opened a dropdown over the input — dismiss it and retry.
            try:
                await page.keyboard.press("Escape")
                await page.wait_for_timeout(400)
            except Exception:
                pass
            field = await self._find_query_input(page)
        if not field:
            return None

        try:
            await field.click(timeout=2500)
            await page.keyboard.press("Control+A")
            await page.keyboard.press("Delete")
            await page.keyboard.type(question, delay=12)
            await page.wait_for_timeout(300)
        except Exception:
            return None

        submitted = False
        try:
            await page.keyboard.press("Enter")
            await page.wait_for_timeout(600)
            submitted = True
        except Exception:
            pass

        send = await self._find_send_button(page)
        if send and not is_chat:
            try:
                await send.click(timeout=2500)
                submitted = True
            except Exception:
                pass

        if not submitted:
            return None

        state = await self._wait_and_inspect(page, question, is_chat)
        descriptor = f'after asking "{question}"' + (f' in {mode} mode' if mode else "")

        # Always screenshot what the user would see after the query.
        shot = await self._capture_plain(page, screenshots_dir, f"interaction-{abs(hash(url + label))}")

        finding = None
        status = "ok"
        if is_chat:
            mode_phrase = f" in {mode} mode" if mode else ""
            detail = f"The assistant finished generating its answer{mode_phrase} and the completed response is shown below."
        else:
            detail = "Search ran and the results are shown below."

        if state["errors"]:
            status = "error"
            detail = f"The page showed an error: \"{state['errors'][0]}\"."
            finding = await self._finding(
                page,
                screenshots_dir,
                "high",
                "An error appeared after asking a question",
                f"When a user typed a normal question and submitted it, the page showed an error message instead of a working answer ({descriptor}). A visitor would see: \"{state['errors'][0]}\".",
                url,
                "Functional Bug",
                full_page=True,
                evidence_extra={"question": question, "mode": mode or "default", "error_messages": state["errors"]},
            )
        elif is_chat and state["transcriptLen"] >= 0 and state["transcriptLen"] < 25:
            status = "no_answer"
            detail = "No answer was shown — the conversation stayed empty."
            finding = await self._finding(
                page,
                screenshots_dir,
                "high",
                "No answer appeared after asking a question",
                f"A user typed a normal question and submitted it, but no answer was shown {descriptor}. The conversation stayed empty, so the visitor would think the feature is broken.",
                url,
                "Functional Bug",
                full_page=True,
                evidence_extra={"question": question, "mode": mode or "default"},
            )

        interaction = {"label": label, "query": question, "mode": mode or "default", "status": status, "detail": detail, "screenshot_path": shot}
        return {"interaction": interaction, "finding": finding}

    async def _capture_plain(self, page, screenshots_dir: Path, name: str) -> str | None:
        """Capture a clean full-page screenshot (no annotation) for coverage."""
        safe_name = "".join(char if char.isalnum() else "-" for char in name)[:90].strip("-")
        path = screenshots_dir / f"{safe_name}.png"
        try:
            await page.screenshot(path=str(path), full_page=True, animations="disabled", caret="hide", scale="device")
            return str(path)
        except Exception:
            try:
                await page.screenshot(path=str(path), animations="disabled", caret="hide")
                return str(path)
            except Exception:
                return None

    async def _find_send_button(self, page):
        candidates = [
            page.get_by_role("button", name="Send", exact=False).first,
            page.get_by_role("button", name="Ask", exact=False).first,
            page.get_by_role("button", name="Search", exact=False).first,
            page.locator("button[type=submit]").first,
            page.locator("button[aria-label*=send i], button[aria-label*=ask i], button[aria-label*=search i]").first,
        ]
        for candidate in candidates:
            try:
                if await candidate.count() and await candidate.is_visible(timeout=400):
                    return candidate
            except Exception:
                continue
        return None

    async def _wait_and_inspect(self, page, question: str, is_chat: bool, max_wait_ms: int | None = None) -> dict:
        """Poll until the model has FINISHED generating its answer, then return the
        final state. Chat answers stream in over many seconds behind a "Thinking"
        pill, so we wait until that pill clears AND the answer text has stopped
        growing — that way the screenshot we take afterwards shows the real output,
        not the in-progress 'Thinking…' state. A baseline transcript length is
        captured first so that in a multi-turn chat (e.g. Thinking then Instant) we
        detect the NEW answer growing in, not the previous one already on screen."""
        if max_wait_ms is None:
            max_wait_ms = 75000 if is_chat else 12000
        state = {"errors": [], "transcriptLen": -1, "generating": False, "spinner": 0, "bodyLen": 0}

        baseline = 0
        try:
            snap = await page.evaluate(_RESPONSE_JS, question)
            baseline = max(0, snap.get("transcriptLen", 0))
        except Exception:
            pass

        waited = 0
        step = 3000 if is_chat else 2000
        previous = -1
        stable = 0
        saw_generating = False
        arrived = False
        while waited < max_wait_ms:
            await page.wait_for_timeout(step)
            waited += step
            try:
                state = await page.evaluate(_RESPONSE_JS, question)
            except Exception:
                break
            if state["errors"]:
                break
            if is_chat:
                length = state["transcriptLen"]
                if state.get("generating"):
                    # Still streaming — keep waiting and reset the stability window.
                    saw_generating = True
                    arrived = True
                    previous = length
                    stable = 0
                    continue
                # A new answer is on screen once the transcript grew past the
                # pre-question baseline, or we saw the "Thinking" pill at all.
                if length > baseline + 30 or saw_generating:
                    arrived = True
                if arrived and length >= 40 and length == previous:
                    stable += 1
                    if stable >= 2:  # unchanged across two polls → fully rendered
                        break
                else:
                    stable = 0
                previous = length
            else:
                if not state["spinner"] and waited >= 4000:
                    break
        return state

    async def _visible_page_checks(self, page, url: str, screenshots_dir: Path) -> list[BugFinding]:
        """Strict, user-perspective checks only. We deliberately report just the
        problems a normal visitor would clearly notice and call 'broken'. We do
        NOT flag layout geometry (overlap, clipped containers, low-contrast
        guesses) because those produce false positives on healthy sites. The page
        is fully scrolled and given time to settle first, so lazy-loaded images
        and content are not mistaken for broken ones."""
        findings: list[BugFinding] = []

        await self._prepare_page(page)

        visible_state = await page.evaluate(
            """() => {
                const body = document.body;
                const text = (body?.innerText || '').trim();
                const visible = (el) => {
                    const rect = el.getBoundingClientRect();
                    const style = getComputedStyle(el);
                    return rect.width > 2 && rect.height > 2 && style.visibility !== 'hidden' && style.display !== 'none' && Number(style.opacity || 1) > 0.05;
                };
                const visibleImages = Array.from(document.images).filter(visible);
                // Only images that FINISHED loading and genuinely failed (real
                // broken image), with a real http(s) source and a meaningful size.
                // Still-loading / lazy images (complete === false) are skipped.
                const brokenImages = visibleImages
                    .filter((img) => {
                        const rect = img.getBoundingClientRect();
                        const src = img.currentSrc || img.src || '';
                        return img.complete && img.naturalWidth === 0 && img.naturalHeight === 0
                            && /^https?:/i.test(src) && rect.width >= 40 && rect.height >= 40;
                    })
                    .slice(0, 5)
                    .map((img, index) => ({ index, src: img.currentSrc || img.src || 'image' }));
                const loadingText = Array.from(document.querySelectorAll('body *'))
                    .filter(visible)
                    .map((el) => (el.innerText || el.getAttribute('aria-label') || '').trim())
                    .filter((t) => /^(loading|please wait|loading\\.\\.\\.)$/i.test(t));
                const spinners = Array.from(document.querySelectorAll('[role=progressbar], .spinner, .loader, [class*=loading], [class*=spinner]')).filter(visible).length;
                // A visible, non-disabled button that the site itself disabled
                // from being clicked via pointer-events:none — deterministic and
                // genuinely unclickable (unlike fragile elementFromPoint guesses).
                const blockedButtons = Array.from(document.querySelectorAll('button, input[type=button], input[type=submit], [role=button]'))
                    .filter(visible)
                    .filter((button) => !button.disabled && getComputedStyle(button).pointerEvents === 'none')
                    .slice(0, 5)
                    .map((button, index) => ({ index, label: button.innerText || button.value || button.getAttribute('aria-label') || 'Button' }));
                const unavailableText = /(page not found|404 error|temporarily unavailable|service unavailable|this page isn.?t available|this page cannot be displayed|internal server error)/i.test(text);
                return {
                    textLength: text.length,
                    visibleImageCount: visibleImages.length,
                    visibleInteractiveCount: Array.from(document.querySelectorAll('a, button, input, select, textarea, [role=button]')).filter(visible).length,
                    brokenImages,
                    loadingTextCount: loadingText.length,
                    spinnerCount: spinners,
                    hasHorizontalScroll: document.documentElement.scrollWidth > document.documentElement.clientWidth + 24,
                    blockedButtons,
                    unavailableText
                };
            }"""
        )

        if visible_state["textLength"] < 20 and visible_state["visibleImageCount"] == 0 and visible_state["visibleInteractiveCount"] == 0:
            findings.append(
                await self._finding(
                    page,
                    screenshots_dir,
                    "critical",
                    "The page appears blank",
                    "The visitor would see an empty page with no meaningful content or controls.",
                    url,
                    "UI Bug",
                    full_page=True,
                )
            )

        if visible_state["unavailableText"]:
            findings.append(
                await self._finding(
                    page,
                    screenshots_dir,
                    "high",
                    "The page shows an unavailable message",
                    "The visitor sees a message saying the page is unavailable or could not be found instead of the expected content.",
                    url,
                    "Broken Link",
                    full_page=True,
                )
            )

        if visible_state["brokenImages"]:
            findings.append(
                await self._finding(
                    page,
                    screenshots_dir,
                    "medium",
                    "Images are missing or broken",
                    "One or more visible images failed to load, so the visitor sees a broken-image placeholder instead of the picture.",
                    url,
                    "Visual Regression",
                    selector="img",
                    evidence_extra={"visible_examples": visible_state["brokenImages"]},
                )
            )

        if visible_state["spinnerCount"] or visible_state["loadingTextCount"]:
            findings.append(
                await self._finding(
                    page,
                    screenshots_dir,
                    "high",
                    "The page appears stuck loading",
                    "The page still showed a loading indicator after waiting. A user may think the website is frozen or not responding.",
                    url,
                    "Performance",
                    full_page=True,
                )
            )

        if visible_state["hasHorizontalScroll"]:
            findings.append(
                await self._finding(
                    page,
                    screenshots_dir,
                    "medium",
                    "The page has unwanted horizontal scrolling",
                    "Some content is wider than the screen, so visitors may need to scroll sideways to see the full page.",
                    url,
                    "Responsive Layout",
                    full_page=True,
                )
            )

        if visible_state["blockedButtons"]:
            findings.append(
                await self._finding(
                    page,
                    screenshots_dir,
                    "high",
                    "A visible button cannot be clicked",
                    "A button appears available, but the site has disabled clicking on it, so the user would not be able to use it.",
                    url,
                    "Functional Bug",
                    selector="button, [role=button], input[type=button], input[type=submit]",
                    evidence_extra={"visible_examples": visible_state["blockedButtons"]},
                )
            )

        return findings

    async def _prepare_page(self, page) -> None:
        """Scroll the whole page to trigger lazy-loading, wait for images to
        finish, then return to the top — so checks see the page as a real user
        would after it settled, not a half-loaded snapshot."""
        try:
            await page.evaluate(
                """async () => {
                    await new Promise((resolve) => {
                        let total = 0;
                        const step = 700;
                        const timer = setInterval(() => {
                            window.scrollBy(0, step);
                            total += step;
                            if (total >= document.body.scrollHeight + 1200) {
                                clearInterval(timer);
                                resolve();
                            }
                        }, 120);
                    });
                }"""
            )
            try:
                await page.wait_for_function("() => Array.from(document.images).every((i) => i.complete)", timeout=6000)
            except Exception:
                pass
            await page.evaluate("() => window.scrollTo(0, 0)")
            await page.wait_for_timeout(600)
        except Exception:
            pass

    async def _inspect_forms(self, page) -> list[dict]:
        forms = []
        for index in range(await page.locator("form").count()):
            form = page.locator("form").nth(index)
            forms.append(await form.evaluate("""(form) => ({
                action: form.action,
                method: form.method,
                fields: Array.from(form.querySelectorAll('input, textarea, select')).map((field) => ({
                    name: field.name,
                    type: field.type || field.tagName.toLowerCase(),
                    required: field.required
                }))
            })"""))
        return forms

    async def _safe_title(self, page, fallback: str) -> str:
        try:
            title = await page.title()
            return title or fallback
        except Exception:
            return fallback

    async def _finding(
        self,
        page,
        screenshots_dir: Path,
        severity: str,
        title: str,
        description: str,
        url: str,
        category: str,
        selector: str | None = None,
        full_page: bool = False,
        evidence_extra: dict | None = None,
    ) -> BugFinding:
        screenshot_path = await self._capture_issue_screenshot(page, screenshots_dir, url, title, selector, full_page, evidence_extra)
        evidence = {"url": url, "category": category, "confidence": 0.86}
        if screenshot_path:
            evidence["screenshot_path"] = str(screenshot_path)
        if evidence_extra:
            evidence.update(evidence_extra)
        return BugFinding(
            severity=Severity(severity),
            title=title,
            description=description,
            expected_behavior=self._expected_for(category),
            actual_behavior=description,
            steps_to_reproduce=["Open the affected page", "Use the page as a normal visitor", "Observe the visible problem described in this report"],
            recommendation=self._recommendation_for(category, title),
            evidence=evidence,
        )

    async def _capture_issue_screenshot(self, page, screenshots_dir: Path, url: str, title: str, selector: str | None, full_page: bool, evidence_extra: dict | None = None) -> Path | None:
        safe_name = "".join(char if char.isalnum() else "-" for char in f"{abs(hash(url))}-{title.lower()}"[:90]).strip("-")
        path = screenshots_dir / f"{safe_name}.png"
        try:
            await page.emulate_media(reduced_motion="reduce")
            if selector:
                locator = await self._first_visible_locator(page, selector, evidence_extra)
                if locator:
                    await locator.scroll_into_view_if_needed(timeout=4000)
                    await page.wait_for_timeout(250)
                    region = await self._component_region(locator)
                    if region:
                        clip = self._clip_from_region(region)
                        await page.screenshot(path=str(path), clip=clip, animations="disabled", caret="hide", scale="device")
                        target = region.get("target")
                        if target:
                            target["_clip_width"] = clip["width"]
                            target["_clip_height"] = clip["height"]
                        self._highlight_screenshot(path, target)
                        return path
                    await locator.screenshot(path=str(path), animations="disabled", caret="hide", scale="device")
                    self._highlight_screenshot(path)
                    return path

            await page.screenshot(path=str(path), full_page=full_page, animations="disabled", caret="hide", scale="device")
            if full_page:
                self._highlight_screenshot(path, full_page_border=True)
            else:
                self._highlight_screenshot(path)
            return path
        except Exception:
            try:
                await page.screenshot(path=str(path), full_page=True, animations="disabled", caret="hide", scale="device")
                self._highlight_screenshot(path, full_page_border=True)
                return path
            except Exception:
                return None

    async def _first_visible_locator(self, page, selector: str, evidence_extra: dict | None = None):
        locator = page.locator(selector)
        count = await locator.count()
        examples = (evidence_extra or {}).get("visible_examples") or []
        for index in range(min(count, 20)):
            candidate = locator.nth(index)
            try:
                if await candidate.is_visible(timeout=500) and await self._matches_visible_example(candidate, examples):
                    return candidate
            except Exception:
                continue
        for index in range(min(count, 20)):
            candidate = locator.nth(index)
            try:
                if await candidate.is_visible(timeout=500):
                    return candidate
            except Exception:
                continue
        return None

    async def _matches_visible_example(self, locator, examples: list[dict]) -> bool:
        if not examples:
            return True
        try:
            signature = await locator.evaluate(
                """(el) => ({
                    text: (el.innerText || el.value || el.getAttribute('aria-label') || '').trim(),
                    src: el.currentSrc || el.src || '',
                    alt: el.alt || '',
                    label: `${el.innerText || ''} ${el.value || ''} ${el.getAttribute('aria-label') || ''} ${el.alt || ''} ${el.currentSrc || el.src || ''}`.trim()
                })"""
            )
            haystack = " ".join(str(value).lower() for value in signature.values())
            for example in examples:
                needles = [str(value).lower() for value in example.values() if value]
                if any(needle and needle in haystack for needle in needles):
                    return True
        except Exception:
            return True
        return False

    async def _component_region(self, locator) -> dict | None:
        try:
            return await locator.evaluate(
                """(el) => {
                    const container = el.closest('form, [role=dialog], dialog, section, article, main, nav, header, footer, [class*=card], [class*=panel], [class*=modal], [class*=popup]') || el;
                    const elementRect = el.getBoundingClientRect();
                    const containerRect = container.getBoundingClientRect();
                    const pageWidth = Math.max(document.documentElement.scrollWidth, document.body.scrollWidth);
                    const pageHeight = Math.max(document.documentElement.scrollHeight, document.body.scrollHeight);
                    const pad = 56;
                    const x = Math.max(0, containerRect.left + window.scrollX - pad);
                    const y = Math.max(0, containerRect.top + window.scrollY - pad);
                    const width = Math.min(pageWidth - x, containerRect.width + pad * 2);
                    const height = Math.min(pageHeight - y, containerRect.height + pad * 2);
                    return {
                        x, y, width, height,
                        target: {
                            x: elementRect.left + window.scrollX - x,
                            y: elementRect.top + window.scrollY - y,
                            width: elementRect.width,
                            height: elementRect.height
                        }
                    };
                }"""
            )
        except Exception:
            return None

    def _clip_from_region(self, region: dict) -> dict:
        return {
            "x": max(0, float(region["x"])),
            "y": max(0, float(region["y"])),
            "width": max(1, min(float(region["width"]), 1800)),
            "height": max(1, min(float(region["height"]), 1400)),
        }

    def _highlight_screenshot(self, path: Path, target: dict | None = None, full_page_border: bool = False) -> None:
        try:
            with Image.open(path) as image:
                annotated = image.copy()
                draw = ImageDraw.Draw(annotated)
                if target:
                    scale_x = annotated.width / max(1, float(target.get("_clip_width", annotated.width)))
                    scale_y = annotated.height / max(1, float(target.get("_clip_height", annotated.height)))
                    rect = (
                        int(max(0, target["x"] * scale_x)),
                        int(max(0, target["y"] * scale_y)),
                        int(min(annotated.width - 1, (target["x"] + target["width"]) * scale_x)),
                        int(min(annotated.height - 1, (target["y"] + target["height"]) * scale_y)),
                    )
                else:
                    inset = max(10, min(annotated.width, annotated.height) // (90 if full_page_border else 35))
                    rect = (inset, inset, annotated.width - inset, annotated.height - inset)
                width = max(6, min(annotated.width, annotated.height) // 140)
                draw.rectangle(rect, outline=(220, 38, 38), width=width)
                annotated.save(path, quality=100)
        except Exception:
            return

    def _expected_for(self, category: str) -> str:
        return {
            "Broken Link": "The page or link should show the expected content to the visitor.",
            "Visual Regression": "All visible images and visual elements should appear clearly.",
            "Performance": "The page should finish loading and become usable within a reasonable time.",
            "Responsive Layout": "The page should fit the screen without sideways scrolling.",
            "Functional Bug": "Visible controls should respond when users interact with them.",
            "UI Bug": "Visible content should be readable, aligned, and complete.",
        }.get(category, "The page should work clearly for a normal visitor.")

    def _recommendation_for(self, category: str, title: str) -> str:
        return {
            "Broken Link": "Ensure the page opens correctly and visitors are not sent to an unavailable screen.",
            "Visual Regression": "Verify that all images and visible elements display correctly.",
            "Performance": "Ensure the page finishes loading and removes loading indicators when content is ready.",
            "Responsive Layout": "Adjust the layout so visitors can see all content without horizontal scrolling.",
            "Functional Bug": "Ensure visible buttons and controls respond immediately when used.",
            "UI Bug": "Adjust the visible layout so content is readable and not cut off.",
        }.get(category, f"Resolve the visible problem: {title}.")

    def _dedupe_findings(self, findings: list[BugFinding]) -> list[BugFinding]:
        seen: dict[tuple[str, str, str], BugFinding] = {}
        for finding in findings:
            key = (finding.evidence.get("url", ""), finding.evidence.get("category", ""), finding.title.lower())
            if key not in seen:
                seen[key] = finding
        return list(seen.values())
