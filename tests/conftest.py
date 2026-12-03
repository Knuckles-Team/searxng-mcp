import pytest


def pytest_configure(config):
    """Register custom markers for the test suite."""
    config.addinivalue_line(
        "markers",
        "concept(name): Marker to associate a test with a specific codebase concept ID for traceability.",
    )
    config.addinivalue_line(
        "markers", "spec(id): bind a test to a spec requirement row."
    )


@pytest.fixture(autouse=True)
def _connector_argv(monkeypatch):
    """The server parses ``sys.argv``; keep pytest's own options out of it."""
    monkeypatch.setattr("sys.argv", ["searxng-mcp"])
