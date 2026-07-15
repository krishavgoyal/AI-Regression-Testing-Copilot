import logging
import re
from urllib.parse import urlparse
from playwright.async_api import Locator, Page
from app.engine.models import AuthInput

logger = logging.getLogger(__name__)

IDENTITY_SELECTORS = [
    "input[type=email]",
    "input[name*=email i]",
    "input[id*=email i]",
    "input[placeholder*=email i]",
    "input[autocomplete=username]",
    "input[name*=user i]",
    "input[id*=user i]",
    "input[placeholder*=user i]",
    "input[type=text]",
]
PASSWORD_SELECTORS = [
    "input[type=password]",
    "input[name*=password i]",
    "input[id*=password i]",
    "input[autocomplete=current-password]",
]
SUBMIT_SELECTORS = [
    "button[type=submit]",
    "input[type=submit]",
    "button:has-text('Log in')",
    "button:has-text('Login')",
    "button:has-text('Sign in')",
    "button:has-text('Sign In')",
    "button:has-text('Continue')",
    "[role=button]:has-text('Log in')",
    "[role=button]:has-text('Sign in')",
]


async def attempt_authentication(page: Page, base_url: str, auth: AuthInput | None) -> dict:
    if not auth or not (auth.test_password and (auth.test_email or auth.test_username)):
        return _result("guest", False, "No credentials supplied", reason_code="guest")

    login_url = auth.authentication_url or base_url
    debug: list[str] = []
    try:
        await page.goto(login_url, wait_until="domcontentloaded", timeout=45000)
        await _settle_page(page)
        debug.append(f"loaded:{page.url}")

        # Locate a real login form. If none is visible on the landing page, try to
        # reach it: click a visible auth entry, then fall back to common auth paths.
        scope = await _locate_login_form(page)
        if not scope.get("found"):
            scope = await _reach_login_form(page, login_url, bool(auth.authentication_url), debug)
        debug.append(f"login_form:{scope}")

        blockers = await _detect_blockers(page)
        if blockers:
            return _result("authenticated", False, blockers, page.url, reason_code=_reason_code(blockers), debug=debug)

        if not scope.get("found"):
            return _result("authenticated", False, "Login form not found", page.url, reason_code="login_form_not_found", debug=debug)

        # Fill only the fields that belong to the detected login form, so we never
        # type credentials into an unrelated newsletter / search / support box.
        identity_value = auth.test_email or auth.test_username or ""
        filled_identity = await _fill_tagged(page, "identity", identity_value, debug)
        filled_password = await _fill_tagged(page, "password", auth.test_password or "", debug)
        if auth.otp_placeholder:
            await _fill_first_visible(page, ["input[name*=otp i]", "input[id*=otp i]", "input[autocomplete=one-time-code]"], auth.otp_placeholder, debug, "otp")

        if not filled_identity or not filled_password:
            return _result("authenticated", False, "Login form not found", page.url, reason_code="login_form_not_found", debug=debug)

        before = await _auth_state(page)
        submitted = await _submit_tagged(page, debug)
        if not submitted:
            return _result("authenticated", False, "Submit button not clickable", page.url, reason_code="submit_button_not_clickable", debug=debug)

        await _wait_for_auth_settlement(page)
        after = await _auth_state(page)
        failure_reason = await _visible_failure_reason(page)
        success = _score_success(before, after)

        if success["authenticated"] and not failure_reason:
            return _result("authenticated", True, "Login successful", page.url, reason_code="success", signals=success["signals"], debug=debug)

        blockers = await _detect_blockers(page)
        if blockers:
            return _result("authenticated", False, blockers, page.url, reason_code=_reason_code(blockers), signals=success["signals"], debug=debug)

        if failure_reason:
            return _result("authenticated", False, failure_reason, page.url, reason_code=_reason_code(failure_reason), signals=success["signals"], debug=debug)

        if success["signals"]:
            return _result("authenticated", True, "Login successful", page.url, reason_code="success", signals=success["signals"], debug=debug)

        return _result("authenticated", False, "Authentication timeout", page.url, reason_code="authentication_timeout", signals=success["signals"], debug=debug)
    except Exception as exc:
        logger.exception("Automated login failed unexpectedly")
        debug.append(f"exception:{type(exc).__name__}")
        return _result("authenticated", False, "Website prevented automated login", page.url if not page.is_closed() else login_url, reason_code="automation_prevented", debug=debug)


