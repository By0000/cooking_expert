"""阶段6 人工审核队列 + 失败队列测试。纯文件IO逻辑，不涉及LLM。"""
import json

from review.failed_queue import send_to_failed_queue, failed_file_path
from review.queue import send_to_review, load_resolved_review, review_file_path


def test_send_to_review_creates_pending_file(tmp_path, monkeypatch):
    import review.queue as queue_module
    monkeypatch.setattr(queue_module, "REVIEW_DIR", tmp_path)

    path = send_to_review("dish_x", {"name": "x"}, {"tags": []}, [{"stage": "s", "severity": "error"}])
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["status"] == "pending_review"
    assert payload["dish_id"] == "dish_x"


def test_load_resolved_review_returns_none_when_still_pending(tmp_path, monkeypatch):
    import review.queue as queue_module
    monkeypatch.setattr(queue_module, "REVIEW_DIR", tmp_path)

    send_to_review("dish_y", {}, {}, [])
    assert load_resolved_review("dish_y") is None


def test_load_resolved_review_returns_payload_when_resolved(tmp_path, monkeypatch):
    import review.queue as queue_module
    monkeypatch.setattr(queue_module, "REVIEW_DIR", tmp_path)

    path = send_to_review("dish_z", {"name": "z"}, {"tags": ["fixed"]}, [])
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["status"] = "resolved"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    resolved = load_resolved_review("dish_z")
    assert resolved is not None
    assert resolved["structured"]["tags"] == ["fixed"]


def test_send_to_failed_queue_records_error_context(tmp_path, monkeypatch):
    import review.failed_queue as failed_module
    monkeypatch.setattr(failed_module, "FAILED_DIR", tmp_path)

    path = send_to_failed_queue("dish_fail", "standardize", ValueError("坏数据"), {"raw": "xxx"})
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["stage"] == "standardize"
    assert payload["error_type"] == "ValueError"
    assert payload["status"] == "pending_retry"
