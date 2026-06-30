from dataclasses import dataclass, field
from enum import Enum


class Severity(str, Enum):
    critical = "critical"
    high = "high"
    medium = "medium"
    low = "low"


@dataclass
class AuthInput:
    test_email: str | None = None
    test_username: str | None = None
    test_password: str | None = None
    otp_placeholder: str | None = None
    authentication_url: str | None = None


@dataclass
class PageInventory:
    url: str
    title: str
    links: list[str] = field(default_factory=list)
    buttons: list[str] = field(default_factory=list)
    forms: list[dict] = field(default_factory=list)
    images: list[dict] = field(default_factory=list)
    tables: int = 0
    menus: list[str] = field(default_factory=list)
    search_inputs: int = 0
    console_errors: list[str] = field(default_factory=list)
    network_failures: list[dict] = field(default_factory=list)
    screenshot_path: str | None = None
    # Full-page screenshot captured for EVERY visited page (coverage evidence).
    full_screenshot_path: str | None = None
    # "ok" when the page looked healthy, "issues" when findings were raised.
    status: str = "ok"
    # Record of every search/chat interaction we performed on the page, each with
    # its own screenshot — proof the feature was exercised and what came back.
    interactions: list[dict] = field(default_factory=list)


@dataclass
class BugFinding:
    severity: Severity
    title: str
    description: str
    expected_behavior: str
    actual_behavior: str
    steps_to_reproduce: list[str]
    recommendation: str
    evidence: dict


@dataclass
class TestPlan:
    objective: str
    flows: list[dict]
    risks: list[str]
