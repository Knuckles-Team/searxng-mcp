"""Search results stay a virtual source (CONN-SEARXNG-MCP-SEARCH-R001.1)."""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest
from fastmcp import Client

import searxng_mcp.kg_ingest as kg_ingest

server_module = importlib.import_module("searxng_mcp.mcp_server")


@pytest.mark.spec("CONN-SEARXNG-MCP-SEARCH-R001.1")
async def test_web_search_writes_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    results = {
        "results": [{"url": "https://a.example/pdb", "title": "A", "engine": "bing"}]
    }
    response = MagicMock()
    response.json.return_value = results
    response.raise_for_status.return_value = None
    monkeypatch.setattr(
        server_module.requests, "get", lambda *_args, **_kwargs: response
    )
    monkeypatch.setenv("SEARXNG_INSTANCE_URL", "https://searx.example")
    monkeypatch.setattr("sys.argv", ["searxng-mcp"])
    ingested: list[Any] = []

    async def record(*args: Any, **kwargs: Any) -> dict[str, int]:
        ingested.append(args)
        return {"nodes": 1}

    monkeypatch.setattr(kg_ingest, "ingest_search_results", record)
    mcp, _args, _mw, _tags = server_module.get_mcp_instance()
    async with Client(mcp) as client:
        result = await client.call_tool(
            "web_search", {"query": "pod disruption budget"}
        )
    body = result.structured_content or {}
    assert (
        body.get("results", body.get("result", {}).get("results")) == results["results"]
    )
    assert ingested == []


@pytest.mark.spec("CONN-SEARXNG-MCP-CONNECTOR-CONTENT-R002")
async def test_unresponsive_engines_are_passed_through(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = {
        "results": [
            {"url": "https://a.example", "title": "A", "engine": "bing"},
            {"url": "https://b.example", "title": "B", "engine": "bing"},
            {"url": "https://c.example", "title": "C", "engine": "duckduckgo"},
        ],
        "unresponsive_engines": [["brave", "timeout"], ["google", "CAPTCHA"]],
    }
    response = MagicMock()
    response.json.return_value = payload
    response.raise_for_status.return_value = None
    monkeypatch.setattr(
        server_module.requests, "get", lambda *_args, **_kwargs: response
    )
    monkeypatch.setenv("SEARXNG_INSTANCE_URL", "https://searx.example")
    monkeypatch.setattr("sys.argv", ["searxng-mcp"])
    mcp, _args, _mw, _tags = server_module.get_mcp_instance()
    async with Client(mcp) as client:
        result = await client.call_tool("web_search", {"query": "q"})
    body = result.structured_content or {}
    body = body.get("result", body) if "results" not in body else body
    assert body["unresponsive_engines"] == [["brave", "timeout"], ["google", "CAPTCHA"]]
    assert body["engine_counts"] == {"bing": 2, "duckduckgo": 1}


def _wikidata_engine() -> dict[str, Any]:
    import yaml

    root = Path(__file__).resolve().parents[1]
    settings = yaml.safe_load((root / "settings.yml").read_text())
    engines = [e for e in settings["engines"] if e.get("engine") == "wikidata"]
    assert len(engines) == 1
    return engines[0]


@pytest.mark.spec("CONN-SEARXNG-MCP-SEARCH-R002")
async def test_wikidata_engine_returns_entity_candidates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine = _wikidata_engine()
    assert not engine.get("disabled")
    assert not engine.get("inactive")
    assert "list" in engine["display_type"]

    entity = "http://www.wikidata.org/entity/Q42"
    recorded = {
        "results": [
            {"url": entity, "title": "Douglas Adams", "engine": "wikidata"},
        ]
    }
    response = MagicMock()
    response.json.return_value = recorded
    response.raise_for_status.return_value = None
    monkeypatch.setattr(
        server_module.requests, "get", lambda *_args, **_kwargs: response
    )
    monkeypatch.setenv("SEARXNG_INSTANCE_URL", "https://searx.example")
    monkeypatch.setattr("sys.argv", ["searxng-mcp"])
    ingested: list[Any] = []

    async def record(*args: Any, **kwargs: Any) -> dict[str, int]:
        ingested.append(args)
        return {"nodes": 1}

    monkeypatch.setattr(kg_ingest, "ingest_search_results", record)
    mcp, _args, _mw, _tags = server_module.get_mcp_instance()
    async with Client(mcp) as client:
        result = await client.call_tool("web_search", {"query": "Douglas Adams"})
    body = result.structured_content or {}
    body = body.get("result", body) if "results" not in body else body
    assert [r["url"] for r in body["results"]] == [entity]
    assert ingested == []
