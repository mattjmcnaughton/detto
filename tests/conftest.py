"""Shared pytest configuration."""

import pytest


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    # Empty test tiers (integration, e2e) pass until they get their first test.
    if exitstatus == pytest.ExitCode.NO_TESTS_COLLECTED:
        session.exitstatus = pytest.ExitCode.OK
