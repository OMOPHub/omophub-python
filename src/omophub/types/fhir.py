"""FHIR Resolver type definitions."""

from __future__ import annotations

from typing import Any, Protocol, TypedDict, runtime_checkable

from typing_extensions import NotRequired

from .common import ResponseMeta  # noqa: TC001 - used by get_type_hints at runtime


class ResolvedConcept(TypedDict):
    """Concept shape returned by the FHIR resolver."""

    concept_id: int
    concept_name: str
    concept_code: str
    vocabulary_id: str
    domain_id: str
    concept_class_id: str
    standard_concept: str | None


class RecommendedConceptOutput(TypedDict):
    """Phoebe recommendation returned when include_recommendations is true."""

    concept_id: int
    concept_name: str
    vocabulary_id: str
    domain_id: str
    concept_class_id: str
    standard_concept: str | None
    relationship_id: str


class FhirResolution(TypedDict):
    """The ``resolution`` block inside a single-resolve response."""

    vocabulary_id: str | None
    source_concept: ResolvedConcept
    standard_concept: ResolvedConcept
    # Value concept for composite source concepts decomposed via the
    # ``Maps to value`` relationship (HL7 FHIR-to-OMOP IG Value-as-Concept
    # pattern). Present only when the source has a ``Maps to value`` target.
    value_as_concept: NotRequired[ResolvedConcept]
    value_target_field: NotRequired[str]
    resolution_reason: NotRequired[str]
    mapping_type: str
    target_table: str | None
    domain_resource_alignment: str
    relationship_id: NotRequired[str]
    similarity_score: NotRequired[float]
    alignment_note: NotRequired[str]
    mapping_quality: NotRequired[str]
    quality_note: NotRequired[str]
    alternative_standard_concepts: NotRequired[list[ResolvedConcept]]
    recommendations: NotRequired[list[RecommendedConceptOutput]]
    # Set when a FHIR administrative code resolved via an IG ConceptMap
    # (e.g. ``GenderClass``); ``mapping_note`` carries any advisory.
    concept_map_id: NotRequired[str]
    mapping_note: NotRequired[str]


class FhirResolveResult(TypedDict):
    """Response from ``POST /v1/fhir/resolve``."""

    meta: NotRequired[ResponseMeta]
    input: dict[str, Any]
    resolution: FhirResolution


class FhirBatchSummary(TypedDict):
    """Summary block inside a batch-resolve response."""

    total: int
    resolved: int
    failed: int


class FhirBatchResult(TypedDict):
    """Response from ``POST /v1/fhir/resolve/batch``."""

    meta: NotRequired[ResponseMeta]
    results: list[dict[str, Any]]
    summary: FhirBatchSummary


class FhirSelection(TypedDict):
    """Why contextual selection chose a candidate and the hierarchy evidence used."""

    reason: str
    hierarchy: str


class FhirCodeableConceptResult(TypedDict):
    """Response from ``POST /v1/fhir/resolve/codeable-concept``."""

    meta: NotRequired[ResponseMeta]
    input: dict[str, Any]
    selection: NotRequired[FhirSelection]
    best_match: FhirResolveResult | None
    alternatives: list[FhirResolveResult]
    unresolved: list[dict[str, Any]]


class Coding(TypedDict, total=False):
    """Lightweight FHIR ``Coding`` input type.

    Structurally compatible with ``fhir.resources.Coding`` and ``fhirpy``
    coding objects. Accepted anywhere the resolver takes a ``coding=`` input.
    """

    system: str
    code: str
    display: str
    version: str
    user_selected: bool


class CodeableConcept(TypedDict, total=False):
    """Lightweight FHIR ``CodeableConcept`` input type."""

    coding: list[Coding]
    text: str


@runtime_checkable
class CodingLike(Protocol):
    """Structural protocol for any object exposing ``system`` and ``code``.

    Lets the resolver accept ``fhir.resources.Coding``, ``fhirpy`` codings,
    or any user-defined class with ``system``/``code`` attributes without
    taking a hard dependency on those libraries.
    """

    system: str | None
    code: str | None


@runtime_checkable
class CodeableConceptLike(Protocol):
    """Structural protocol for any object exposing ``coding`` and ``text``."""

    coding: list[Any] | None
    text: str | None
