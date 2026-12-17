import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _fresh_pin_guard():
    """Tests that check wrong PINs on purpose shouldn't lock the next test out (3.9.1 lockout)."""
    from paddesk import server
    server.GUARD.unlock()
    yield
