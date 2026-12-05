"""Minimal Home Assistant stubs so the integration imports without HA installed.

Only the names custom_components.hermes actually touches are provided. The
stubs are installed into sys.modules before the integration is imported.
"""

from __future__ import annotations

import sys
import types
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _module(name: str, **attrs) -> types.ModuleType:
    mod = sys.modules.get(name) or types.ModuleType(name)
    for key, value in attrs.items():
        setattr(mod, key, value)
    sys.modules[name] = mod
    return mod


def _install_stubs() -> None:
    if "homeassistant" in sys.modules and getattr(
        sys.modules["homeassistant"], "__hermes_stub__", False
    ):
        return

    class ConversationEntity:
        hass = None

        async def async_added_to_hass(self) -> None:  # pragma: no cover
            return None

        async def async_will_remove_from_hass(self) -> None:  # pragma: no cover
            return None

    @dataclass
    class ConversationInput:
        text: str
        conversation_id: str | None = None
        language: str = "en"
        device_id: str | None = None
        extra_system_prompt: str | None = None

    @dataclass
    class ConversationResult:
        response: object
        conversation_id: str | None = None
        continue_conversation: bool = False

    class IntentResponse:
        def __init__(self, language: str) -> None:
            self.language = language
            self.speech = None

        def async_set_speech(self, speech: str) -> None:
            self.speech = speech

    class Platform:
        CONVERSATION = "conversation"

    _module("homeassistant", __hermes_stub__=True)
    conversation = _module(
        "homeassistant.components.conversation",
        ConversationEntity=ConversationEntity,
        ConversationInput=ConversationInput,
        ConversationResult=ConversationResult,
        async_set_agent=lambda *a, **k: None,
        async_unset_agent=lambda *a, **k: None,
    )
    _module("homeassistant.components", conversation=conversation)
    _module("homeassistant.config_entries", ConfigEntry=object)
    _module("homeassistant.const", MATCH_ALL="*", Platform=Platform)
    _module("homeassistant.core", HomeAssistant=object)
    intent = _module("homeassistant.helpers.intent", IntentResponse=IntentResponse)
    _module("homeassistant.helpers", intent=intent)
    _module(
        "homeassistant.helpers.aiohttp_client",
        async_get_clientsession=lambda hass: hass.session,
    )
    _module("homeassistant.helpers.entity_platform", AddEntitiesCallback=object)
    _module("homeassistant.util.ulid", ulid_now=lambda: "01TESTULID")
    _module("homeassistant.util", ulid=sys.modules["homeassistant.util.ulid"])


_install_stubs()
