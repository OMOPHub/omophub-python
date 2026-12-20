"""FHIR client interop helpers for the OMOPHub FHIR Terminology Service.

These helpers make it easy to point an external FHIR client library
(`fhirpy`, `fhir.resources`, or any httpx-based client) at OMOPHub's
FHIR endpoint. None of the optional FHIR client libraries are required
dependencies of the SDK; import errors are raised lazily when the
helper is actually called.

Example:
    >>> from omophub.fhir_interop import get_fhirpy_client
    >>> fhir = get_fhirpy_client("oh_xxxxxxxxx")
    >>> bundle = fhir.resources("CodeSystem").search(
    ...     url="http://snomed.info/sct"
    ... ).fetch()
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any, Literal

if TYPE_CHECKING:
    FhirVersion = Literal["r4", "r4b", "r5", "r6"]

_FHIR_BASE = "https://fhir.omophub.com/fhir"


def get_fhir_server_url(version: FhirVersion = "r4") -> str:
    """Return the OMOPHub FHIR Terminology Service base URL.

    Args:
        version: FHIR version prefix - one of ``"r4"`` (default),
                 ``"r4b"``, ``"r5"``, or ``"r6"``.

    Returns:
        Full base URL, e.g. ``"https://fhir.omophub.com/fhir/r4"``.
    """
    return f"{_FHIR_BASE}/{version}"


def get_fhirpy_client(
    api_key: str, version: FhirVersion = "r4", *, vocab_release: str | None = None
) -> Any:
    """Return a ``fhirpy.SyncFHIRClient`` pre-configured for OMOPHub.

    Requires the ``fhirpy`` package. Install with::

        pip install omophub[fhirpy]

    Args:
        api_key: OMOPHub API key (``oh_...``).
        version: FHIR version prefix.
        vocab_release: Optional OMOP vocabulary release.

    Returns:
        A ``SyncFHIRClient`` instance pointed at OMOPHub with the
        ``Authorization: Bearer <api_key>`` header pre-attached.

    Raises:
        ImportError: if ``fhirpy`` is not installed.
    """
    try:
        # `fhirpy` is an optional extra; mypy's per-module caching means
        # only one of the two conditional imports in this file is flagged
        # with `import-not-found`, depending on order, so we silence both
        # and pair with `unused-ignore` to keep `warn_unused_ignores` happy.
        from fhirpy import (  # type: ignore[import-not-found, unused-ignore]
            SyncFHIRClient,
        )
    except ImportError as e:  # pragma: no cover - import guard
        raise ImportError(
            "fhirpy is required for FHIR client interop. "
            "Install with: pip install omophub[fhirpy]"
        ) from e
    return SyncFHIRClient(
        url=get_fhir_server_url(version),
        authorization=f"Bearer {api_key}",
        extra_headers={"X-Vocab-Release": vocab_release} if vocab_release else None,
    )


def get_async_fhirpy_client(
    api_key: str, version: FhirVersion = "r4", *, vocab_release: str | None = None
) -> Any:
    """Return a ``fhirpy.AsyncFHIRClient`` pre-configured for OMOPHub.

    Async counterpart of :func:`get_fhirpy_client`. Same install hint.
    """
    try:
        from fhirpy import (  # type: ignore[import-not-found, unused-ignore]
            AsyncFHIRClient,
        )
    except ImportError as e:  # pragma: no cover - import guard
        raise ImportError(
            "fhirpy is required for FHIR client interop. "
            "Install with: pip install omophub[fhirpy]"
        ) from e
    return AsyncFHIRClient(
        url=get_fhir_server_url(version),
        authorization=f"Bearer {api_key}",
        extra_headers={"X-Vocab-Release": vocab_release} if vocab_release else None,
    )


_CONTAINS_PROPERTY = "http://hl7.org/fhir/5.0/StructureDefinition/extension-ValueSet.expansion.contains.property"


def _objects(value: object) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


def fhir_expansion_properties(entry: dict[str, Any]) -> list[dict[str, Any]]:
    """Read one ValueSet.expansion.contains entry as native R5 properties, including R4 extensions."""
    native = _objects(entry.get("property"))
    if native:
        return native
    properties = []
    for ext in _objects(entry.get("extension")):
        if ext.get("url") != _CONTAINS_PROPERTY:
            continue
        parts = _objects(ext.get("extension"))
        code = next((p.get("valueCode") for p in parts if p.get("url") == "code"), None)
        value = next((p for p in parts if p.get("url") in ("value", "value[x]")), {})
        key = next((k for k in value if re.match(r"value[A-Z]", k)), None)
        if isinstance(code, str) and code and key and value[key] is not None:
            properties.append({"code": code, key: value[key]})
    return properties


def fhir_concept_map_reference(match: dict[str, Any]) -> dict[str, str] | None:
    """Read a $translate match's map URL and optional map version independently of Coding.version."""
    refs = [
        p
        for p in _objects(match.get("part"))
        if p.get("name") in ("source", "originMap")
    ]
    if len(refs) != 1:
        return None
    ref = refs[0].get("valueUri", refs[0].get("valueCanonical"))
    if not isinstance(ref, str):
        return None
    if re.fullmatch(r"#[^|#\s]+", ref):
        return {"url": ref}
    parsed = re.fullmatch(r"([^|#\s]+)(?:\|([^|#\s]+))?(#[^|#\s]+)?", ref)
    if not parsed:
        return None
    base, version, fragment = parsed.groups()
    url = base + (fragment or "")
    return {"url": url, "version": version} if version else {"url": url}


__all__ = [
    "fhir_concept_map_reference",
    "fhir_expansion_properties",
    "get_async_fhirpy_client",
    "get_fhir_server_url",
    "get_fhirpy_client",
]
