from unittest.mock import AsyncMock, Mock

import pytest

from omophub.resources.concepts import Concepts
from omophub.resources.fhir import AsyncFhir, Fhir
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
