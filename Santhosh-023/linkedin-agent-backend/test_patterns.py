from agents.email_agent import generate_patterns, _clean_name

tests = [
    "Cibi M",
    "Ankita Poojari",
    "Sivapradeep M",
    "Sakshi Kumari | TVS Motor Company Ltd",
    "Quality Assurance Quality Control at TVS Motor Company",
    "Rajesh Kumar Singh",
]

for name in tests:
    parts = _clean_name(name)
    patterns = generate_patterns(name, "tvsmotor.com")
    print(f"Name: {name!r}")
    print(f"  Parts: {parts}")
    print(f"  Top email: {patterns[0] if patterns else 'none'}")
    print()
