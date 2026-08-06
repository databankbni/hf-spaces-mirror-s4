"""
Run: python test_search.py
"""
from agents.search_agent import search_company, search_people

print("=" * 55)
print("TEST 1: Company Search — Infosys")
print("=" * 55)
result = search_company("Infosys")
print(f"  Company Name : {result['company_name']}")
print(f"  LinkedIn URL : {result['linkedin_url']}")
print(f"  Website      : {result['website']}")
print(f"  Description  : {str(result.get('description',''))[:120]}")

print()
print("=" * 55)
print("TEST 2: People Search — QA Manager at Infosys")
print("=" * 55)
people = search_people("Infosys", "QA Manager")
print(f"  Total found: {len(people)}")
for p in people[:10]:
    print(f"  - {p['name']} | {p['title']} | {p['linkedin_url']}")
