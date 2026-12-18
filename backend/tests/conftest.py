import os

# Must be set before the app is imported: auth_utils refuses short secrets
os.environ["JWT_SECRET"] = "test-secret-not-for-production-0123456789abcdef"
os.environ.setdefault("GROQ_API_KEY", "test-key")

import pytest  # noqa: E402

from rate_limit import limiter  # noqa: E402


@pytest.fixture(autouse=True)
def _rate_limits_off_by_default():
    """Most tests log in and call the AI many times from one address.

    Rate limiting is switched off for them; test_rate_limit.py turns it on.
    """
    limiter.enabled = False
    yield
    limiter.enabled = True
    limiter.reset()