async def _settle_page(page: Page) -> None:
    try:
        await page.wait_for_load_state("networkidle", timeout=12000)
    except Exception:
        pass
    try:
        await page.wait_for_selector("body", state="visible", timeout=10000)
    except Exception:
        pass


async def _wait_for_auth_settlement(page: Page) -> None:
    try:
        await page.wait_for_load_state("domcontentloaded", timeout=10000)
    except Exception:
        pass
    try:
        await page.wait_for_load_state("networkidle", timeout=15000)
    except Exception:
        pass
    await page.wait_for_timeout(1500)


async def _has_password_field(page: Page) -> bool:
    locator = page.locator("input[type=password]:visible")
    return await locator.count() > 0


AUTH_PATHS = ["/auth", "/login", "/signin", "/sign-in", "/auth/login", "/account/login", "/users/sign_in", "/account", "/register", "/signup", "/sign-up"]


async def _open_visible_login_entry(page: Page, debug: list[str]) -> bool:
    # Ordered: prefer explicit login entries, then generic auth/account/sign-up
    # entries (many sites only expose a "Sign Up" / "Get Started" button that
    # leads to a combined auth page).
    candidates = [
        "a[href*=login i]",
        "a[href*=signin i]",
        "a[href*='sign-in' i]",
        "a:has-text('Log in')",
        "a:has-text('Login')",
        "a:has-text('Sign in')",
        "a:has-text('Sign In')",
        "button:has-text('Log in')",
        "button:has-text('Login')",
        "button:has-text('Sign in')",
        "button:has-text('Sign In')",
        "[role=button]:has-text('Log in')",
        "[role=button]:has-text('Sign in')",
        "a:has-text('My Account')",
        "a:has-text('Account')",
        "a[href$='/auth' i]",
        "a[href*='/auth' i]",
        "a[href*=account i]",
        "a[href*=register i]",
        "a[href*=signup i]",
        "a[href*='sign-up' i]",
        "a:has-text('Sign up')",
        "a:has-text('Sign Up')",
        "a:has-text('Get Started')",
        "a:has-text('Register')",
        "button:has-text('Sign up')",
        "button:has-text('Sign Up')",
        "button:has-text('Get Started')",
        "button:has-text('Register')",
        "button:has-text('Account')",
    ]
    for selector in candidates:
        locator = page.locator(selector).first
        if await _is_actionable(locator):
            debug.append(f"login_entry:{selector}")
            try:
                await locator.click(timeout=5000)
                return True
            except Exception as exc:
                debug.append(f"login_entry_failed:{selector}:{type(exc).__name__}")
                continue
    return False


async def _reach_login_form(page: Page, login_url: str, explicit_url: bool, debug: list[str]) -> dict:
    # 1) Click a visible auth entry on the current page, then re-scan.
    if await _open_visible_login_entry(page, debug):
        await _settle_page(page)
        await page.wait_for_timeout(1500)
        scope = await _locate_login_form(page)
        if scope.get("found"):
            return scope

    # 2) If the user pinned an exact authentication URL, trust it and stop here.
    if explicit_url:
        return await _locate_login_form(page)

    # 3) Fall back to probing common auth paths on the (post-redirect) origin.
    parsed = urlparse(page.url if page.url.startswith("http") else login_url)
    origin = f"{parsed.scheme}://{parsed.netloc}"
    for path in AUTH_PATHS:
        try:
            await page.goto(origin + path, wait_until="domcontentloaded", timeout=30000)
            await _settle_page(page)
            await page.wait_for_timeout(1200)
        except Exception as exc:
            debug.append(f"auth_path_failed:{path}:{type(exc).__name__}")
            continue
        scope = await _locate_login_form(page)
        debug.append(f"auth_path:{path}:{bool(scope.get('found'))}")
        if scope.get("found"):
            return scope

    return {"found": False, "reason": "no_login_form_discovered"}


