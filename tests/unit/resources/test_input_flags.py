from unittest.mock import AsyncMock, Mock

import pytest

from omophub.resources.concepts import Concepts
from omophub.resources.fhir import AsyncFhir, Fhir
from omophub.resources.mappings import AsyncMappings
from omophub.resources.search import AsyncSearch, Search

CODING = {"system": "http://loinc.org", "code": "001"}


@pytest.mark.parametrize("bad", ["false", "true", 1, 0, None])
def test_flags_do_not_use_truthiness(bad):
    request = Mock()
    fhir = Fhir(request)
    with pytest.raises(TypeError, match="include_quality"):
        fhir.resolve(coding=CODING, include_quality=bad)
    with pytest.raises(TypeError, match="include_recommendations"):
        fhir.resolve_batch([CODING], include_recommendations=bad)
    with pytest.raises(TypeError, match="include_meta"):
        fhir.resolve_codeable_concept([CODING], include_meta=bad)
    with pytest.raises(TypeError, match="include_invalid"):
        Search(request).basic("test", include_invalid=bad)
    with pytest.raises(TypeError, match="exact_match"):
        next(Search(request).basic_iter("test", exact_match=bad))
    with pytest.raises(TypeError, match="include_synonyms"):
        Concepts(request).get(123, include_synonyms=bad)
    assert not request.mock_calls


async def test_async_flags_fail_before_dispatch():
    request = AsyncMock()
    with pytest.raises(TypeError, match="include_quality"):
        await AsyncFhir(request).resolve_batch([CODING], include_quality="false")
    with pytest.raises(TypeError, match="user_selected"):
        await AsyncFhir(request).resolve_codeable_concept(
            [{**CODING, "userSelected": "false"}]
        )
    with pytest.raises(TypeError, match="include_invalid"):
        await AsyncSearch(request).basic("test", include_invalid="false")
    with pytest.raises(TypeError, match="include_scores"):
        await AsyncSearch(request).similar(query="test", include_scores="false")
    assert not request.mock_calls


async def test_nonstandard_semantic_filter_and_zero_threshold():
    request = Mock()
    Search(request).semantic("test", standard_concept="N", threshold=0)
    async_request = AsyncMock()
    await AsyncSearch(async_request).semantic("test", standard_concept="N", threshold=0)
    for client in (request, async_request):
        params = client.get.call_args.kwargs["params"]
        assert params["standard_concept"] == "N"
        assert params["threshold"] == 0


async def test_similar_preserves_false_and_rejects_string_exclude_self():
    request = Mock()
    async_request = AsyncMock()
    request.post_raw.return_value = async_request.post_raw.return_value = {"data": {}}

    with pytest.raises(TypeError, match="exclude_self"):
        Search(request).similar(concept_id=123, exclude_self="false")
    with pytest.raises(TypeError, match="exclude_self"):
        await AsyncSearch(async_request).similar(concept_id=123, exclude_self="false")
    request.post_raw.assert_not_called()
    async_request.post_raw.assert_not_called()

    Search(request).similar(concept_id=123, exclude_self=False)
    await AsyncSearch(async_request).similar(concept_id=123, exclude_self=False)
    for client in (request, async_request):
        assert client.post_raw.call_args.kwargs["json_data"]["exclude_self"] is False


async def test_async_mapping_pages_validate_and_forward_include_invalid():
    request = AsyncMock()
    mappings = AsyncMappings(request)
    with pytest.raises(TypeError, match="include_invalid"):
        await anext(mappings.get_iter(123, include_invalid="false"))
    request.get_raw.assert_not_called()

    request.get_raw.return_value = {"data": {"mappings": [{"concept_id": 456}]}}
    rows = [row async for row in mappings.get_iter(123, include_invalid=False)]
    assert rows == [{"concept_id": 456}]
    assert request.get_raw.call_args.kwargs["params"]["include_invalid"] == "false"
