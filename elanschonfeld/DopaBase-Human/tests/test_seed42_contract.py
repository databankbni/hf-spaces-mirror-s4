import json
import re
import sys
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "hf_space" / "app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

from exploreseq.constants import SEED  # noqa: E402


def test_active_webapp_and_release_randomness_uses_seed_42():
    assert SEED == 42
    config = yaml.safe_load((ROOT / "hf_space/human_da_atlas.yaml").read_text())
    assert config["gsea_params"]["seed"] == 42

    browser_builder = (ROOT / "scripts/05_prepare_browser.py").read_text()
    forbidden = (
        r"random_state\s*=\s*0\b",
        r"default_rng\(\s*0\s*\)",
        r"_paga_seed_3d\([^,\n]+,\s*0\s*\)",
    )
    assert not any(re.search(pattern, browser_builder) for pattern in forbidden)

    release_dir = ROOT / "fda_atlas_v2/release/development"
    for path in release_dir.glob("*manifest.json"):
        payload = json.loads(path.read_text())
        stack = [payload]
        while stack:
            value = stack.pop()
            if isinstance(value, dict):
                for key, child in value.items():
                    if key in {"random_seed", "seed"} and isinstance(child, int):
                        assert child == 42, f"{path.name}: {key}={child}"
                    stack.append(child)
            elif isinstance(value, list):
                stack.extend(value)
