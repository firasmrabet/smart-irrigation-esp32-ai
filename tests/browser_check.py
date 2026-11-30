"""Run against a SIMULATION server only: python tests/browser_check.py."""

from playwright.sync_api import sync_playwright, expect
import json

with sync_playwright() as p:
    browser = p.chromium.launch(args=["--no-sandbox"])
    page = browser.new_page(
        viewport={"width": 1512, "height": 1100}, device_scale_factor=1
    )
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8000")
    page.wait_for_selector(".zone-card")
    expect(page.locator(".zone-card")).to_have_count(2)
    page.screenshot(path="artifacts/dashboard-desktop.png", full_page=True)
    page.get_by_role(
        "button", name="Quel est l’état des deux zones ?", exact=True
    ).click()
    expect(page.locator(".message.assistant").last).to_contain_text("Zone 1")
    page.get_by_label("Message à Smart Irrigation").fill("قداش الحرارة؟")
    page.get_by_label("Envoyer le message").click()
    expect(page.locator(".message.assistant").last).to_contain_text("حرارة الجوّ")
    page.get_by_role("button", name="Orienter sans arroser", exact=False).click()
    expect(page.get_by_text("Buse : zone 1", exact=False)).to_be_visible()
    page.get_by_role("button", name="Lancer l’arrosage", exact=True).click()
    expect(page.get_by_role("dialog")).to_be_visible()
    page.get_by_role("button", name="Confirmer l’arrosage").click()
    expect(page.locator(".metric-word")).not_to_have_text("Au repos", timeout=6000)
    expect(page.locator(".metric-word")).to_have_text("Au repos", timeout=12000)
    page.get_by_role("button", name="Journal d’activité").click()
    expect(page.get_by_text("Journal de la station", exact=True)).to_be_visible()
    with page.expect_download() as download:
        page.get_by_role("button", name="Exporter CSV").click()
    assert download.value.suggested_filename.endswith(".csv")
    page.get_by_role("button", name="Laboratoire", exact=True).click()
    page.get_by_role("button", name="Réservoir vide", exact=False).click()
    expect(page.get_by_role("status")).to_be_visible()
    page.get_by_role("button", name="Vue d’ensemble").click()
    expect(
        page.get_by_role("button", name="Lancer l’arrosage", exact=True)
    ).to_be_disabled()
    page.get_by_role("button", name="Sécurité", exact=True).click()
    expect(page.get_by_text("Réservoir suffisant", exact=True)).to_be_visible()
    page.get_by_role("button", name="Laboratoire", exact=True).click()
    page.get_by_role("button", name="Un sol qui a soif", exact=False).click()
    page.get_by_role("button", name="Arrêt de sécurité", exact=True).click()
    expect(page.get_by_text("Arrêt de sécurité actif", exact=True)).to_be_visible()
    page.get_by_role("button", name="Réarmer", exact=True).click()
    expect(page.get_by_text("Arrêt de sécurité actif", exact=True)).not_to_be_visible()
    page.get_by_role("button", name="Configuration", exact=True).click()
    expect(page.get_by_text("Contrat de fonctionnement", exact=True)).to_be_visible()
    page.get_by_role("button", name="Vue d’ensemble").click()
    page.get_by_role("button", name="Conversation", exact=True).click()
    page.screenshot(path="artifacts/dashboard-after-tests.png", full_page=True)
    page.set_viewport_size({"width": 390, "height": 844})
    page.reload()
    page.wait_for_selector(".zone-card")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), (
        "Mobile horizontal overflow"
    )
    page.screenshot(path="artifacts/dashboard-mobile.png", full_page=True)
    page.get_by_label("Navigation", exact=True).click()
    page.get_by_role("button", name="Laboratoire", exact=True).click()
    expect(
        page.get_by_text("Le laboratoire de démonstration", exact=True)
    ).to_be_visible()
    assert not errors, errors
    browser.close()
    print(
        json.dumps(
            {
                "status": "PASS",
                "browser": "Chromium",
                "checks": [
                    "two zones",
                    "French status chat",
                    "Tunisian temperature chat",
                    "nozzle orientation without pumping",
                    "manual confirmation",
                    "simulated cycle",
                    "event history",
                    "CSV download",
                    "empty tank blocks watering",
                    "safety panel",
                    "scenario restore",
                    "emergency stop",
                    "rearm",
                    "settings navigation",
                    "desktop render",
                    "390px mobile without overflow",
                    "mobile navigation",
                    "no JS errors",
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