# Runs in the page and tags the real login form's fields with data-airt-role so
# Playwright can fill exactly those elements. Anchored on the password field,
# scoped to its enclosing form/modal, and ignores search/newsletter/support boxes.
_LOGIN_TAGGER_JS = r"""
() => {
    document.querySelectorAll('[data-airt-role]').forEach((el) => el.removeAttribute('data-airt-role'));
    const visible = (el) => {
        if (!el) return false;
        const rect = el.getBoundingClientRect();
        const style = getComputedStyle(el);
        return rect.width > 2 && rect.height > 2 && style.visibility !== 'hidden' && style.display !== 'none' && Number(style.opacity || 1) > 0.05;
    };
    const passwords = Array.from(document.querySelectorAll('input[type=password]')).filter(visible);
    if (!passwords.length) return { found: false, reason: 'no_password_field' };

    const scoreFor = (pw) => {
        const form = pw.closest('form');
        const container = form || pw.closest('[class*=login i],[class*=signin i],[id*=login i],[id*=signin i],[role=dialog],[class*=modal i],[class*=auth i]') || document.body;
        const text = (container.innerText || '').toLowerCase();
        let score = 0;
        if (container.querySelectorAll('input[type=password]').length === 1) score += 2;
        if (/log\s?in|sign\s?in/.test(text)) score += 2;
        if (/sign\s?up|register|create account|forgot/.test(text)) score -= 1;
        return { container, score };
    };
    let best = null;
    for (const pw of passwords) {
        const info = scoreFor(pw);
        if (!best || info.score > best.score) best = { pw, ...info };
    }
    const pw = best.pw;
    const container = best.container;
    pw.setAttribute('data-airt-role', 'password');

    const isIdentity = (el) => {
        if (el === pw) return false;
        const type = (el.getAttribute('type') || 'text').toLowerCase();
        if (['password', 'hidden', 'checkbox', 'radio', 'submit', 'button', 'file', 'range', 'color', 'search', 'image'].includes(type)) return false;
        const meta = `${el.name || ''} ${el.id || ''} ${el.placeholder || ''} ${el.getAttribute('aria-label') || ''} ${el.autocomplete || ''}`.toLowerCase();
        if (/search|newsletter|subscribe|coupon|promo|otp|one-time|captcha|phone|zip|postal|address/.test(meta)) return false;
        return visible(el);
    };
    let identity = Array.from(container.querySelectorAll('input')).find(isIdentity);
    if (!identity) {
        const pwRect = pw.getBoundingClientRect();
        identity = Array.from(document.querySelectorAll('input')).filter(isIdentity).sort((a, b) => {
            const ra = a.getBoundingClientRect();
            const rb = b.getBoundingClientRect();
            return Math.hypot(ra.left - pwRect.left, ra.top - pwRect.top) - Math.hypot(rb.left - pwRect.left, rb.top - pwRect.top);
        })[0] || null;
    }
    if (identity) identity.setAttribute('data-airt-role', 'identity');

    const submitMatch = (el) => {
        if (!visible(el)) return false;
        const t = `${el.innerText || el.value || el.getAttribute('aria-label') || ''}`.toLowerCase();
        return el.type === 'submit' || /log\s?in|sign\s?in|continue|next|submit|access|enter/.test(t);
    };
    let submit = Array.from(container.querySelectorAll('button, input[type=submit], input[type=button], [role=button]')).find(submitMatch);
    if (!submit) submit = Array.from(container.querySelectorAll('button:not([type]), button[type=submit], input[type=submit]')).find(visible);
    if (!submit) submit = Array.from(document.querySelectorAll('button, input[type=submit], [role=button]')).find(submitMatch);
    if (submit) submit.setAttribute('data-airt-role', 'submit');

    return { found: !!identity, identity: !!identity, password: true, submit: !!submit };
}
"""


async def _locate_login_form(page: Page) -> dict:
    try:
        return await page.evaluate(_LOGIN_TAGGER_JS)
    except Exception:
        return {"found": False, "reason": "evaluate_failed"}


async def _fill_tagged(page: Page, role: str, value: str, debug: list[str]) -> bool:
    if not value:
        return False
    locator = page.locator(f"[data-airt-role={role}]").first
    if not await _is_actionable(locator):
        debug.append(f"missing:{role}")
        return False
    try:
        await locator.scroll_into_view_if_needed(timeout=3000)
        await locator.click(timeout=3000)
        await locator.fill(value, timeout=5000)
        if await locator.input_value(timeout=2000) == value:
            debug.append(f"filled:{role}")
            return True
        debug.append(f"verify_failed:{role}")
    except Exception as exc:
        debug.append(f"fill_failed:{role}:{type(exc).__name__}")
    return False


