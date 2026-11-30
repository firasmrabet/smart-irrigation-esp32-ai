"""Validate operator paste formats without printing or capturing credentials."""

from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import json

key = (
    Path("/home/user/Acces_operateur_Smart Irrigation.txt")
    .read_text()
    .split("CLE_OPERATEUR=")[1]
    .splitlines()[0]
    .strip()
)
variants = [
    ("value", key),
    ("full line", "CLE_OPERATEUR=" + key),
    ("escaped markdown", ("CLE_OPERATEUR=" + key).replace("_", "\\_")),
    ("quoted line", '`CLE_OPERATEUR="' + key + '"`'),
    ("whitespace", "  CLE_OPERATEUR=  " + key + "  "),
]
with sync_playwright() as p:
    browser = p.chromium.launch(args=["--no-sandbox"])
    for label, value in variants:
        page = browser.new_page(viewport={"width": 1100, "height": 900})
        page.goto("http://127.0.0.1:8000")
        page.get_by_role("button", name="Configuration", exact=True).click()
        page.get_by_label("Clé opérateur", exact=True).fill(value)
        page.get_by_role("button", name="Enregistrer la clé", exact=False).click()
        expect(page.get_by_role("status")).to_contain_text(
            "Connexion opérateur vérifiée"
        )
        expect(
            page.get_by_text("Authentification requise", exact=True)
        ).not_to_be_visible()
        assert page.evaluate("sessionStorage.getItem('Smart Irrigation-token')") == key
        page.close()
    browser.close()
print(
    json.dumps(
        {"status": "PASS", "formats": [label for label, _ in variants]},
        ensure_ascii=False,
        indent=2,
    )
)
