import pytest
from cachelib import FileSystemCache

from client_app.app import create_app


@pytest.fixture
def app(tmp_path):
    return create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "client-test-secret",
            "SESSION_TYPE": "cachelib",
            "SESSION_CACHELIB": FileSystemCache(str(tmp_path / "sessions")),
            "WTF_CSRF_ENABLED": True,
        }
    )


@pytest.fixture
def client(app):
    return app.test_client()