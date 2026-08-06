"""Quick test against the running server."""
import requests

BASE = "http://localhost:8000/api/v1"

print("=== Company search: TVS ===")
r = requests.post(f"{BASE}/search/company", json={"company_name": "TVS Motor"}, timeout=30)
print(f"  HTTP {r.status_code}")
if r.status_code == 200:
    data = r.json()
    print(f"  Company:  {data.get('company_name')}")
    print(f"  LinkedIn: {data.get('linkedin_url')}")
    print(f"  Website:  {data.get('website')}")
    print(f"  Cached:   {data.get('cached')}")

print()
print("=== People search: TVS QA Tester ===")
r2 = requests.post(f"{BASE}/search/people", json={"company_name": "TVS Motor", "role": "QA Tester", "limit": 5}, timeout=120)
print(f"  HTTP {r2.status_code}")
if r2.status_code == 200:
    data2 = r2.json()
    print(f"  Found: {data2.get('total_found')} people")
    for p in data2.get("people", [])[:5]:
        print(f"  - {p.get('name')} | {p.get('title','?')} | email={p.get('email','none')} ({p.get('email_status','?')})")
elif r2.status_code != 200:
    print(f"  Error: {r2.text[:200]}")