async def _submit_tagged(page: Page, debug: list[str]) -> bool:
    locator = page.locator("[data-airt-role=submit]").first
    if await _is_actionable(locator):
        try:
            debug.append("submit:tagged")
            await locator.click(timeout=5000)
            return True
        except Exception as exc:
            debug.append(f"submit_failed:tagged:{type(exc).__name__}")
    try:
        password = page.locator("[data-airt-role=password]").first
        if await password.count():
            debug.append("submit:enter")
            await password.press("Enter")
            return True
    except Exception:
        pass
    return await _submit_login(page, debug)


async def _fill_identity(page: Page, auth: AuthInput, identity_value: str, debug: list[str]) -> bool:
    email = auth.test_email or identity_value
    username = auth.test_username or identity_value
    preferred = [
        ("input[type=email]", email, "email"),
        ("input[name*=email i]", email, "email"),
        ("input[id*=email i]", email, "email"),
        ("input[placeholder*=email i]", email, "email"),
        ("input[autocomplete=username]", identity_value, "identity"),
        ("input[name*=user i]", username, "username"),
        ("input[id*=user i]", username, "username"),
        ("input[placeholder*=user i]", username, "username"),
        ("input[type=text]", identity_value, "identity"),
    ]
    for selector, value, label in preferred:
        if value and await _fill_first_visible(page, [selector], value, debug, label):
            return True
    return False


async def _fill_first_visible(page: Page, selectors: list[str], value: str, debug: list[str], field_name: str) -> bool:
    for selector in selectors:
        locator = page.locator(selector).first
        if await _is_actionable(locator):
            try:
                await locator.click(timeout=3000)
                await locator.fill(value, timeout=5000)
                stored = await locator.input_value(timeout=2000)
                if stored == value:
                    debug.append(f"filled:{field_name}:{selector}")
                    return True
            except Exception as exc:
                debug.append(f"fill_failed:{field_name}:{selector}:{type(exc).__name__}")
                continue
    return False


async def _submit_login(page: Page, debug: list[str]) -> bool:
    for selector in SUBMIT_SELECTORS:
        locator = page.locator(selector).first
        if await _is_actionable(locator):
            try:
                debug.append(f"submit:{selector}")
                await locator.click(timeout=5000)
                return True
            except Exception as exc:
                debug.append(f"submit_failed:{selector}:{type(exc).__name__}")
                continue
    try:
        debug.append("submit:enter")
        await page.keyboard.press("Enter")
        return True
    except Exception:
        return False


async def _is_actionable(locator: Locator) -> bool:
    try:
        if await locator.count() == 0:
            return False
        await locator.wait_for(state="visible", timeout=6000)
        return await locator.is_visible(timeout=1000) and await locator.is_enabled(timeout=1000)
    except Exception:
        return False


async def _auth_state(page: Page) -> dict:
    cookies = await page.context.cookies()
    storage = await page.evaluate(
        """() => {
            const keys = [];
            for (let i = 0; i < localStorage.length; i++) keys.push(`local:${localStorage.key(i)}`);
            for (let i = 0; i < sessionStorage.length; i++) keys.push(`session:${sessionStorage.key(i)}`);
            const body = (document.body?.innerText || '').toLowerCase();
            const loginFields = document.querySelectorAll('input[type=password], input[type=email], input[autocomplete=username]').length;
            const visible = (el) => {
                const rect = el.getBoundingClientRect();
                const style = getComputedStyle(el);
                return rect.width > 2 && rect.height > 2 && style.display !== 'none' && style.visibility !== 'hidden';
            };
            const logoutLike = Array.from(document.querySelectorAll('a, button, [role=button]')).some((el) => visible(el) && /log out|logout|sign out/i.test(el.innerText || el.getAttribute('aria-label') || ''));
            const profileLike = Array.from(document.querySelectorAll('img, button, a, [role=button], [aria-label]')).some((el) => visible(el) && /profile|account|avatar|dashboard|my account|settings/i.test(`${el.innerText || ''} ${el.getAttribute('aria-label') || ''} ${el.className || ''}`));
            const dashboardLike = /dashboard|my account|profile|account settings|welcome back|logout|log out|sign out/.test(body);
            return {url: location.href, storageKeys: keys, loginFields, logoutLike, profileLike, dashboardLike};
        }"""
    )
    session_cookie_names = [cookie["name"].lower() for cookie in cookies if re.search(r"session|auth|token|jwt|sid|access|refresh", cookie["name"], re.I)]
    return {
        "url": storage["url"],
        "cookie_count": len(cookies),
        "session_cookie_names": session_cookie_names,
        "storage_keys": storage["storageKeys"],
        "login_fields": storage["loginFields"],
        "logout_like": storage["logoutLike"],
        "profile_like": storage["profileLike"],
        "dashboard_like": storage["dashboardLike"],
    }


