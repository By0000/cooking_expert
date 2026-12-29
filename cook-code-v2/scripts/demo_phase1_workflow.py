"""Real Compiler/API/SQLite workflow with a scripted, network-free LLM provider."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import time
import uuid
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests/compiler_legacy"))
from conftest import FakeLLM
from test_pipeline_integration import _register_full_success_handlers, STANDARDIZE_RESPONSE
from fastapi.testclient import TestClient
from apps.api import main
from cooking.compiler import pipeline
from cooking.infra.asset_store import AssetStore
from cooking.infra.registry.sqlite import SQLiteAssetRepository


def demo():
    target = ROOT / ".tmp" / "phase1-demo" / uuid.uuid4().hex
    target.mkdir(parents=True)
    database, blobs = target / "registry.sqlite3", target / "assets"
    fake = FakeLLM()
    _register_full_success_handlers(fake)
    events = []
    def factory():
        return AssetStore(SQLiteAssetRepository(database, blobs))
    def record(action, value):
        events.append({"action": action, "result": value})
        return value
    original_structure = pipeline.structure_recipe
    def invalid_structure(*args, **kwargs):
        structured = original_structure(*args, **kwargs)
        first = next(iter(structured["steps"].values()))[0]
        first["depends_on"] = [first["step_id"]]
        return structured
    def request(client, method, path, data=None, expected=200):
        response = getattr(client, method)(path, **({"json": data} if data is not None else {}))
        assert response.status_code == expected, (path, response.status_code, response.text)
        return response.json()
    def wait_job(client, job):
        for _ in range(300):
            data = request(client, 'get', '/api/jobs/' + job['job_id'])
            if data['status'] == 'failed':
                raise AssertionError(data)
            if data['status'] == 'complete':
                return data['result']
            time.sleep(.02)
        raise AssertionError('isolated demo job did not complete')
    with patch.object(main, '_store', factory), patch('cooking.compiler.json_utils.call_llm', fake), patch('cooking.compiler.refine.base_task.call_llm', fake):
        client = TestClient(main.app)
        raw = {"name": "青椒炒肉丝", "ingredients": ["青椒150克", "猪肉500克"], "steps": ["切配", "炒制", "装盘"]}
        with patch.object(pipeline, 'structure_recipe', invalid_structure):
            pending = record('新建并编译进入人工审核', request(client, 'post', '/api/recipes', {"raw_content": raw}))
        assert pending['status'] == 'pending_review'
        rid = pending['review_id']
        detail = request(client, 'get', '/api/reviews/' + rid)
        structured = copy.deepcopy(detail['structured'])
        first = next(iter(structured['steps'].values()))[0]
        first['depends_on'] = []
        first['name'] = '人工审核确认的切配步骤'
        record('修改审核内容', {"status": request(client, 'post', f'/api/reviews/{rid}/save', {"structured": structured, "note": "移除错误自环并确认步骤"})['status']})
        record('批准审核', {"status": request(client, 'post', f'/api/reviews/{rid}/approve', {})['status']})
        output = record('恢复并保存', request(client, 'post', f'/api/reviews/{rid}/resume'))
        recipe_id = output['recipe_id']
        layers = request(client, 'get', '/api/recipes/' + recipe_id)['layers']
        assert all(layers.values())
        record('重新查询四层', {"available": {k: v is not None for k, v in layers.items()}, "source_hash": layers['canonical']['provenance']['source_hash']})
        with sqlite3.connect(database) as db:
            before = db.execute('select count(*) from revisions').fetchone()[0]
        record('重复恢复', request(client, 'post', f'/api/reviews/{rid}/resume'))
        with sqlite3.connect(database) as db:
            assert db.execute('select count(*) from revisions').fetchone()[0] == before
        raw2 = {**raw, "steps": ["修改后的切配与炒制做法"]}
        job = request(client, 'post', f'/api/recipes/{recipe_id}/raw', {"raw_content": raw2}, expected=202)
        edited = record('原始菜谱编辑', wait_job(client, job))
        assert edited['recipe_id'] == recipe_id and edited['revision'] == 2
        assert request(client, 'get', '/api/recipes/' + recipe_id)['layers']['raw'] == raw2
        job = request(client, 'post', f'/api/recipes/{recipe_id}/refined', {"refined": {"name": "人工细化青椒炒肉"}}, expected=202)
        refined = record('细化菜谱编辑并仅恢复结构化阶段', wait_job(client, job))
        assert refined['recipe_id'] == recipe_id and refined['revision'] == 3
        for ext, kind, name, body in [('txt', 'text', '文本导入示例', '青椒切配后炒制装盘'), ('md', 'markdown', '标记导入示例', '# 青椒炒肉\n切配，炒制，装盘')]:
            response = json.loads(STANDARDIZE_RESPONSE)
            response['name'] = name
            fake.register('standardize', json.dumps(response, ensure_ascii=False))
            job = request(client, 'post', '/api/jobs', {"raw_content": body, "input_type": kind, "source_name": name + '.' + ext}, expected=202)
            imported = record(ext + ' 文件导入', wait_job(client, job))
            assert imported['status'] == 'MISS'
            value = request(client, 'get', '/api/recipes/' + imported['recipe_id'])
            assert value['layers']['raw'] == body
            assert value['layers']['canonical']['source_ref'] == name + '.' + ext
        record('修改分类和标签', request(client, 'patch', '/api/recipes/' + recipe_id, {"category": "演示分类", "tags": ["人工审核", "快手"]}))
        assert len(request(client, 'get', '/api/recipes?category=演示分类&tag=快手')) == 1
        record('逻辑删除', request(client, 'post', f'/api/recipes/{recipe_id}/soft-delete', {"reason": "演示回收站"}))
        assert not any(row['recipe_id'] == recipe_id for row in request(client, 'get', '/api/recipes'))
        assert request(client, 'get', '/api/recipes/' + recipe_id)['deleted']
        record('回收站恢复', request(client, 'post', f'/api/recipes/{recipe_id}/restore'))
        assert any(row['recipe_id'] == recipe_id for row in request(client, 'get', '/api/recipes'))
        history = request(client, 'get', f'/api/reviews/{rid}/history')
        record('审核历史', [event['action'] for event in history['events']])
    return {"status": "PASS", "provider": "scripted_test_only_no_network", "database": str(database.relative_to(ROOT)),
            "scope": "real API + Compiler + AssetStore + SQLite, no browser, no production data writes", "events": events}


if __name__ == '__main__':
    result = demo()
    output = ROOT / 'docs/audit/V2-11_PHASE1_DEMO.json'
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({"status": result['status'], "actions": len(result['events']), "evidence": str(output)}, ensure_ascii=False))
