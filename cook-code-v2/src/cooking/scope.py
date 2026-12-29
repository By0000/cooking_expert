import json
from cooking.core.paths import project_root

RECIPE_IDS = frozenset(json.loads((project_root() / "config/scope_53.json").read_text("utf8")))
