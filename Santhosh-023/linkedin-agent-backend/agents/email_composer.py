import os
import re
import json
import requests
from dotenv import load_dotenv

load_dotenv()

OPENROUTER_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
MODEL = "meta-llama/llama-3.1-8b-instruct"


def generate_templates(company_name: str, domain: str, role: str, people: list, settings: dict = None) -> list:
    """Call OpenRouter to generate 5 email templates for a company+role."""
    s = settings or {}

    # Build sender/product context block
    sender_lines = []
    if s.get("senderName") or s.get("senderCompany"):
        sender_lines.append(f"Sender: {s.get('senderName', '')} from {s.get('senderCompany', 'our company')}".strip())
    if s.get("productName"):
        sender_lines.append(f"Product/Service: {s['productName']}")
    if s.get("productDescription"):
        sender_lines.append(f"What it does: {s['productDescription']}")
    if s.get("keyBenefits"):
        sender_lines.append(f"Key benefits: {s['keyBenefits']}")
    if s.get("cta"):
        sender_lines.append(f"Call to action: {s['cta']}")
    if s.get("rules"):
        sender_lines.append(f"Additional rules: {s['rules']}")

    context_block = "\n".join(sender_lines) if sender_lines else "No additional context provided."

    prompt = f"""You are a B2B email outreach specialist.

ABOUT THE SENDER:
{context_block}

Generate exactly 5 professional email templates for reaching out to {role} professionals at {company_name} (website: {domain}).

Rules:
- Use {{{{name}}}} for recipient first name, {{{{title}}}} for job title, {{{{company}}}} for company name
- Reference the sender's product/service naturally — do NOT use generic filler content
- Body must be under 120 words each
- 5 different tones: formal, friendly, concise, value-focused, curiosity-driven
- Subject lines must be specific and compelling, not generic
- End each email with the sender's name if provided

Return ONLY a valid JSON array with no markdown, no explanation:
[
  {{"subject": "...", "body": "...", "tone": "formal"}},
  {{"subject": "...", "body": "...", "tone": "friendly"}},
  {{"subject": "...", "body": "...", "tone": "concise"}},
  {{"subject": "...", "body": "...", "tone": "value-focused"}},
  {{"subject": "...", "body": "...", "tone": "curiosity-driven"}}
]"""

    try:
        resp = requests.post(
            OPENROUTER_URL,
            headers={
                "Authorization": f"Bearer {OPENROUTER_KEY}",
                "Content-Type": "application/json",
                "HTTP-Referer": "http://localhost:8000",
                "X-Title": "LinkedIn Agent",
            },
            json={
                "model": MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.8,
            },
            timeout=40,
        )
        print(f"[openrouter] status={resp.status_code}")

        if resp.status_code != 200:
            print(f"[openrouter] error: {resp.text[:200]}")
            return _fallback_templates(company_name, role)

        content = resp.json()["choices"][0]["message"]["content"].strip()
        print(f"[openrouter] raw content (first 200): {content[:200]}")

        match = re.search(r'\[.*\]', content, re.DOTALL)
        if match:
            templates = json.loads(match.group())
            if isinstance(templates, list) and templates:
                while len(templates) < 5:
                    templates.append(_fallback_templates(company_name, role)[len(templates) % 5])
                return templates[:5]

    except Exception as e:
        print(f"[openrouter] exception: {e}")

    return _fallback_templates(company_name, role)


def personalize(template: dict, person: dict, company_name: str) -> dict:
    """Replace {{name}}, {{title}}, {{company}} for a specific person."""
    first_name = (person.get("name") or "").split()[0] or "there"
    title = person.get("title") or "professional"

    subject = template.get("subject", "")
    body = template.get("body", "")

    for ph, val in [("{{name}}", first_name), ("{{title}}", title), ("{{company}}", company_name)]:
        subject = subject.replace(ph, val)
        body = body.replace(ph, val)

    return {"subject": subject, "body": body}


def _fallback_templates(company_name: str, role: str) -> list:
    return [
        {
            "subject": f"Quick question for {role} team at {company_name}",
            "body": "Hi {{name}},\n\nI came across your profile and was impressed by your work as {{title}} at {{company}}.\n\nI'd love to connect briefly to explore potential collaboration.\n\nWould you be open to a 15-minute call this week?\n\nBest regards",
            "tone": "formal",
        },
        {
            "subject": f"Hey {{{{name}}}} — reaching out from your network",
            "body": "Hey {{name}},\n\nYour experience as {{title}} at {{company}} caught my attention!\n\nI have something that could be genuinely useful for your team — mind if I share?\n\nCheers",
            "tone": "friendly",
        },
        {
            "subject": f"10 minutes — {role} at {company_name}",
            "body": "Hi {{name}},\n\nI'll keep this short — I work with {{title}} professionals and believe I can add real value at {{company}}.\n\nCan we connect for 10 minutes?\n\nThank you",
            "tone": "concise",
        },
        {
            "subject": f"How teams like {company_name} are solving this",
            "body": "Hello {{name}},\n\nYour role as {{title}} at {{company}} closely matches profiles we've worked with.\n\nWe've helped similar teams cut manual work by 40%. I'd love to show you how.\n\nWould next week work for a quick demo?\n\nBest",
            "tone": "value-focused",
        },
        {
            "subject": f"Curious about {company_name}'s approach to {role}",
            "body": "Hi {{name}},\n\nI've been following {{company}} and had a question about how your team approaches key challenges as {{title}}.\n\nWe've been exploring this space — I think you'd find our perspective interesting.\n\nOpen to a quick chat?\n\nRegards",
            "tone": "curiosity-driven",
        },
    ]
