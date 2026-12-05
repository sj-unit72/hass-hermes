"""Tests for per-device voice session headers in the Hermes conversation agent."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from custom_components.hermes import conversation as conv
from custom_components.hermes.const import SESSION_ID_HEADER


class _FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    def raise_for_status(self):
        return None

    async def json(self):
        return self._payload


class _FakeSession:
    def __init__(self):
        self.calls = []

    def post(self, url, json=None, headers=None, timeout=None):
        self.calls.append({"url": url, "json": json, "headers": dict(headers or {})})
        return _FakeResponse(
            {"choices": [{"message": {"role": "assistant", "content": "ok"}}]}
        )


def _entity(api_key: str = "") -> tuple[conv.HermesConversationEntity, _FakeSession]:
    entry = SimpleNamespace(
        entry_id="entry1",
        data={"url": "http://bridge.local:8645/"},
        options={"api_key": api_key} if api_key else {},
    )
    entity = conv.HermesConversationEntity(entry)
    session = _FakeSession()
    entity.hass = SimpleNamespace(session=session)
    return entity, session


def _run(entity, **kwargs):
    user_input = conv.conversation.ConversationInput(**kwargs)
    return asyncio.run(entity.async_process(user_input))


@pytest.mark.parametrize(
    ("device_id", "expected"),
    [
        ("4f1c2b0e9a8d7c6b5a4f3e2d1c0b9a8f", "voice-4f1c2b0e9a8d7c6b5a4f3e2d1c0b9a8f"),
        ("  kitchen_sat-1  ", "voice-kitchen_sat-1"),
        (None, None),
        ("", None),
        ("   ", None),
        ("../../etc/passwd", None),
        ("abc\r\nX-Evil: 1", None),
        ("a b", None),
        ("x" * 129, None),
        (12345, None),
    ],
)
def test_voice_session_id_for(device_id, expected):
    assert conv.voice_session_id_for(device_id) == expected


def test_voice_request_sends_device_session_header():
    entity, session = _entity()
    result = _run(entity, text="what is the weather", device_id="satkitchen01")
    assert result.response.speech == "ok"
    headers = session.calls[0]["headers"]
    assert headers[SESSION_ID_HEADER] == "voice-satkitchen01"
    assert session.calls[0]["url"] == "http://bridge.local:8645/v1/chat/completions"


def _reply_entity(content: str):
    entity, session = _entity()

    def post(url, json=None, headers=None, timeout=None):
        session.calls.append({"url": url, "json": json, "headers": dict(headers or {})})
        return _FakeResponse({"choices": [{"message": {"role": "assistant", "content": content}}]})

    session.post = post
    return entity


def test_question_reply_keeps_satellite_listening():
    result = _run(_reply_entity("Which room should I turn off?"), text="lights", device_id="satA")
    assert result.continue_conversation is True


def test_statement_reply_ends_conversation():
    result = _run(_reply_entity("The lights are off."), text="lights", device_id="satA")
    assert result.continue_conversation is False


def test_two_devices_get_distinct_sessions():
    entity, session = _entity()
    _run(entity, text="hi", device_id="satA")
    _run(entity, text="hi", device_id="satB")
    ids = [c["headers"][SESSION_ID_HEADER] for c in session.calls]
    assert ids == ["voice-satA", "voice-satB"]


def test_no_device_id_falls_back_to_no_header():
    entity, session = _entity()
    _run(entity, text="typed in the HA chat panel")
    assert SESSION_ID_HEADER not in session.calls[0]["headers"]


def test_invalid_device_id_falls_back_to_no_header():
    entity, session = _entity()
    _run(entity, text="hi", device_id="bad id\n")
    assert SESSION_ID_HEADER not in session.calls[0]["headers"]


def test_input_without_device_id_attribute_falls_back():
    """Older HA cores have no ConversationInput.device_id at all."""
    entity, session = _entity()
    user_input = SimpleNamespace(
        text="hi", conversation_id=None, language="en", extra_system_prompt=None
    )
    asyncio.run(entity.async_process(user_input))
    assert SESSION_ID_HEADER not in session.calls[0]["headers"]


def test_api_key_and_session_header_coexist():
    entity, session = _entity(api_key="test-key-not-real")
    _run(entity, text="hi", device_id="satA")
    headers = session.calls[0]["headers"]
    assert headers["Authorization"] == "Bearer test-key-not-real"
    assert headers[SESSION_ID_HEADER] == "voice-satA"
