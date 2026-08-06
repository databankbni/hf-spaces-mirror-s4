import os
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from services.kite_service import kite_service

print(f"Kite Object: {kite_service.kite}")
if kite_service.kite:
    print(f"Access Token: {getattr(kite_service.kite, 'access_token', 'NOT FOUND')}")
    try:
        print(f"Profile: {kite_service.kite.profile()}")
        kite_service.load_instruments()
        print(f"Instruments Loaded: {len(kite_service.instruments)}")
        matches = [k for k in kite_service.instruments.keys() if "LTI" in k]
        print(f"Matching Symbols: {matches[:10]}")
    except Exception as e:
        print(f"Profile Fetch Error: {e}")
else:
    print("Kite not initialized.")
