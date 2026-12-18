import pytest

from rate_limit import limiter


@pytest.fixture(autouse=True)
def _rate_limits_off_by_default():
    """Most tests log in and call the AI many times from one address.

    Rate limiting is switched off for them; test_rate_limit.py turns it on.
    """
    limiter.enabled = False
    yield
    limiter.enabled = True
    limiter.reset()
