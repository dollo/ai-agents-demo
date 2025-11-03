# Implementation Plan for `OllamaModel`

## Overview
Create a new class `OllamaModel` that extends `BaseModel` to provide a thin wrapper around the **Ollama** local LLM server. The class will expose a compatible interface with the existing OpenAI and Anthropic implementations, allowing Phoenix evaluation pipelines to use Ollama‑hosted models transparently.

## 1. Dependencies
| Dependency | Reason | Minimum Version |
|------------|--------|-----------------|
| `httpx` (or `requests`) | HTTP client to call Ollama’s REST API | `0.27.0` |
| `typing‑extensions` (already present) | For `override` decorator | – |
| `pydantic` (optional) | Request/response validation (if desired) | `2.0` |

If `httpx` is not already installed, the user can run:
```bash
pip install httpx
```

## 2. File Location
Create a new module:
```
.venv/lib/python3.13/site-packages/phoenix/evals/legacy/models/ollama.py
```

## 3. Class Signature & Fields
```python
from dataclasses import dataclass, field
from typing import Any, Optional, Tuple, Union, Dict

from phoenix.evals.legacy.models.base import BaseModel, ExtraInfo, Usage
from phoenix.evals.legacy.models.rate_limiters import RateLimiter
from phoenix.evals.legacy.templates import MultimodalPrompt
from typing_extensions import override

@dataclass
class OllamaModel(BaseModel):
    # Connection settings
    base_url: str = "http://localhost:11434/api"
    model: str = "llama2"                # default Ollama model name
    temperature: float = 0.0
    top_p: float = 1.0
    max_tokens: Optional[int] = None      # maps to Ollama's `num_predict`
    stream: bool = False                  # optional streaming support

    # Rate limiting
    initial_rate_limit: int = 10
    timeout: int = 120                     # seconds for HTTP request
```

All fields mirror those in `OpenAIModel` where applicable, giving a familiar API.

## 4. Initialization (`__post_init__`)
* Validate `base_url` (strip trailing slash if present).
* Import `httpx`; if unavailable, raise an import error via `_raise_import_error`.
* Initialise HTTP clients:
  * `self._client = httpx.Client(timeout=self.timeout)`
  * `self._async_client = httpx.AsyncClient(timeout=self.timeout)`
* Initialise the rate limiter:
  ```python
  self._rate_limiter = RateLimiter(
      rate_limit_error=httpx.HTTPStatusError,
      initial_per_second_request_rate=self.initial_rate_limit,
      enforcement_window_minutes=1,
  )
  ```

## 5. Core Private Methods
| Method | Purpose |
|--------|---------|
| `_build_payload(prompt: Union[str, MultimodalPrompt], **kwargs) -> Dict[str, Any]` | Convert the prompt into Ollama JSON payload (`model`, `prompt`, `temperature`, `top_p`, `num_predict`, `stream`, …). |
| `_parse_output(response_json: Dict[str, Any]) -> Tuple[str, ExtraInfo]` | Extract generated text from `response_json["response"]`. Optionally compute token usage from `prompt_eval_count` / `eval_count` if present. |
| `_rate_limited_completion(self, **payload) -> Tuple[str, ExtraInfo]` | Wrap a synchronous `POST` call with the rate limiter. Handles HTTP errors, mapping 429 to `PhoenixContextLimitExceeded`. |
| `_async_rate_limited_completion(self, **payload) -> Tuple[str, ExtraInfo]` | Async counterpart using `await self._async_client.post(...)`. |

### Example payload builder
```python
def _build_payload(self, prompt, **kwargs):
    if isinstance(prompt, MultimodalPrompt):
        prompt = prompt.to_text()   # simple concatenation of parts (only TEXT supported)
    payload = {
        "model": self.model,
        "prompt": prompt,
        "temperature": self.temperature,
        "top_p": self.top_p,
        "stream": self.stream,
    }
    if self.max_tokens is not None:
        payload["num_predict"] = self.max_tokens
    payload.update(kwargs)
    return payload
```

## 6. Public Generation Methods (required by `BaseModel`)

### `_generate_with_extra`
```python
@override
def _generate_with_extra(self, prompt: Union[str, MultimodalPrompt], **kwargs) -> Tuple[str, ExtraInfo]:
    payload = self._build_payload(prompt, **kwargs)
    return self._rate_limited_completion(**payload)
```

### `_async_generate_with_extra`
```python
@override
async def _async_generate_with_extra(self, prompt: Union[str, MultimodalPrompt], **kwargs) -> Tuple[str, ExtraInfo]:
    payload = self._build_payload(prompt, **kwargs)
    return await self._async_rate_limited_completion(**payload)
```

## 7. Supporting Overrides
* `@property def _model_name(self) -> str: return self.model`
* `def reload_client(self) -> None:` – recreate HTTP clients (useful if the server address changes).

## 8. Token Usage (Optional)
If Ollama returns `prompt_eval_count` and `eval_count`, map them to `Usage`:
```python
usage = Usage(
    prompt_tokens=response_json.get("prompt_eval_count", 0),
    completion_tokens=response_json.get("eval_count", 0),
    total_tokens=response_json.get("prompt_eval_count", 0) + response_json.get("eval_count", 0),
)
```
If not available, set `usage=None`.

## 9. Error Handling
* Catch `httpx.HTTPStatusError`.
  * For status 429 → raise `PhoenixContextLimitExceeded`.
  * For other statuses → raise a generic `RuntimeError` with the response text.
* Catch connection errors (`httpx.RequestError`) and raise a clear `RuntimeError` indicating the Ollama server may be down.

## 10. Documentation & Example Usage
```python
"""OllamaModel – Phoenix wrapper for local Ollama server.

Requires the Ollama server to be running, e.g.:

    ollama serve

Example:
    from phoenix.evals import OllamaModel

    model = OllamaModel(model="phi3", temperature=0.7)
    result = model("Explain the theory of relativity.")
"""
```

## 11. Integration Checklist
- [ ] Add `ollama.py` under `phoenix/evals/legacy/models/`.
- [ ] Export `OllamaModel` in `phoenix/evals/__init__.py`.
- [ ] Update any unit‑test discovery (if tests enumerate models) to include the new class.
- [ ] Ensure `pyproject.toml` lists `httpx` as an optional dependency or document the extra requirement.
- [ ] Add the class to the package's `__all__` if applicable.

## 12. Todo List (for implementation)
- [ ] Create `ollama.py` file with the skeleton class.
- [ ] Implement `_post_init__` logic (client creation, validation).
- [ ] Write `_build_payload`, `_parse_output`, and rate‑limited helpers.
- [ ] Implement synchronous and asynchronous generation methods.
- [ ] Add docstring and usage examples.
- [ ] Export class in `phoenix/evals/__init__.py`.
- [ ] Write basic unit tests covering:
  * Successful generation with mocked Ollama response.
  * Rate‑limit handling (429 → `PhoenixContextLimitExceeded`).
  * Error handling when server unreachable.
- [ ] Run existing test suite to ensure no regressions.
- [ ] Update documentation (README or developer docs) to mention Ollama support.

---

*This file serves as the complete specification for later implementation of the Ollama integration.*
