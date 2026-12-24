"""A server refusing a request because its model reads no images is recognised in that server's own wording.

A request with pictures that a server refuses for them is sent again without them, and the model kept as reading none
(`app.models.image_refusal`). The refusal was recognised in the wordings of the servers first met; another server's
refusal looked like an ordinary failure, so the same request, pictures and all, was asked again until the stage
failed. Each message below is a server's own, copied from its source or a published capture:

- "<model> does not support vision": https://github.com/ollama/ollama server/images.go (`CheckCapabilities` joins
  "does not support" with the missing capability) and server/routes.go (prefixes the model's name);
- "Checkpoint is marked language_model_only=True and was loaded without a vision encoder; multimodal inputs are not
  supported.": https://github.com/sgl-project/sglang python/sglang/srt/models/qwen3_vl.py;
- "Invalid content type. image_url is only supported by certain models.":
  https://community.openai.com/t/invalid-content-type-image-url-is-only-supported-by-certain-models/884599/1;
- "images need a server started with --mmproj": measured in the frozen week, where a writer read a failed test's
  screenshot and the run failed on the refusal.
"""
from __future__ import annotations

import pytest

from app.models import image_refusal

REFUSED = {
    "a model that does not support vision": "Error code: 400 - {'error': 'llava-free:latest does not support vision'}",
    "multimodal inputs not supported": (
        "Error code: 400 - {'object': 'error', 'message': 'Checkpoint is marked language_model_only=True and was "
        "loaded without a vision encoder; multimodal inputs are not supported.'}"),
    "an image part only some models take": (
        "Error code: 400 - {'error': {'message': 'Invalid content type. image_url is only supported by certain "
        "models.', 'type': 'invalid_request_error', 'param': 'messages.[1].content.[1].type', 'code': None}}"),
    "images that need a server started another way": (
        "Error code: 400 - {'error': {'message': 'images need a server started with --mmproj', "
        "'type': 'invalid_request_error', 'code': None}}"),
}


@pytest.mark.parametrize("said", REFUSED.values(), ids=REFUSED.keys())
def test_a_server_s_own_words_for_refusing_images_are_recognised(said):
    assert image_refusal.says_images_are_refused(RuntimeError(said)) is True


NOT_FOR_IMAGES = {
    "a model that does not support tools": "Error code: 400 - {'error': 'small-model:latest does not support tools'}",
    "a model that does not support thinking": "Error code: 400 - {'error': '\"small-model\" does not support thinking'}",
    "an unsupported parameter": "Error code: 400 - {'error': {'message': \"Unsupported parameter: 'max_tokens' is not "
                                "supported with this model.\"}}",
}


@pytest.mark.parametrize("said", NOT_FOR_IMAGES.values(), ids=NOT_FOR_IMAGES.keys())
def test_another_capability_refused_is_not_taken_for_an_image_refusal(said):
    """Guard: the same server's refusals of other capabilities are not image refusals."""
    assert image_refusal.says_images_are_refused(RuntimeError(said)) is False
