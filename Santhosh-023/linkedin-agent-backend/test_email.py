"""
Run: python test_email.py
Tests email finding + MailRook verification
"""
from agents.email_agent import find_and_verify_email, verify_mailrook

print("=" * 55)
print("TEST 1: MailRook API connection")
print("=" * 55)
result = verify_mailrook("test@gmail.com")
print(f"  gmail.com test -> {result}")

print()
print("=" * 55)
print("TEST 2: Find email — Sathya Kanakarajan at Infosys")
print("=" * 55)
result = find_and_verify_email("Sathya Kanakarajan", "Infosys", "infosys.com")
print(f"  Email:      {result['email']}")
print(f"  Status:     {result['status']}")
print(f"  Confidence: {result['confidence']}%")
print(f"  Source:     {result['source']}")

print()
print("=" * 55)
print("TEST 3: Find email — Bhuwan Chettri at Infosys")
print("=" * 55)
result = find_and_verify_email("Bhuwan Chettri", "Infosys", "infosys.com")
print(f"  Email:      {result['email']}")
print(f"  Status:     {result['status']}")
print(f"  Confidence: {result['confidence']}%")
print(f"  Source:     {result['source']}")
