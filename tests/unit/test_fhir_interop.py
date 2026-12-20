"""Tests for the FHIR client interop helpers."""

from __future__ import annotations

import json
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

import pytest


class TestGetFhirServerUrl:
    """``get_fhir_server_url`` returns the right base URL per FHIR version."""

    def test_default_r4(self) -> None:
        from omophub.fhir_interop import get_fhir_server_url

        assert get_fhir_server_url() == "https://fhir.omophub.com/fhir/r4"

    @pytest.mark.parametrize(
        "version,expected",
        [
            ("r4", "https://fhir.omophub.com/fhir/r4"),
            ("r4b", "https://fhir.omophub.com/fhir/r4b"),
            ("r5", "https://fhir.omophub.com/fhir/r5"),
            ("r6", "https://fhir.omophub.com/fhir/r6"),
        ],
    )
    def test_each_version(self, version: str, expected: str) -> None:
        from omophub.fhir_interop import get_fhir_server_url

        assert get_fhir_server_url(version) == expected  # type: ignore[arg-type]


class TestGetFhirpyClient:
    """``get_fhirpy_client`` is lazy and raises ImportError when missing."""

    def test_missing_fhirpy_raises_import_error(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """When ``fhirpy`` is not installed, we raise with an install hint."""
        # Ensure any cached import is cleared.
        monkeypatch.setitem(sys.modules, "fhirpy", None)
        from omophub.fhir_interop import get_fhirpy_client

        with pytest.raises(ImportError, match="pip install omophub\\[fhirpy\\]"):
            get_fhirpy_client("oh_test")

    def test_returns_sync_client_with_auth(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """When ``fhirpy`` is available, the stub is called with the right URL."""
        captured: dict[str, object] = {}

        def _fake_sync_client(
            *, url: str, authorization: str, extra_headers: dict[str, str] | None = None
        ) -> SimpleNamespace:
            assert extra_headers is None
            captured["url"] = url
            captured["authorization"] = authorization
            return SimpleNamespace(url=url, authorization=authorization)

        fake_module = ModuleType("fhirpy")
        fake_module.SyncFHIRClient = _fake_sync_client  # type: ignore[attr-defined]
        monkeypatch.setitem(sys.modules, "fhirpy", fake_module)

        from omophub.fhir_interop import get_fhirpy_client

        client = get_fhirpy_client("oh_abc", "r5")

        assert captured == {
            "url": "https://fhir.omophub.com/fhir/r5",
            "authorization": "Bearer oh_abc",
        }
        assert client.url == "https://fhir.omophub.com/fhir/r5"

    def test_async_variant(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """``get_async_fhirpy_client`` wires the async constructor similarly."""
        captured: dict[str, object] = {}

        def _fake_async_client(
            *, url: str, authorization: str, extra_headers: dict[str, str] | None = None
        ) -> SimpleNamespace:
            assert extra_headers is None
            captured["url"] = url
            captured["authorization"] = authorization
            return SimpleNamespace(url=url, authorization=authorization)

        fake_module = ModuleType("fhirpy")
        fake_module.AsyncFHIRClient = _fake_async_client  # type: ignore[attr-defined]
        monkeypatch.setitem(sys.modules, "fhirpy", fake_module)

        from omophub.fhir_interop import get_async_fhirpy_client

        get_async_fhirpy_client("oh_abc")

        assert captured == {
            "url": "https://fhir.omophub.com/fhir/r4",
            "authorization": "Bearer oh_abc",
        }


class TestOMOPHubFhirServerUrlProperty:
    """``OMOPHub.fhir_server_url`` returns the r4 base URL."""

    def test_sync_property(self) -> None:
        from omophub import OMOPHub

        client = OMOPHub(api_key="oh_test")
        try:
            assert client.fhir_server_url == "https://fhir.omophub.com/fhir/r4"
        finally:
            client.close()

    def test_async_property(self) -> None:
        from omophub import AsyncOMOPHub

        client = AsyncOMOPHub(api_key="oh_test")
        assert client.fhir_server_url == "https://fhir.omophub.com/fhir/r4"


def test_fhirpy_release_header(monkeypatch: pytest.MonkeyPatch) -> None:
    from omophub.fhir_interop import get_async_fhirpy_client, get_fhirpy_client

    fake = SimpleNamespace(SyncFHIRClient=dict, AsyncFHIRClient=dict)
    monkeypatch.setitem(sys.modules, "fhirpy", fake)
    for create in (get_fhirpy_client, get_async_fhirpy_client):
        config = create("oh_test", "r5", vocab_release="2024.2")
        assert config["extra_headers"] == {"X-Vocab-Release": "2024.2"}
        assert config["url"].endswith("/r5")


@pytest.mark.parametrize(
    ("text_key", "date_key"),
    [("valueCode", "valueDate"), ("valueString", "valueDateTime")],
)
def test_raw_lookup_preserves_properties_and_display(
    monkeypatch: pytest.MonkeyPatch, text_key: str, date_key: str
) -> None:
    """Exercise the optional client's real request builder and JSON decoder."""
    pytest.importorskip("fhirpy")
    requests = pytest.importorskip("requests")
    from omophub.fhir_interop import get_fhirpy_client

    def prop(code: str, key: str, value: object) -> dict[str, object]:
        return {
            "name": "property",
            "part": [
                {"name": "code", "valueCode": code},
                {"name": "value", key: value},
            ],
        }

    payload = {
        "resourceType": "Parameters",
        "parameter": [
            prop("vocabulary-id", text_key, "TEST"),
            prop("valid-start-date", date_key, "2024-01-01"),
            prop("valid-end-date", date_key, "2099-12-31"),
            prop("Maps to", "valueCoding", {"system": "urn:test", "code": "123"}),
            prop("Maps to", "valueCoding", {"system": "urn:test", "code": "456"}),
            {"name": "display", "valueString": "Example"},
        ],
    }

    transport = Mock(
        return_value=SimpleNamespace(
            status_code=200, content=json.dumps(payload).encode()
        )
    )
    monkeypatch.setattr(requests.sessions.Session, "send", transport)
    client = get_fhirpy_client("oh_test", "r5", vocab_release="2024.2")
    params = {"system": "http://example.org", "code": "001"}
    result = client.execute("CodeSystem/$lookup", method="GET", params=params)
    transport.assert_called_once()
    request = transport.call_args.args[0]
    url = urlsplit(request.url)
    assert url.path == "/fhir/r5/CodeSystem/$lookup"
    assert parse_qs(url.query) == {key: [value] for key, value in params.items()}
    assert request.headers["X-Vocab-Release"] == "2024.2"
    assert result == payload


def test_expansion_properties_preserve_repeated_typed_values() -> None:
    from omophub import fhir_expansion_properties

    def prop(**value: object) -> dict[str, object]:
        return {
            "url": "http://hl7.org/fhir/5.0/StructureDefinition/extension-ValueSet.expansion.contains.property",
            "extension": [
                {"url": "value", **value},
                {"url": "code", "valueCode": "example"},
            ],
        }

    ext = [
        {"url": "other"},
        prop(valueBoolean=False),
        prop(valueInteger=0),
        prop(valueCoding={"code": "001"}),
        prop(),
    ]
    expected = [
        {"code": "example", "valueBoolean": False},
        {"code": "example", "valueInteger": 0},
        {"code": "example", "valueCoding": {"code": "001"}},
    ]
    assert fhir_expansion_properties({"extension": ext}) == expected
    assert (
        fhir_expansion_properties({"property": expected, "extension": ext}) == expected
    )
    assert fhir_expansion_properties({}) == []


@pytest.mark.parametrize("name", ["source", "originMap"])
def test_match_map_version_is_independent_of_coding_version(name: str) -> None:
    from omophub import fhir_concept_map_reference

    url = "http://hl7.org/fhir/uv/omop/ConceptMap/EncounterAdmitSource"
    coding = {"name": "concept", "valueCoding": {"version": "20240830"}}
    bare = {"name": name, "valueUri": url}
    versioned = {"name": name, "valueUri": url + "|2.0.0"}
    assert fhir_concept_map_reference({"part": [coding, versioned]}) == {
        "url": url,
        "version": "2.0.0",
    }
    contained = {"name": name, "valueCanonical": "#map"}
    assert fhir_concept_map_reference({"part": [contained]}) == {"url": "#map"}
    assert (
        fhir_concept_map_reference({"part": [{"name": name, "valueCanonical": "#"}]})
        is None
    )
    fragment = {"name": name, "valueCanonical": url + "|2.0.0#group"}
    assert fhir_concept_map_reference({"part": [fragment]}) == {
        "url": url + "#group",
        "version": "2.0.0",
    }
    assert fhir_concept_map_reference({"part": [bare]}) == {"url": url}
    assert fhir_concept_map_reference(
        {"part": [{"name": name, "valueCanonical": url + "|20240830"}]}
    ) == {"url": url, "version": "20240830"}
    assert fhir_concept_map_reference({"part": [coding]}) is None
    assert fhir_concept_map_reference({"part": [bare, versioned]}) is None
    assert (
        fhir_concept_map_reference({"part": [{"name": name, "valueUri": url + "|a|b"}]})
        is None
    )
