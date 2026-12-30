"""Fictional starter identities only. Never read by the query planner."""
import json
from pathlib import Path

def names_for(group):
    return json.loads(Path(__file__).with_suffix(".json").read_text(encoding="utf8"))[group]
