"""Conversation parsing is deterministic, bounded, and independent of remote content."""

from uuid import uuid4

import pytest

from shippulse.agent import ConversationLocales, audit_input


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Audit [my app](https://owned.example/path).", "https://owned.example/path"),
        ("Check <https://owned.example/>.", "https://owned.example/"),
        ("https://owned.example/(app)", "https://owned.example/(app)"),
        ("https://owned.example/ and https://owned.example/", "https://owned.example/"),
    ],
)
def test_extracts_one_url_from_common_chat_formats(text, expected):
    assert audit_input(text, "en") == (expected, None)


@pytest.mark.parametrize(
    "text,locale",
    [
        ("en: Audita https://owned.example/es/", "en"),
        ("es: Audit https://owned.example/en/", "es"),
        ("Please audit https://owned.example/ and reply in Spanish.", "es"),
        ("Haz una auditoría de https://owned.example/", "es"),
        ("Hola, responde en inglés", "en"),
        ("https://owned.example/español", "en"),
    ],
)
def test_language_requests_override_inference_and_urls_do_not_choose_language(text, locale):
    assert ConversationLocales().choose("sender", uuid4(), text) == locale


def test_language_preferences_are_isolated_and_expire(monkeypatch):
    now = [0.0]
    monkeypatch.setattr("shippulse.agent.time.monotonic", lambda: now[0])
    locales = ConversationLocales()
    session = uuid4()
    assert locales.choose("one", session, "es:") == "es"
    assert locales.choose("one", session, "https://owned.example/") == "es"
    assert locales.choose("two", session, "https://owned.example/") == "en"
    assert locales.choose("one", uuid4(), "https://owned.example/") == "en"
    now[0] = 901
    assert locales.choose("one", session, "https://owned.example/") == "en"
