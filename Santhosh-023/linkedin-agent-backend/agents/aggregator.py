def merge_people(ddg_people: list, website_people: list, domain) -> list:
    """Merge search and website scraped people, deduplicate by name."""
    merged = {}

    for person in ddg_people:
        key = _key(person["name"])
        merged[key] = {**person}

    for person in website_people:
        key = _key(person["name"])
        if key in merged:
            existing = merged[key]
            if not existing.get("email") and person.get("email"):
                existing["email"] = person["email"]
                existing["email_source"] = person.get("email_source", "website")
            if not existing.get("title") and person.get("title"):
                existing["title"] = person["title"]
            if not existing.get("phone") and person.get("phone"):
                existing["phone"] = person["phone"]
        else:
            merged[key] = {**person}

    return list(merged.values())


def _key(name: str) -> str:
    return name.lower().strip().replace(" ", "_") if name else "unknown"
