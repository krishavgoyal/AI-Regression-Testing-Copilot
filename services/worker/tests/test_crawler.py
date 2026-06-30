from app.engine.crawler import AutonomousCrawler


def test_normalize_removes_fragments_and_trailing_slash():
    crawler = AutonomousCrawler(max_pages=1, max_depth=1)
    assert crawler._normalize("https://example.com/docs/#intro") == "https://example.com/docs"


def test_exclusion_uses_user_supplied_patterns_only():
    crawler = AutonomousCrawler(max_pages=1, max_depth=1)
    assert crawler._excluded("https://example.com/admin", ["admin"])
    assert not crawler._excluded("https://example.com/public", ["admin"])
