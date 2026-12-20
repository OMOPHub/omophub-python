"""Search resource implementation."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Literal, TypedDict

from .._exceptions import ResponseError
from .._pagination import DEFAULT_PAGE_SIZE, paginate_async, paginate_sync
from .._validation import require_flags

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Iterator

    from .._request import AsyncRequest, Request
    from ..types.common import PaginationMeta
    from ..types.concept import Concept
    from ..types.search import (
        BulkSearchDefaults,
        BulkSearchInput,
        BulkSearchResponse,
        BulkSemanticSearchDefaults,
        BulkSemanticSearchInput,
        BulkSemanticSearchResponse,
        SearchResult,
        SemanticSearchResult,
        SimilarSearchResult,
        Suggestion,
    )


class BasicSearchParams(TypedDict, total=False):
    """Parameters for basic search."""

    query: str
    vocabulary_ids: list[str]
    domain_ids: list[str]
    concept_class_ids: list[str]
    standard_concept: str
    include_synonyms: bool
    include_invalid: bool
    min_score: float
    exact_match: bool
    page: int
    page_size: int
    sort_by: str
    sort_order: str


class AdvancedSearchParams(TypedDict, total=False):
    """Parameters for advanced search."""

    query: str
    vocabulary_ids: list[str]
    domain_ids: list[str]
    concept_class_ids: list[str]
    standard_concepts_only: bool
    include_invalid: bool
    relationship_filters: list[dict[str, Any]]
    date_range: dict[str, str]
    page: int
    page_size: int


def _read_suggestions(payload: Any) -> list[Suggestion]:
    """Read the suggestions out of an autocomplete payload.

    Autocomplete payloads have existed as both a bare list and an object with
    a `suggestions` key. Both are accepted.

    Anything else raises. This used to `return []`, which made a changed
    response indistinguishable from "no suggestions matched" - a caller saw an
    empty box and had no way to learn the SDK could no longer read the server.
    An empty list is a real answer and stays one; an unreadable payload is not.
    """
    if isinstance(payload, list):
        return payload

    if isinstance(payload, dict):
        suggestions = payload.get("suggestions")
        if isinstance(suggestions, list):
            return suggestions
        if suggestions is None:
            raise ResponseError(
                "autocomplete response has no 'suggestions' key "
                f"(keys: {sorted(payload)})",
                payload=payload,
            )
        raise ResponseError(
            "autocomplete 'suggestions' is "
            f"{type(suggestions).__name__}, expected list",
            payload=payload,
        )

    raise ResponseError(
        f"autocomplete response is {type(payload).__name__}, "
        "expected a list or an object with a 'suggestions' key",
        payload=payload,
    )


def _with_pagination(response: dict[str, Any]) -> SimilarSearchResult:
    """Attach the envelope's pagination to the similarity result.

    ``/v1/search/similar`` is paginated, but its pagination lives in the
    response envelope's ``meta`` while the results live in ``data``. Returning
    only ``data`` — as the plain ``post()`` helper does — left the caller with
    a ``page`` parameter and no way to tell whether another page existed.

    The pagination is added as a key on the returned result rather than
    changing its shape, so ``result["similar_concepts"]`` keeps working.
    """
    data = response.get("data", response)
    if not isinstance(data, dict):
        return data

    pagination = (response.get("meta") or {}).get("pagination")
    if pagination is not None:
        data = {**data, "pagination": pagination}
    return data  # type: ignore[return-value]


class Search:
    """Synchronous search resource."""

    def __init__(self, request: Request[Any]) -> None:
        self._request = request

    def basic(
        self,
        query: str,
        *,
        vocabulary_ids: list[str] | None = None,
        domain_ids: list[str] | None = None,
        concept_class_ids: list[str] | None = None,
        standard_concept: str | None = None,
        include_synonyms: bool = False,
        include_invalid: bool = False,
        min_score: float | None = None,
        exact_match: bool = False,
        page: int = 1,
        page_size: int = 20,
        sort_by: str | None = None,
        sort_order: str | None = None,
    ) -> dict[str, Any]:
        """Basic concept search.

        Args:
            query: Search query string
            vocabulary_ids: Filter by vocabulary IDs
            domain_ids: Filter by domain IDs
            concept_class_ids: Filter by concept class IDs
            standard_concept: Filter by standard concept ("S", "C", or None)
            include_synonyms: Search in synonyms
            include_invalid: Include invalid concepts
            min_score: Minimum relevance score
            exact_match: Require exact match
            page: Page number (1-based)
            page_size: Results per page
            sort_by: Sort field
            sort_order: Sort order ("asc" or "desc")

        Returns:
            Search results with pagination
        """
        require_flags(
            include_synonyms=include_synonyms,
            include_invalid=include_invalid,
            exact_match=exact_match,
        )
        params: dict[str, Any] = {
            "query": query,
            "page": page,
            "page_size": page_size,
        }
        if vocabulary_ids:
            params["vocabulary_ids"] = ",".join(vocabulary_ids)
        if domain_ids:
            params["domain_ids"] = ",".join(domain_ids)
        if concept_class_ids:
            params["concept_class_ids"] = ",".join(concept_class_ids)
        if standard_concept:
            params["standard_concept"] = standard_concept
        if include_synonyms:
            params["include_synonyms"] = "true"
        if include_invalid:
            params["include_invalid"] = "true"
        if min_score is not None:
            params["min_score"] = min_score
        if exact_match:
            params["exact_match"] = "true"
        if sort_by:
            params["sort_by"] = sort_by
        if sort_order:
            params["sort_order"] = sort_order

        return self._request.get("/search/concepts", params=params)

    def basic_iter(
        self,
        query: str,
        *,
        vocabulary_ids: list[str] | None = None,
        domain_ids: list[str] | None = None,
        concept_class_ids: list[str] | None = None,
        standard_concept: str | None = None,
        include_synonyms: bool = False,
        include_invalid: bool = False,
        min_score: float | None = None,
        exact_match: bool = False,
        page_size: int = DEFAULT_PAGE_SIZE,
        sort_by: str | None = None,
        sort_order: str | None = None,
    ) -> Iterator[Concept]:
        """Iterate through all search results with auto-pagination.

        Args:
            query: Search query string
            vocabulary_ids: Filter by vocabulary IDs
            domain_ids: Filter by domain IDs
            concept_class_ids: Filter by concept class IDs
            standard_concept: Filter by standard concept ("S", "C", or None)
            include_synonyms: Search in synonyms
            include_invalid: Include invalid concepts
            min_score: Minimum relevance score
            exact_match: Require exact match
            page_size: Results per page
            sort_by: Sort field
            sort_order: Sort order ("asc" or "desc")

        Yields:
            Individual concepts from all pages
        """

        require_flags(
            include_synonyms=include_synonyms,
            include_invalid=include_invalid,
            exact_match=exact_match,
        )

        def fetch_page(
            page: int, size: int
        ) -> tuple[list[Concept], PaginationMeta | None]:
            # Build params manually to use get_raw() for full response with meta
            params: dict[str, Any] = {
                "query": query,
                "page": page,
                "page_size": size,
            }
            if vocabulary_ids:
                params["vocabulary_ids"] = ",".join(vocabulary_ids)
            if domain_ids:
                params["domain_ids"] = ",".join(domain_ids)
            if concept_class_ids:
                params["concept_class_ids"] = ",".join(concept_class_ids)
            if standard_concept:
                params["standard_concept"] = standard_concept
            if include_synonyms:
                params["include_synonyms"] = "true"
            if include_invalid:
                params["include_invalid"] = "true"
            if min_score is not None:
                params["min_score"] = min_score
            if exact_match:
                params["exact_match"] = "true"
            if sort_by:
                params["sort_by"] = sort_by
            if sort_order:
                params["sort_order"] = sort_order

            # Use get_raw() to preserve pagination metadata
            result = self._request.get_raw("/search/concepts", params=params)

            # Extract concepts from 'data' field (may be list or dict with 'concepts')
            data = result.get("data", [])
            concepts = data.get("concepts", data) if isinstance(data, dict) else data
            meta = result.get("meta", {}).get("pagination")
            return concepts, meta

        yield from paginate_sync(fetch_page, page_size)

    def advanced(
        self,
        query: str,
        *,
        vocabulary_ids: list[str] | None = None,
        domain_ids: list[str] | None = None,
        concept_class_ids: list[str] | None = None,
        standard_concepts_only: bool = False,
        include_invalid: bool = False,
        relationship_filters: list[dict[str, Any]] | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> SearchResult:
        """Advanced concept search with facets.

        Args:
            query: Search query string
            vocabulary_ids: Filter by vocabulary IDs
            domain_ids: Filter by domain IDs
            concept_class_ids: Filter by concept class IDs
            standard_concepts_only: Only return standard concepts
            include_invalid: Include invalid concepts
            relationship_filters: Relationship-based filters
            page: Page number (1-based)
            page_size: Results per page

        Returns:
            Search results with facets and metadata
        """
        require_flags(
            standard_concepts_only=standard_concepts_only,
            include_invalid=include_invalid,
        )
        body: dict[str, Any] = {"query": query}
        if vocabulary_ids:
            body["vocabulary_ids"] = vocabulary_ids
        if domain_ids:
            body["domain_ids"] = domain_ids
        if concept_class_ids:
            body["concept_class_ids"] = concept_class_ids
        if standard_concepts_only:
            body["standard_concepts_only"] = True
        if include_invalid:
            body["include_invalid"] = True
        if relationship_filters:
            body["relationship_filters"] = relationship_filters
        if page != 1:
            body["page"] = page
        if page_size != 20:
            body["page_size"] = page_size

        return self._request.post("/search/advanced", json_data=body)

    def autocomplete(
        self,
        query: str,
        *,
        vocabulary_ids: list[str] | None = None,
        domain_ids: list[str] | None = None,
        domains: list[str] | None = None,
        page_size: int = 10,
    ) -> list[Suggestion]:
        """Get autocomplete suggestions.

        Args:
            query: Partial query string
            vocabulary_ids: Filter by vocabulary IDs
            domain_ids: Filter by domain IDs
            domains: Deprecated alias for ``domain_ids``
            page_size: Maximum suggestions to return

        Returns:
            Autocomplete suggestions
        """
        params: dict[str, Any] = {"query": query, "page_size": page_size}
        if vocabulary_ids:
            params["vocabulary_ids"] = ",".join(vocabulary_ids)
        selected_domains = domain_ids if domain_ids is not None else domains
        if selected_domains:
            params["domain_ids"] = ",".join(selected_domains)

        payload = self._request.get("/search/autocomplete", params=params)
        return _read_suggestions(payload)

    def semantic(
        self,
        query: str,
        *,
        vocabulary_ids: list[str] | None = None,
        domain_ids: list[str] | None = None,
        standard_concept: Literal["S", "C", "N"] | None = None,
        concept_class_id: str | None = None,
        threshold: float | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict[str, Any]:
        """Semantic concept search using neural embeddings.

        Args:
            query: Natural language search query
            vocabulary_ids: Filter by vocabulary IDs
            domain_ids: Filter by domain IDs
            standard_concept: Filter by standard concept flag ('S', 'C', or 'N')
            concept_class_id: Filter by concept class
            threshold: Minimum similarity threshold (0.0-1.0, default 0.5)
            page: Page number (1-based)
            page_size: Results per page (max 100)

        Returns:
            Semantic search results with similarity scores
        """
        params: dict[str, Any] = {"query": query, "page": page, "page_size": page_size}
        if vocabulary_ids:
            params["vocabulary_ids"] = ",".join(vocabulary_ids)
        if domain_ids:
            params["domain_ids"] = ",".join(domain_ids)
        if standard_concept:
            params["standard_concept"] = standard_concept
        if concept_class_id:
            params["concept_class_id"] = concept_class_id
        if threshold is not None:
            params["threshold"] = threshold

        return self._request.get("/search/semantic", params=params)

    def semantic_iter(
        self,
        query: str,
        *,
        vocabulary_ids: list[str] | None = None,
        domain_ids: list[str] | None = None,
        standard_concept: Literal["S", "C", "N"] | None = None,
        concept_class_id: str | None = None,
        threshold: float | None = None,
        page_size: int = DEFAULT_PAGE_SIZE,
    ) -> Iterator[SemanticSearchResult]:
        """Iterate through all semantic search results with auto-pagination.

        Args:
            query: Natural language search query
            vocabulary_ids: Filter by vocabulary IDs
            domain_ids: Filter by domain IDs
            standard_concept: Filter by standard concept flag ('S', 'C', or 'N')
            concept_class_id: Filter by concept class
            threshold: Minimum similarity threshold (0.0-1.0)
            page_size: Results per page

        Yields:
            Individual semantic search results from all pages
        """

        def fetch_page(
            page: int, size: int
        ) -> tuple[list[SemanticSearchResult], PaginationMeta | None]:
            params: dict[str, Any] = {
                "query": query,
                "page": page,
                "page_size": size,
            }
            if vocabulary_ids:
                params["vocabulary_ids"] = ",".join(vocabulary_ids)
            if domain_ids:
                params["domain_ids"] = ",".join(domain_ids)
            if standard_concept:
                params["standard_concept"] = standard_concept
            if concept_class_id:
                params["concept_class_id"] = concept_class_id
            if threshold is not None:
                params["threshold"] = threshold

            result = self._request.get_raw("/search/semantic", params=params)

            data = result.get("data", [])
            results = data.get("results", data) if isinstance(data, dict) else data
            meta = result.get("meta", {}).get("pagination")
            return results, meta

        yield from paginate_sync(fetch_page, page_size)

    def bulk_basic(
        self,
        searches: list[BulkSearchInput],
        *,
        defaults: BulkSearchDefaults | None = None,
    ) -> BulkSearchResponse:
        """Execute multiple lexical searches in a single request.

        Sends up to 50 search queries in one API call. Each search can have
        its own filters, or you can set shared defaults.

        Args:
            searches: List of search inputs, each with a unique ``search_id``
                and ``query``. Max 50 items.
            defaults: Default filters applied to all searches. Individual
                search-level values override defaults.

        Returns:
            Bulk results with per-search status, results, and timing.

        Example::

            results = client.search.bulk_basic([
                {"search_id": "q1", "query": "diabetes"},
                {"search_id": "q2", "query": "hypertension"},
            ], defaults={"vocabulary_ids": ["SNOMED"], "page_size": 5})

            for item in results["results"]:
                print(item["search_id"], len(item["results"]))
        """
        body: dict[str, Any] = {"searches": searches}
        if defaults:
            body["defaults"] = defaults
        return self._request.post("/search/bulk", json_data=body)

    def bulk_semantic(
        self,
        searches: list[BulkSemanticSearchInput],
        *,
        defaults: BulkSemanticSearchDefaults | None = None,
    ) -> BulkSemanticSearchResponse:
        """Execute multiple semantic searches in a single request.

        Sends up to 25 natural-language queries in one API call using neural
        embeddings. Each search can have its own filters and threshold.

        Args:
            searches: List of search inputs, each with a unique ``search_id``
                and ``query`` (1-500 chars). Max 25 items.
            defaults: Default filters applied to all searches. Individual
                search-level values override defaults.

        Returns:
            Bulk results with per-search status, similarity scores, and
            optional query enhancements.

        Example::

            results = client.search.bulk_semantic([
                {"search_id": "s1", "query": "heart failure treatment"},
                {"search_id": "s2", "query": "type 2 diabetes medication"},
            ], defaults={"threshold": 0.8, "page_size": 10})

            for item in results["results"]:
                print(item["search_id"], item.get("result_count", 0))
        """
        body: dict[str, Any] = {"searches": searches}
        if defaults:
            body["defaults"] = defaults
        return self._request.post("/search/semantic-bulk", json_data=body)

    def similar(
        self,
        *,
        concept_id: int | None = None,
        concept_name: str | None = None,
        query: str | None = None,
        algorithm: Literal["semantic", "lexical", "hybrid"] = "semantic",
        similarity_threshold: float = 0.7,
        page: int = 1,
        page_size: int = 20,
        vocabulary_ids: list[str] | None = None,
        domain_ids: list[str] | None = None,
        concept_class_ids: list[str] | None = None,
        standard_concept: Literal["S", "C", "N"] | None = None,
        include_invalid: bool | None = None,
        include_scores: bool | None = None,
        include_explanations: bool | None = None,
        exclude_self: bool | None = None,
    ) -> SimilarSearchResult:
        """Find concepts similar to a reference concept or query.

        Must provide exactly one of: concept_id, concept_name, or query.

        Args:
            concept_id: Find concepts similar to this concept ID
            concept_name: Find concepts similar to this name
            query: Natural language query for semantic similarity
            algorithm: 'semantic' (neural, default), 'lexical' (text), or
                'hybrid' (both signals fused)
            similarity_threshold: Minimum similarity (0.0-1.0). ``0`` is a
                valid value and is honoured.
            page: Page of the ranked candidate pool (1-based)
            page_size: Results per page (max 1000)
            vocabulary_ids: Filter by vocabulary IDs
            domain_ids: Filter by domain IDs
            concept_class_ids: Filter by concept class IDs
            standard_concept: Filter by standard concept flag. ``'N'`` selects
                non-standard concepts, which OMOP stores as a null column.
            include_invalid: Include invalid/deprecated concepts. Supported
                only with ``algorithm='lexical'``; the embedding index holds
                valid concepts only, so the API returns 400 for the other two
                rather than ignoring the filter. Defaults to ``False``.
            include_scores: Include ``similarity_score`` on each concept
                (default true). When false the key is absent.
            include_explanations: Include an ``explanation`` on each concept
            exclude_self: Exclude the reference concept from its own results
                (default true)

        Returns:
            Similar concepts with similarity scores and metadata

        Raises:
            ValueError: If not exactly one of concept_id, concept_name, or query
                is provided.

        Note:
            ``total_candidates`` counts the concepts that cleared
            ``similarity_threshold`` inside a bounded candidate pool, not the
            concepts evaluated, so it and the pagination totals can be lower
            bounds -
            ``search_metadata['totals_are_lower_bound']`` says when. Page while
            ``has_next`` is true rather than comparing ``page`` to
            ``total_pages``.
        """
        # Validate exactly one input source provided
        input_count = sum(x is not None for x in [concept_id, concept_name, query])
        if input_count != 1:
            raise ValueError(
                "Exactly one of concept_id, concept_name, or query must be provided"
            )

        body: dict[str, Any] = {
            "algorithm": algorithm,
            "similarity_threshold": similarity_threshold,
        }
        if concept_id is not None:
            body["concept_id"] = concept_id
        if concept_name is not None:
            body["concept_name"] = concept_name
        if query is not None:
            body["query"] = query
        if page != 1:
            body["page"] = page
        if page_size != 20:
            body["page_size"] = page_size
        if vocabulary_ids:
            body["vocabulary_ids"] = vocabulary_ids
        if domain_ids:
            body["domain_ids"] = domain_ids
        if concept_class_ids:
            body["concept_class_ids"] = concept_class_ids
        if standard_concept:
            body["standard_concept"] = standard_concept
        if include_invalid is not None:
            require_flags(include_invalid=include_invalid)
            body["include_invalid"] = include_invalid
        if include_scores is not None:
            require_flags(include_scores=include_scores)
            body["include_scores"] = include_scores
        if include_explanations is not None:
            require_flags(include_explanations=include_explanations)
            body["include_explanations"] = include_explanations
        if exclude_self is not None:
            require_flags(exclude_self=exclude_self)
            body["exclude_self"] = exclude_self

        return _with_pagination(
            self._request.post_raw("/search/similar", json_data=body)
        )


class AsyncSearch:
    """Asynchronous search resource."""

    def __init__(self, request: AsyncRequest[Any]) -> None:
        self._request = request

    async def basic(
        self,
        query: str,
        *,
        vocabulary_ids: list[str] | None = None,
        domain_ids: list[str] | None = None,
        concept_class_ids: list[str] | None = None,
        standard_concept: str | None = None,
        include_synonyms: bool = False,
        include_invalid: bool = False,
        min_score: float | None = None,
        exact_match: bool = False,
        page: int = 1,
        page_size: int = 20,
        sort_by: str | None = None,
        sort_order: str | None = None,
    ) -> dict[str, Any]:
        """Basic concept search."""
        require_flags(
            include_synonyms=include_synonyms,
            include_invalid=include_invalid,
            exact_match=exact_match,
        )
        params: dict[str, Any] = {
            "query": query,
            "page": page,
            "page_size": page_size,
        }
        if vocabulary_ids:
            params["vocabulary_ids"] = ",".join(vocabulary_ids)
        if domain_ids:
            params["domain_ids"] = ",".join(domain_ids)
        if concept_class_ids:
            params["concept_class_ids"] = ",".join(concept_class_ids)
        if standard_concept:
            params["standard_concept"] = standard_concept
        if include_synonyms:
            params["include_synonyms"] = "true"
        if include_invalid:
            params["include_invalid"] = "true"
        if min_score is not None:
            params["min_score"] = min_score
        if exact_match:
            params["exact_match"] = "true"
        if sort_by:
            params["sort_by"] = sort_by
        if sort_order:
            params["sort_order"] = sort_order

        return await self._request.get("/search/concepts", params=params)

    async def advanced(
        self,
        query: str,
        *,
        vocabulary_ids: list[str] | None = None,
        domain_ids: list[str] | None = None,
        concept_class_ids: list[str] | None = None,
        standard_concepts_only: bool = False,
        include_invalid: bool = False,
        relationship_filters: list[dict[str, Any]] | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> SearchResult:
        """Advanced concept search with facets."""
        require_flags(
            standard_concepts_only=standard_concepts_only,
            include_invalid=include_invalid,
        )
        body: dict[str, Any] = {"query": query}
        if vocabulary_ids:
            body["vocabulary_ids"] = vocabulary_ids
        if domain_ids:
            body["domain_ids"] = domain_ids
        if concept_class_ids:
            body["concept_class_ids"] = concept_class_ids
        if standard_concepts_only:
            body["standard_concepts_only"] = True
        if include_invalid:
            body["include_invalid"] = True
        if relationship_filters:
            body["relationship_filters"] = relationship_filters
        if page != 1:
            body["page"] = page
        if page_size != 20:
            body["page_size"] = page_size

        return await self._request.post("/search/advanced", json_data=body)

    async def autocomplete(
        self,
        query: str,
        *,
        vocabulary_ids: list[str] | None = None,
        domain_ids: list[str] | None = None,
        domains: list[str] | None = None,
        page_size: int = 10,
    ) -> list[Suggestion]:
        """Get autocomplete suggestions."""
        params: dict[str, Any] = {"query": query, "page_size": page_size}
        if vocabulary_ids:
            params["vocabulary_ids"] = ",".join(vocabulary_ids)
        selected_domains = domain_ids if domain_ids is not None else domains
        if selected_domains:
            params["domain_ids"] = ",".join(selected_domains)

        payload = await self._request.get("/search/autocomplete", params=params)
        return _read_suggestions(payload)

    async def semantic(
        self,
        query: str,
        *,
        vocabulary_ids: list[str] | None = None,
        domain_ids: list[str] | None = None,
        standard_concept: Literal["S", "C", "N"] | None = None,
        concept_class_id: str | None = None,
        threshold: float | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict[str, Any]:
        """Semantic concept search using neural embeddings."""
        params: dict[str, Any] = {"query": query, "page": page, "page_size": page_size}
        if vocabulary_ids:
            params["vocabulary_ids"] = ",".join(vocabulary_ids)
        if domain_ids:
            params["domain_ids"] = ",".join(domain_ids)
        if standard_concept:
            params["standard_concept"] = standard_concept
        if concept_class_id:
            params["concept_class_id"] = concept_class_id
        if threshold is not None:
            params["threshold"] = threshold

        return await self._request.get("/search/semantic", params=params)

    async def semantic_iter(
        self,
        query: str,
        *,
        vocabulary_ids: list[str] | None = None,
        domain_ids: list[str] | None = None,
        standard_concept: Literal["S", "C", "N"] | None = None,
        concept_class_id: str | None = None,
        threshold: float | None = None,
        page_size: int = DEFAULT_PAGE_SIZE,
    ) -> AsyncIterator[SemanticSearchResult]:
        """Iterate through all semantic search results with auto-pagination."""

        async def fetch_page(
            page: int, size: int
        ) -> tuple[list[SemanticSearchResult], PaginationMeta | None]:
            params: dict[str, Any] = {
                "query": query,
                "page": page,
                "page_size": size,
            }
            if vocabulary_ids:
                params["vocabulary_ids"] = ",".join(vocabulary_ids)
            if domain_ids:
                params["domain_ids"] = ",".join(domain_ids)
            if standard_concept:
                params["standard_concept"] = standard_concept
            if concept_class_id:
                params["concept_class_id"] = concept_class_id
            if threshold is not None:
                params["threshold"] = threshold

            result = await self._request.get_raw("/search/semantic", params=params)

            data = result.get("data", [])
            results = data.get("results", data) if isinstance(data, dict) else data
            meta = result.get("meta", {}).get("pagination")
            return results, meta

        item: SemanticSearchResult
        async for item in paginate_async(fetch_page, page_size):
            yield item

    async def bulk_basic(
        self,
        searches: list[BulkSearchInput],
        *,
        defaults: BulkSearchDefaults | None = None,
    ) -> BulkSearchResponse:
        """Execute multiple lexical searches in a single request.

        Args:
            searches: List of search inputs (max 50).
            defaults: Default filters for all searches.

        Returns:
            Bulk results with per-search status and results.
        """
        body: dict[str, Any] = {"searches": searches}
        if defaults:
            body["defaults"] = defaults
        return await self._request.post("/search/bulk", json_data=body)

    async def bulk_semantic(
        self,
        searches: list[BulkSemanticSearchInput],
        *,
        defaults: BulkSemanticSearchDefaults | None = None,
    ) -> BulkSemanticSearchResponse:
        """Execute multiple semantic searches in a single request.

        Args:
            searches: List of search inputs (max 25).
            defaults: Default filters for all searches.

        Returns:
            Bulk results with per-search status and similarity scores.
        """
        body: dict[str, Any] = {"searches": searches}
        if defaults:
            body["defaults"] = defaults
        return await self._request.post("/search/semantic-bulk", json_data=body)

    async def similar(
        self,
        *,
        concept_id: int | None = None,
        concept_name: str | None = None,
        query: str | None = None,
        algorithm: Literal["semantic", "lexical", "hybrid"] = "semantic",
        similarity_threshold: float = 0.7,
        page: int = 1,
        page_size: int = 20,
        vocabulary_ids: list[str] | None = None,
        domain_ids: list[str] | None = None,
        concept_class_ids: list[str] | None = None,
        standard_concept: Literal["S", "C", "N"] | None = None,
        include_invalid: bool | None = None,
        include_scores: bool | None = None,
        include_explanations: bool | None = None,
        exclude_self: bool | None = None,
    ) -> SimilarSearchResult:
        """Find concepts similar to a reference concept or query.

        Must provide exactly one of: concept_id, concept_name, or query.

        Raises:
            ValueError: If not exactly one of concept_id, concept_name, or query
                is provided.
        """
        # Validate exactly one input source provided
        input_count = sum(x is not None for x in [concept_id, concept_name, query])
        if input_count != 1:
            raise ValueError(
                "Exactly one of concept_id, concept_name, or query must be provided"
            )

        body: dict[str, Any] = {
            "algorithm": algorithm,
            "similarity_threshold": similarity_threshold,
        }
        if concept_id is not None:
            body["concept_id"] = concept_id
        if concept_name is not None:
            body["concept_name"] = concept_name
        if query is not None:
            body["query"] = query
        if page != 1:
            body["page"] = page
        if page_size != 20:
            body["page_size"] = page_size
        if vocabulary_ids:
            body["vocabulary_ids"] = vocabulary_ids
        if domain_ids:
            body["domain_ids"] = domain_ids
        if concept_class_ids:
            body["concept_class_ids"] = concept_class_ids
        if standard_concept:
            body["standard_concept"] = standard_concept
        if include_invalid is not None:
            require_flags(include_invalid=include_invalid)
            body["include_invalid"] = include_invalid
        if include_scores is not None:
            require_flags(include_scores=include_scores)
            body["include_scores"] = include_scores
        if include_explanations is not None:
            require_flags(include_explanations=include_explanations)
            body["include_explanations"] = include_explanations
        if exclude_self is not None:
            require_flags(exclude_self=exclude_self)
            body["exclude_self"] = exclude_self

        return _with_pagination(
            await self._request.post_raw("/search/similar", json_data=body)
        )
