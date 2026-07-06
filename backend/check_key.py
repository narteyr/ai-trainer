"""Verify the configured LiteLLM model/key with a minimal completion call.

Run:  .venv\\Scripts\\python.exe check_key.py
"""

from __future__ import annotations

from litellm import completion
from litellm.exceptions import AuthenticationError

from app.config import Settings


def main() -> None:
    s = Settings()
    if s.use_mock_model:
        print("MOCK mode (no key set or MODEL_API_STYLE=mock). Nothing to verify.")
        return

    print(f"router    = litellm (instructor)")
    print(f"api_style = {s.model_api_style}")
    print(f"model     = {s.model_name}")
    if s.model_base_url:
        print(f"api_base  = {s.model_base_url}")
    print(f"key       = {'set, len=' + str(len(s.model_api_key)) if s.model_api_key else 'EMPTY'}")

    kwargs: dict = {
        "model": s.model_name,
        "messages": [{"role": "user", "content": "Reply with exactly: OK"}],
        "max_tokens": 8,
    }
    if s.model_api_key:
        kwargs["api_key"] = s.model_api_key
    if s.model_base_url:
        kwargs["api_base"] = s.model_base_url.rstrip("/")
    if s.model_api_style == "azure" or s.model_name.startswith("azure/"):
        kwargs["api_version"] = s.model_api_version

    try:
        resp = completion(**kwargs)
    except AuthenticationError as exc:
        print(f"\nAUTH FAILED: {exc}")
        return
    except Exception as exc:  # noqa: BLE001
        print(f"\nREQUEST FAILED: {exc}")
        return

    text = resp.choices[0].message.content or ""
    usage = getattr(resp, "usage", None)
    print("\nKEY OK - LiteLLM routed the request successfully.")
    print(f"reply     = {text.strip()[:80]}")
    if usage:
        print(
            f"tokens    = {getattr(usage, 'prompt_tokens', '?')} in / "
            f"{getattr(usage, 'completion_tokens', '?')} out"
        )


if __name__ == "__main__":
    main()
