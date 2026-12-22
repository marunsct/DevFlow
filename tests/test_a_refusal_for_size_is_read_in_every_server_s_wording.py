"""A request refused for its size is recognised, and its limit and size learnt, in the wording of whichever server
refused it.

The harness learnt a context limit (and the size of the refused request, which calibrates its token estimate) from
three wordings only; any other server's refusal for size reached the request fit as an unknown error - neither cut nor
sent again smaller - or was read as a refusal with no limit, so the harness went on sending requests the server had
already said it could not hold. Each message below is a server's own, copied from its source or a published capture:

- "Input length (N) exceeds model's maximum context length (M).":
  https://github.com/vllm-project/vllm vllm/entrypoints/serve/utils/api_utils.py;
- "This model's maximum context length is M tokens. However, your prompt contains N input tokens, ...":
  https://github.com/vllm-project/vllm vllm/renderers/params.py;
- "input length (N tokens) exceeds the model's maximum context length (M tokens)":
  https://github.com/ollama/ollama mlxrunner/pipeline.go;
- "Input length (N tokens) exceeds the maximum allowed length (M tokens). This model's maximum context length is M
  tokens on this server. ...": https://github.com/sgl-project/sglang python/sglang/srt/managers/utils.py
  (also captured at https://learn.microsoft.com/en-au/answers/questions/5937322/mistral-low-context-window-tokens-in-foundry);
- "Requested token count exceeds the model's maximum context length. ... You requested a total of T tokens: N tokens
  from the input messages and C tokens for the completion. ...": the same SGLang source, managers/tokenizer_manager.py;
- "`inputs` tokens + `max_new_tokens` must be <= M. Given: N `inputs` tokens and C `max_new_tokens`" and "`inputs`
  must have less than M tokens. Given: N": https://github.com/huggingface/text-generation-inference
  router/src/validation.rs (captured at https://huggingface.co/CohereForAI/c4ai-command-r-plus/discussions/43);
- "The input token count (N) exceeds the maximum number of tokens allowed (M).":
  https://discuss.ai.google.dev/t/help-with-error-the-input-token-count-35868-exceeds-the-maximum-number-of-tokens-allowed-32768/70784;
- "Prompt contains N tokens, too large for model with M maximum context length":
  https://discuss.google.dev/t/mistral-large-2407-inference-context-length-error/165446;
- "prompt is too long: N tokens > M maximum": https://docs.litellm.ai/docs/errors/anthropic/invalid-request-error.
"""
from __future__ import annotations

import pytest

from app.models import request_fit
from app.models.window_probe import limit_from_error

REFUSED = {
    "input length beside the model's maximum context length": (
        "Input length (9000) exceeds model's maximum context length (8192).", 9000, 8192),
    "a prompt's input tokens beside the maximum context length": (
        "This model's maximum context length is 8192 tokens. However, your prompt contains 9000 input tokens, which "
        "exceeds this limit even without any output tokens. Please reduce the length of the input prompt.", 9000, 8192),
    "input length in tokens beside the model's maximum context length": (
        "input length (9000 tokens) exceeds the model's maximum context length (8192 tokens)", 9000, 8192),
    "input length beside the maximum allowed length": (
        "Input length (59376 tokens) exceeds the maximum allowed length (18487 tokens). This model's maximum context "
        "length is 18487 tokens on this server. Use a shorter input or enable --allow-auto-truncate.", 59376, 18487),
    "a requested total split into input and completion": (
        "Requested token count exceeds the model's maximum context length. This model's maximum context length is "
        "8192 tokens on this server. You requested a total of 9100 tokens: 9000 tokens from the input messages and "
        "100 tokens for the completion. Please reduce the number of tokens in the input messages or the completion "
        "to fit within the limit.", 9000, 8192),
    "inputs plus new tokens over a bound": (
        "Input validation error: `inputs` tokens + `max_new_tokens` must be <= 32768. Given: 32760 `inputs` tokens "
        "and 1024 `max_new_tokens`", 32760, 32768),
    "inputs over a bound": ("Input validation error: `inputs` must have less than 1024 tokens. Given: 2000", 2000,
                            1024),
    "an input token count over the tokens allowed": (
        "The input token count (35868) exceeds the maximum number of tokens allowed (32768).", 35868, 32768),
    "a prompt too large for the model's maximum context length": (
        "Prompt contains 65673 tokens, too large for model with 32768 maximum context length", 65673, 32768),
    "a prompt too long beside its maximum": (
        "prompt is too long: 215400 tokens > 200000 maximum", 215400, 200000),
}


@pytest.mark.parametrize("message, sent, limit", REFUSED.values(), ids=REFUSED.keys())
def test_a_refusal_for_size_names_what_was_sent_and_the_limit(message, sent, limit):
    assert request_fit.refused_for_size(RuntimeError(f"Error code: 400 - {message}")) == (sent, limit)


@pytest.mark.parametrize("message, sent, limit", REFUSED.values(), ids=REFUSED.keys())
def test_the_window_probe_reads_the_server_s_limit_out_of_its_refusal(message, sent, limit):
    assert limit_from_error(message) == limit


NOT_FOR_SIZE = {
    "a reply cap over its own bound": "Input validation error: `max_new_tokens` must be <= 1. Given: 20",
    "a top-n bound": "Input validation error: `top_n_tokens` must be >= 0 and <= 5. Given: 6",
    "a rate limit with numbers": (
        "Rate limit reached for model in organization org-abc on tokens per min (TPM): Limit 30000, Used 28000, "
        "Requested 4000. Please try again in 4s."),
    "a bare context": "context deadline exceeded",
}


@pytest.mark.parametrize("message", NOT_FOR_SIZE.values(), ids=NOT_FOR_SIZE.keys())
def test_an_error_that_mentions_tokens_but_is_no_refusal_for_size_teaches_nothing(message):
    """Guard: a number in another error is never taken for a context limit."""
    assert request_fit.refused_for_size(RuntimeError(f"Error code: 400 - {message}")) is None
    assert limit_from_error(message) is None
