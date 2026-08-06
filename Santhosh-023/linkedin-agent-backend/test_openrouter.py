from agents.email_composer import generate_templates

templates = generate_templates("Calispec", "calispec.ai", "QA Tester", [{"name": "Tarun J", "title": "ML Engineer"}])
print(f"Got {len(templates)} templates")
for i, t in enumerate(templates):
    print(f"[{i+1}] {t['tone']}: {t['subject']}")
    print(f"     {t['body'][:100]}...")
    print()
