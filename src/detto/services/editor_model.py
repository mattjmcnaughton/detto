"""Which model the editor runs on, after accanto's services/openrouter.py.

One operator key (OPENROUTER_API_KEY): Detto has one author. Requests are routed
only to OpenRouter endpoints that keep no data and do not train on it, because
drafts are private writing.
"""

from functools import cache
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

if TYPE_CHECKING:
    from pydantic_ai.models import Model

    from detto.config import Settings

STUB = "stub"


class EditorUnavailableError(Exception):
    """The editor cannot run with this configuration; the message is safe to show."""


def model_id(config: "Settings") -> str:
    """The configured model, refusing the stub on a public origin."""
    value = config.editor_model.strip()
    if not value:
        raise EditorUnavailableError("The editor isn’t set up yet.")
    # TestClient's origin is https://testserver; no deployment uses that host.
    test_origin = urlsplit(config.browser_origin).hostname == "testserver"
    if value == STUB and config.is_production and not test_origin:
        raise EditorUnavailableError("EDITOR_MODEL=stub is for tests only.")
    return value


def label(config: "Settings") -> str:
    try:
        value = model_id(config)
    except EditorUnavailableError:
        return ""
    return "Test editor (nothing leaves Detto)" if value == STUB else value


def resolve(config: "Settings") -> "Model":
    value = model_id(config)
    if value == STUB:
        from detto.agents.stub import build_stub_model

        return build_stub_model()
    key = config.openrouter_api_key.get_secret_value()
    # Never build without a key: the provider would read OPENROUTER_API_KEY from
    # the process environment on its own.
    if not key:
        raise EditorUnavailableError("The editor has no OpenRouter key.")
    return _openrouter(value, key)


@cache
def _openrouter(value: str, key: str) -> "Model":
    # Imported here: pydantic-ai and openai add seconds to startup on the Box.
    from pydantic_ai.models.openrouter import OpenRouterModel, OpenRouterModelSettings
    from pydantic_ai.providers.openrouter import OpenRouterProvider

    return OpenRouterModel(
        value,
        provider=OpenRouterProvider(api_key=key),
        settings=OpenRouterModelSettings(
            openrouter_provider={"zdr": True, "data_collection": "deny"}
        ),
    )