def _score_success(before: dict, after: dict) -> dict:
    signals: list[str] = []
    if after["url"] != before["url"]:
        signals.append("URL changed after sign in")
    if after["logout_like"]:
        signals.append("Logout option appeared")
    if after["profile_like"]:
        signals.append("Profile or account area appeared")
    if after["dashboard_like"]:
        signals.append("Authenticated page content appeared")
    if before["login_fields"] > 0 and after["login_fields"] == 0:
        signals.append("Login form disappeared")
    if len(after["session_cookie_names"]) > len(before["session_cookie_names"]):
        signals.append("Session cookie was created")
    if _has_auth_storage(after["storage_keys"]) and not _has_auth_storage(before["storage_keys"]):
        signals.append("Browser session storage was created")

    strong = any(signal in signals for signal in ["Logout option appeared", "Profile or account area appeared", "Authenticated page content appeared"])
    session_created = any(signal in signals for signal in ["Session cookie was created", "Browser session storage was created"])
    login_form_disappeared = "Login form disappeared" in signals
    url_changed = "URL changed after sign in" in signals
    credentials_accepted = login_form_disappeared and (url_changed or session_created)
    authenticated = strong or session_created or credentials_accepted or len(signals) >= 3
    return {"authenticated": authenticated, "signals": signals}


def _has_auth_storage(keys: list[str]) -> bool:
    return any(re.search(r"auth|token|jwt|session|user|access|refresh", key, re.I) for key in keys)


async def _visible_failure_reason(page: Page) -> str | None:
    text = ""
    try:
        text = (await page.locator("body").inner_text(timeout=5000)).lower()
    except Exception:
        return None
    if re.search(r"captcha|recaptcha|verify you are human|robot", text):
        return "CAPTCHA detected"
    if re.search(r"two-factor|2fa|multi-factor|mfa|verification code|one-time code|otp", text):
        return "Multi-factor authentication required"
    if re.search(r"invalid|incorrect|wrong password|try again|not match|failed to sign in|credentials", text):
        return "Invalid credentials"
    if re.search(r"blocked|too many attempts|temporarily locked|suspicious", text):
        return "Website prevented automated login"
    modal = page.locator("[role=dialog], .modal, [class*=modal], [class*=popup]").first
    try:
        if await modal.count() and await modal.is_visible(timeout=1000):
            modal_text = (await modal.inner_text(timeout=1000)).lower()
            if not re.search(r"welcome|success|profile|account", modal_text):
                return "Unexpected modal blocking interaction"
    except Exception:
        pass
    return None


async def _detect_blockers(page: Page) -> str | None:
    text = ""
    try:
        text = (await page.locator("body").inner_text(timeout=5000)).lower()
    except Exception:
        return None
    if re.search(r"captcha|recaptcha|verify you are human|robot", text):
        return "CAPTCHA detected"
    if re.search(r"two-factor|2fa|multi-factor|mfa|verification code|one-time code|otp", text):
        return "Multi-factor authentication required"
    return None


def _reason_code(reason: str) -> str:
    return {
        "Invalid credentials": "invalid_credentials",
        "Login form not found": "login_form_not_found",
        "Submit button not clickable": "submit_button_not_clickable",
        "Authentication timeout": "authentication_timeout",
        "Multi-factor authentication required": "mfa_required",
        "CAPTCHA detected": "captcha_detected",
        "Unexpected modal blocking interaction": "unexpected_modal",
        "Website prevented automated login": "automation_prevented",
    }.get(reason, "authentication_incomplete")


def _result(
    mode: str,
    authenticated: bool,
    reason: str,
    final_url: str | None = None,
    reason_code: str | None = None,
    signals: list[str] | None = None,
    debug: list[str] | None = None,
) -> dict:
    result = {
        "mode": mode,
        "authenticated": authenticated,
        "reason": reason,
        "reason_code": reason_code or _reason_code(reason),
        "final_url": final_url,
        "signals": signals or [],
    }
    logger.info("Authentication result: %s", {**result, "debug": debug or []})
    return result
