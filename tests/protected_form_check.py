"""Protected preview smoke test. Never reads or uses a Groq key."""

from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import json

access = Path("/home/user/Acces_operateur_Smart Irrigation.txt").read_text()
token = access.split("CLE_OPERATEUR=")[1].splitlines()[0].strip()
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    page = b.new_page(viewport={"width": 1440, "height": 1050})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8000")
    page.get_by_role("button", name="Configuration", exact=True).click()
    page.get_by_label("Clé opérateur", exact=True).fill(token)
    page.get_by_role("button", name="Enregistrer la clé", exact=False).click()
    page.wait_for_timeout(1200)
    expect(
        page.get_by_role("heading", name="Connecter le vrai LLM · Groq")
    ).to_be_visible()
    entry = page.get_by_label("Nouvelle clé API Groq", exact=True)
    assert entry.get_attribute("type") == "password"
    entry.fill("invalid-not-a-groq-key-12345")
    page.get_by_role("button", name="Tester et activer le LLM réel").click()
    expect(page.get_by_role("status")).to_contain_text("Format de clé Groq invalide")
    expect(entry).to_have_value("")
    # Do not capture operator token or any secret field, even masked.
    page.get_by_label("Clé opérateur", exact=True).fill("")
    page.screenshot(path="artifacts/groq-settings.png", full_page=True)
    assert not errors, errors
    b.close()
    print(
        json.dumps(
            {
                "status": "PASS",
                "checks": [
                    "protected operator login",
                    "masked Groq field",
                    "invalid key rejected before external call",
                    "key input cleared",
                    "no JS errors",
                ],
                "real_groq_call": False,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
