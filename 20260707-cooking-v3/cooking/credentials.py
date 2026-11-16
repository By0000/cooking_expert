"""Load public settings and optional local-only credentials."""
import json
import os
from pathlib import Path

ROOT = Path(__file__).parent
CONFIG_PATH = ROOT / "config.json"
SECRETS_PATH = Path(os.environ.get("CULINARY_LOCAL_SECRETS_FILE", ROOT / "local-secrets.json"))


def load_config() -> dict:
    config = json.loads(CONFIG_PATH.read_text("utf-8"))
    if not SECRETS_PATH.exists():
        return config

    secrets = json.loads(SECRETS_PATH.read_text("utf-8"))
    llm_secrets = secrets.get("llm", {}).get("channels", {})
    channels = config.get("llm", {}).get("channels", {})
    for name, values in llm_secrets.items():
        if name in channels and values.get("api_key"):
            channels[name]["api_key"] = values["api_key"]

    recipe_key = secrets.get("recipe_refinement", {}).get("api_key")
    if recipe_key:
        os.environ.setdefault("DASHSCOPE_API_KEY", recipe_key)

    password = secrets.get("neo4j", {}).get("password")
    if password:
        config.setdefault("neo4j", {})["password"] = password
    return config


def save_neo4j_config(uri: str, user: str, password: str, database: str = "") -> None:
    # Save connection metadata to public config without copying merged secrets into it.
    config = json.loads(CONFIG_PATH.read_text("utf-8"))
    neo = config.setdefault("neo4j", {})
    neo.update({"uri": uri, "user": user, "database": database or "neo4j"})
    # Keep credentials out of the shared config while preserving connection settings.
    config["neo4j"].pop("password", None)
    SECRETS_PATH.parent.mkdir(parents=True, exist_ok=True)
    secrets = json.loads(SECRETS_PATH.read_text("utf-8")) if SECRETS_PATH.exists() else {}
    secrets.setdefault("neo4j", {})["password"] = password
    SECRETS_PATH.write_text(json.dumps(secrets, ensure_ascii=False, indent=2), "utf-8")
    CONFIG_PATH.write_text(json.dumps(config, ensure_ascii=False, indent=2), "utf-8")
