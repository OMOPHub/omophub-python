"""
OMOPHub Python SDK.

A Python client for the OMOPHub Medical Vocabulary API.

Example:
    >>> import omophub
    >>> client = omophub.OMOPHub(api_key="oh_xxxxxxxxx")
    >>> concept = client.concepts.get(201826)
    >>> print(concept["concept_name"])
    "Type 2 diabetes mellitus"

Async Example:
    >>> import omophub
    >>> async with omophub.AsyncOMOPHub(api_key="oh_xxx") as client:
    ...     concept = await client.concepts.get(201826)
"""

import sys
from types import ModuleType

from . import _config
from ._client import AsyncOMOPHub, OMOPHub
from ._config import api_url, max_retries, timeout
from ._exceptions import (
    APIError,
    AuthenticationError,
    ConnectionError,
    NotFoundError,
    OMOPHubError,
    RateLimitError,
    ResponseError,
    ServerError,
    TimeoutError,
    ValidationError,
)
from ._version import __version__
from .fhir_interop import (
    fhir_concept_map_reference,
    fhir_expansion_properties,
    get_async_fhirpy_client,
    get_fhir_server_url,
    get_fhirpy_client,
)

# Re-export commonly used types
from .types import (
    Ancestor,
    BatchConceptResult,
    Concept,
    ConceptSummary,
    Descendant,
    Domain,
    DomainStats,
    HierarchySummary,
    Mapping,
    MappingQuality,
    MappingSummary,
    PaginationMeta,
    Relationship,
    RelationshipType,
    SearchFacets,
    SearchResult,
    Suggestion,
    Vocabulary,
    VocabularyStats,
)


class _OMOPHubModule(ModuleType):
    """Keep the writable package attribute in sync with client configuration."""

    @property
    def api_key(self) -> str | None:
        return _config.resolve_api_key()

    @api_key.setter
    def api_key(self, value: str | None) -> None:
        _config.api_key = value

    @api_key.deleter
    def api_key(self) -> None:
        _config.api_key = None


# A plain module attribute would shadow the environment after assigning None.
api_key: str | None = None
sys.modules[__name__].__class__ = _OMOPHubModule

__all__ = [
    "APIError",
    "Ancestor",
    "AsyncOMOPHub",
    "AuthenticationError",
    "BatchConceptResult",
    # Types
    "Concept",
    "ConceptSummary",
    "ConnectionError",
    "Descendant",
    "Domain",
    "DomainStats",
    "HierarchySummary",
    "Mapping",
    "MappingQuality",
    "MappingSummary",
    "NotFoundError",
    # Clients
    "OMOPHub",
    # Exceptions
    "OMOPHubError",
    "PaginationMeta",
    "RateLimitError",
    "Relationship",
    "RelationshipType",
    "ResponseError",
    "SearchFacets",
    "SearchResult",
    "ServerError",
    "Suggestion",
    "TimeoutError",
    "ValidationError",
    "Vocabulary",
    "VocabularyStats",
    # Version
    "__version__",
    # Configuration
    "api_key",
    "api_url",
    # FHIR interop helpers
    "fhir_concept_map_reference",
    "fhir_expansion_properties",
    "get_async_fhirpy_client",
    "get_fhir_server_url",
    "get_fhirpy_client",
    "max_retries",
    "timeout",
]
