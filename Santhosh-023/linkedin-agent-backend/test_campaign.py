import requests

print("=== Test 1: Campaign routes ===")
r = requests.get("http://localhost:8000/api/v1/campaigns/", timeout=5)
print(f"  GET /campaigns/ -> {r.status_code}: {r.text[:80]}")

print()
print("=== Test 2: Gmail SMTP send ===")
from services.gmail_sender import send_single, GMAIL_SENDER, GMAIL_PASSWORD
print(f"  From: {GMAIL_SENDER}")
print(f"  Password length: {len(GMAIL_PASSWORD)}")
result = send_single(
    "santhosh.d@calispec.ai",
    "LinkedIn Agent - Test Email",
    "Hi Santhosh,\n\nThis is a test from your LinkedIn Agent email campaign feature.\n\nIt works!\n\nRegards,\nLinkedIn Agent"
)
print(f"  Result: {result}")

print()
print("=== Test 3: OpenRouter template generation ===")
from agents.email_composer import generate_templates
templates = generate_templates("Calispec", "calispec.ai", "QA Tester", [{"name": "Tarun J", "title": "ML Engineer"}])
print(f"  Got {len(templates)} templates")
for i, t in enumerate(templates):
    print(f"  [{i+1}] {t.get('tone','?')}: {t.get('subject','')[:60]}")
