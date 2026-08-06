"""
rules package
-------------
Infrastructure *decision logic* — separated from generation logic on
purpose. Generators (in `generator/`) should never branch on raw
InfraConfig fields themselves; instead they ask a `rules` function
"what services are active?" / "what security concerns apply?" and
render whatever comes back. This keeps a single source of truth for
decisions like "Redis only appears if Cache != 'None'" so every
generator (Mermaid, Compose, Kubernetes, Security report, ...) stays
consistent with the others.
"""
