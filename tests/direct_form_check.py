from playwright.sync_api import sync_playwright, expect
import json

with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    page = b.new_page(viewport={"width": 1280, "height": 1000})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8000")
    expect(page.locator(".zone-card")).to_have_count(2)
    page.get_by_role("button", name="Configuration", exact=True).click()
    expect(
        page.get_by_role("heading", name="Connexion à la station", exact=True)
    ).to_have_count(0)
    expect(page.get_by_text("Authentification requise", exact=True)).to_have_count(0)
    field = page.get_by_label("Nouvelle clé API Groq", exact=True)
    field.fill("invalid-key-no-network-call")
    button = page.get_by_role(
        "button", name="Tester et activer le LLM réel", exact=True
    )
    expect(button).to_be_enabled()
    button.click()
    expect(page.get_by_role("status")).to_contain_text("Format de clé Groq invalide")
    expect(field).to_have_value("")
    page.screenshot(path="artifacts/direct-groq-settings.png", full_page=True)
    assert not errors, errors
    b.close()
    print(
        json.dumps(
            {
                "status": "PASS",
                "manual_operator_login": False,
                "dashboard_loaded": True,
                "groq_form_enabled": True,
                "invalid_key_rejected": True,
                "js_errors": errors,
                "valid_real_groq_call_performed": False,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
