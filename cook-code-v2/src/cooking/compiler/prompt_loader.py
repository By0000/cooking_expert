from importlib.resources import files


def load_prompt(name: str) -> str:
    if "/" in name or "\\" in name or name in {"", ".", ".."}:
        raise ValueError("prompt name must be a single resource filename")
    return files("cooking.compiler").joinpath("prompts", name).read_text(encoding="utf-8")
