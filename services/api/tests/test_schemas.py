from app.schemas.dtos import AuthConfig, TestRunCreate


def test_run_create_accepts_guest_scan():
    payload = TestRunCreate(target_url="https://example.com")
    assert str(payload.target_url) == "https://example.com/"
    assert payload.auth_config is None


def test_auth_config_is_dynamic_and_optional():
    auth = AuthConfig(test_email="qa@example.com", test_password="password123", authentication_url="https://example.com/login")
    assert auth.test_email == "qa@example.com"
    assert str(auth.authentication_url) == "https://example.com/login"
