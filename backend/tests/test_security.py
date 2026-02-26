from app.core.security import create_access_token, create_refresh_token, decode_token


def test_access_token_contains_expected_claims():
    token = create_access_token("user-id", {"role": "citizen"})
    payload = decode_token(token)
    assert payload is not None
    assert payload["sub"] == "user-id"
    assert payload["type"] == "access"
    assert payload["role"] == "citizen"


def test_refresh_token_contains_jti():
    token, jti, _ = create_refresh_token("user-id")
    payload = decode_token(token)
    assert payload is not None
    assert payload["sub"] == "user-id"
    assert payload["type"] == "refresh"
    assert payload["jti"] == jti
