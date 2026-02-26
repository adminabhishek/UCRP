from app.core.config import Settings


def test_allowed_origins_json_array_parsing():
    settings = Settings(
        ALLOWED_ORIGINS='["http://localhost:3000","http://localhost:5173"]'
    )
    assert settings.ALLOWED_ORIGINS == ["http://localhost:3000", "http://localhost:5173"]


def test_trusted_hosts_csv_parsing():
    settings = Settings(TRUSTED_HOSTS="localhost,127.0.0.1")
    assert settings.TRUSTED_HOSTS == ["localhost", "127.0.0.1"]
