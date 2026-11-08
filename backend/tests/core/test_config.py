import pytest
from pydantic import ValidationError

from app.core.config import Settings


# Comma-separated CORS origins become a list.
def test_cors_origins_are_split() -> None:
    settings = Settings(cors_origins="http://a.test, http://b.test")

    assert settings.cors_origin_list == ["http://a.test", "http://b.test"]


# Staging and production refuse the default JWT secret.
@pytest.mark.parametrize("env", ["staging", "production"])
def test_deployed_env_rejects_default_jwt_secret(env: str) -> None:
    with pytest.raises(ValidationError):
        Settings(app_env=env, jwt_secret="dev-only-change-me")
