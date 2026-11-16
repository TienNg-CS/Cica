from functools import lru_cache
from pathlib import Path

import yaml

CONFIG = Path(__file__).parent / "config" / "rules.yaml"


@lru_cache
def load_rules() -> dict:
    return yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
