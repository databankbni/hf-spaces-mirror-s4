"""Load editable prompt templates from the prompts/*.yaml files.

Plain str.replace substitution (not str.format) so literal JSON braces in the
templates are left untouched — only {placeholder} tokens are replaced.
"""

from functools import lru_cache
from pathlib import Path

import yaml


@lru_cache(maxsize=8)
def _load_yaml(path: str) -> dict:
    with open(path) as f:
        return yaml.safe_load(f)


def render(prompts_file: Path, name: str, **subs) -> str:
    data = _load_yaml(str(prompts_file))
    if name not in data:
        raise KeyError(f"Prompt '{name}' not found in {prompts_file}")
    template = data[name]["template"]
    for key, val in subs.items():
        template = template.replace("{" + key + "}", str(val))
    return template
