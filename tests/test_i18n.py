"""Localization parity and end-to-end i18n tests (ES, EN, IT, DE)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import config, i18n
from app.db import connect
from app.main import app

LOCALES_DIR = config.STATIC_DIR / "js" / "locales"
JS_DIR = config.STATIC_DIR / "js"
LANGS = ("es", "en", "fr", "it", "de")

PAIR_RE = re.compile(r'^\s*([a-z0-9_]+):\s*"((?:[^"\\]|\\.)*)"\s*,?\s*$', re.MULTILINE)
PLACEHOLDER_RE = re.compile(r"\{([a-z0-9_]+)\}")
T_CALL_RE = re.compile(r'\bt\(\s*"([a-z0-9_]+)"')


def _parse_locale(lang: str) -> dict[str, str]:
    text = (LOCALES_DIR / f"{lang}.js").read_text(encoding="utf-8")
    return {m.group(1): m.group(2) for m in PAIR_RE.finditer(text)}


def test_frontend_locales_have_exact_key_and_placeholder_parity():
    catalogs = {lang: _parse_locale(lang) for lang in LANGS}
    base = catalogs["es"]
    assert len(base) > 200

    for lang in ("en", "fr", "it", "de"):
        cur = catalogs[lang]
        missing = sorted(set(base) - set(cur))
        extra = sorted(set(cur) - set(base))
        assert not missing, f"{lang}.js missing keys: {missing}"
        assert not extra, f"{lang}.js extra keys: {extra}"
        for key, es_val in base.items():
            val = cur[key]
            assert val.strip(), f"{lang}.js has empty value for {key}"
            assert set(PLACEHOLDER_RE.findall(es_val)) == set(
                PLACEHOLDER_RE.findall(val)
            ), f"Placeholder mismatch in {lang}.js for {key}: {es_val!r} vs {val!r}"


def test_every_t_call_in_js_exists_in_all_locales():
    base = _parse_locale("es")
    missing: list[tuple[str, str]] = []
    for path in sorted(JS_DIR.rglob("*.js")):
        if path.parent == LOCALES_DIR or path.name == "i18n.js":
            continue
        text = path.read_text(encoding="utf-8")
        for match in T_CALL_RE.finditer(text):
            key = match.group(1)
            if key not in base:
                missing.append((str(path.relative_to(JS_DIR)), key))
    assert not missing, f"Undefined i18n keys referenced in JS: {missing}"


def test_backend_i18n_parity():
    base_keys = set(i18n.STRINGS["es"])
    for lang in LANGS:
        assert set(i18n.STRINGS[lang]) == base_keys
        assert len(i18n.DEFAULT_CATEGORIES[lang]) == 5
        assert set(i18n.DEFAULT_POLICIES[lang]) == {"urgent", "high", "normal", "low"}
        assert set(i18n.ROLE_LABELS[lang]) == {"admin", "agent", "requester"}


@pytest.mark.parametrize(
    ("lang", "expected_subject", "expected_ok_heading", "expected_cat"),
    [
        ("en", "Confirm your TicketsFix account", "Email confirmed", "Technical"),
        ("fr", "Confirmez votre compte TicketsFix", "E-mail confirmé", "Technique"),
        ("it", "Conferma il tuo account TicketsFix", "Email confermata", "Tecnico"),
        ("de", "Bestätige dein TicketsFix-Konto", "E-Mail bestätigt", "Technik"),
    ],
)
def test_register_and_verify_localized_by_accept_language(
    client, lang: str, expected_subject: str, expected_ok_heading: str, expected_cat: str
):
    email = f"admin.{lang}@i18n-company.example"
    with TestClient(app) as tc:
        res = tc.post(
            "/api/auth/register",
            headers={"Accept-Language": f"{lang}-{lang.upper()},{lang};q=0.9"},
            json={
                "company_name": f"Company {lang.upper()}",
                "name": f"Admin {lang.upper()}",
                "email": email,
                "password": "Password123!",
            },
        )
        assert res.status_code == 201, res.text

        conn = connect()
        try:
            mail = conn.execute(
                "SELECT subject, body FROM email_outbox WHERE to_email = ? ORDER BY id DESC LIMIT 1",
                (email,),
            ).fetchone()
        finally:
            conn.close()
        assert mail is not None
        assert mail["subject"] == expected_subject
        assert "makotech.ch" in mail["body"]

        match = re.search(r"/api/auth/verify\?token=([A-Za-z0-9_-]+)&lang=([a-z]{2})", mail["body"])
        assert match, mail["body"]
        token, link_lang = match.group(1), match.group(2)
        assert link_lang == lang

        verified = tc.get(f"/api/auth/verify?token={token}&lang={link_lang}")
        assert verified.status_code == 200
        assert expected_ok_heading in verified.text
        assert "makotech.ch" in verified.text

        logged = tc.post(
            "/api/auth/login",
            headers={"Accept-Language": lang},
            json={"email": email, "password": "Password123!"},
        )
        assert logged.status_code == 200
        cats = [c["name"] for c in tc.get("/api/categories").json()["items"]]
        assert expected_cat in cats
