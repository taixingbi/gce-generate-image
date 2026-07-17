from app.schemas import GenerationRequest


def test_generation_request_defaults():
    req = GenerationRequest(prompt="a cat")
    assert req.width == 1024
    assert req.height == 1024
    assert req.steps == 4
    assert req.seed is None


def test_generation_request_rejects_out_of_bounds():
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        GenerationRequest(prompt="x", width=2048)

    with pytest.raises(ValidationError):
        GenerationRequest(prompt="x", steps=20)

    # Width must be on the 64px grid.
    with pytest.raises(ValidationError):
        GenerationRequest(prompt="x", width=1000)
