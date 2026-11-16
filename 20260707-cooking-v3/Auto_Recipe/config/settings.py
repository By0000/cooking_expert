"""
配置加载器。仿照 v3 项目 llm_client.py 的 load_config/get_channel 写法，
保持字段格式一致，方便未来把两份 config.json 合并成一份。
"""
import json
from pathlib import Path

_CONFIG_PATH = Path(__file__).parent / "config.json"

ROOT_DIR = Path(__file__).parent.parent
DATA_DIR = ROOT_DIR / "data"
INPUT_DIR = DATA_DIR / "input"
OUTPUT_DIR = DATA_DIR / "output"
REFINED_DIR = DATA_DIR / "refined"
INTERMEDIATE_DIR = DATA_DIR / "intermediate"
REVIEW_DIR = DATA_DIR / "review"
FAILED_DIR = DATA_DIR / "failed"


def load_config() -> dict:
    return json.loads(_CONFIG_PATH.read_text("utf-8"))


def get_channel(task: str) -> dict:
    """按任务名取 LLM 渠道配置，找不到映射时回退到 task_mapping 里的第一个渠道。"""
    cfg = load_config()
    mapping = cfg["llm"]["task_mapping"]
    channels = cfg["llm"]["channels"]
    default_channel_name = next(iter(mapping.values()))
    ch_name = mapping.get(task, default_channel_name)
    ch = dict(channels[ch_name])
    ch["name"] = ch_name
    return ch


def get_pipeline_option(key: str, default=None):
    cfg = load_config()
    return cfg.get("pipeline", {}).get(key, default)


def ensure_data_dirs() -> None:
    for d in (INPUT_DIR, OUTPUT_DIR, REFINED_DIR, INTERMEDIATE_DIR, REVIEW_DIR, FAILED_DIR):
        d.mkdir(parents=True, exist_ok=True)
