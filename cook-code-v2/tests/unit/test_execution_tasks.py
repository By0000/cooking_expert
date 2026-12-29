import sqlite3
import pytest
from fastapi.testclient import TestClient
from apps.api import main
from cooking.execution.tasks import Tasks
from cooking.scope import RECIPE_IDS
from phase1_helpers import business, RAW

BASE = "/api/execution-tasks"


@pytest.fixture
def setup(business, monkeypatch):
    store, service, *_ = business
    repo = store.repository
    monkeypatch.setattr(main, "DB", repo.database)
    monkeypatch.setattr(main, "BLOBS", repo.blob_root)
    rid = service.compile(raw_content=RAW)["recipe_id"]
    return TestClient(main.app), store, dict(recipe_id=rid, device_id="midea_steam_roast")


def test_scope_and_atomic_events(setup):
    c, store, args = setup
    assert len(RECIPE_IDS) == 53
    assert c.post(BASE, json=dict(args, recipe_id="outside")).status_code == 403
    assert c.post(BASE, json=dict(args, device_id="outside")).status_code == 422
    assert c.post(BASE, json=dict(args, recipe_id="dish_宫保鸡丁")).status_code == 409
    assert c.post(BASE, json=dict(args, process_revision=99)).status_code == 409
    assert all(d["adapter_available"] and not d["dispatch_available"] for d in c.get("/api/devices").json()["devices"].values())
    db = store.repository.connection
    db.execute("""CREATE TRIGGER reject_event BEFORE INSERT ON execution_task_events
                  BEGIN SELECT RAISE(ABORT,'failure'); END""")
    with pytest.raises(sqlite3.IntegrityError):
        Tasks(store).create_task(**args)
    assert not Tasks(store).list_tasks()


def test_new_valid_upload_can_prepare_execution_outside_catalog(business, monkeypatch):
    import json
    from test_pipeline_integration import STANDARDIZE_RESPONSE
    store, service, _, fake = business
    document = json.loads(STANDARDIZE_RESPONSE)
    document['name'] = '腐竹炒肉片'
    fake.register('standardize', json.dumps(document, ensure_ascii=False))
    rid = service.compile(raw_content={**RAW, 'name': document['name']})['recipe_id']
    assert rid not in RECIPE_IDS
    repo = store.repository
    monkeypatch.setattr(main, 'DB', repo.database)
    monkeypatch.setattr(main, 'BLOBS', repo.blob_root)
    client = TestClient(main.app)
    args = dict(recipe_id=rid, device_id='openfire_household')
    response = client.post(BASE, json=args)
    assert response.status_code == 200, response.text
    url = BASE + '/' + response.json()['task_id']
    assert client.post(url + '/artifact', json=dict(generate=True)).json()['requires_review']
    assert client.post(url + '/wait-for-device').status_code == 409
    assert client.post(url + '/acknowledge').status_code == 200
    assert client.post(url + '/wait-for-device').json()['status'] == 'waiting_device'
    assert client.post(url + '/cancel').json()['status'] == 'cancelled'
    service.update_metadata(rid, deleted=True)
    assert client.post(BASE, json=args).status_code == 403


def test_lifecycle(setup):
    c, store, args = setup
    task = c.post(BASE, json=args).json()
    assert task["status"] == "prepared"
    url = BASE + "/" + task["task_id"]
    def post(action, data=None, code=200):
        response = c.post(url + "/" + action, json=data)
        assert response.status_code == code, response.text
        return response.json()
    post("wait-for-device", code=409)
    post("acknowledge", code=409)
    post("artifact", {"artifact_asset_id":"missing"}, 409)
    loaded = post("artifact", {"generate":True})
    assert loaded["events"][-1]["event_type"] == "artifact_generated"
    assert loaded["requires_review"]
    post("wait-for-device", code=409)
    ack = post("acknowledge")
    assert ack == post("acknowledge") == post("artifact", {"generate":True})
    assert ack["events"][-1]["payload"]["artifact_revision"] == ack["artifact_revision"]
    repo = store.repository
    artifact = repo.get("artifact", ack["artifact_asset_id"])
    artifact.payload["payload"]["warnings"].append("新增提示")
    ref = repo.put("artifact", artifact.payload, natural_keys=artifact.natural_keys,
                   provenance=artifact.provenance, gen_key="second")
    replacement = post("artifact", dict(artifact_asset_id=ref.asset_id, artifact_revision=ref.revision))
    assert not replacement["warnings_acknowledged"]
    assert replacement["events"][-1]["event_type"] == "artifact_loaded"
    post("wait-for-device", code=409)
    ack = post("acknowledge")
    waiting = post("wait-for-device")
    assert waiting == post("wait-for-device") and waiting["status"] == "waiting_device"
    assert not waiting["dispatch_available"] and not waiting["device_connected"]
    assert waiting["events"][-1]["payload"]["ack_event_id"] == ack["events"][-1]["event_id"]
    cancelled = post("cancel")
    assert cancelled == post("cancel") == c.get(url).json() == c.get(BASE).json()[0]
    assert cancelled["status"] == "cancelled"
    for action in ("acknowledge","wait-for-device","artifact"):
        post(action, {}, 409)
    assert repo.get("artifact", ref.asset_id).revision.revision == ref.revision
    for sql in ("DELETE FROM execution_task_events", "UPDATE execution_task_events SET payload_json='{}'"):
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            repo.connection.execute(sql)
        repo.connection.rollback()


def test_invalidated_wrong_device_and_generation_rollback(setup):
    client, store, args = setup
    task = client.post(BASE, json=args).json()
    url = BASE + "/" + task["task_id"]
    other = client.post(BASE, json=dict(args, device_id="btbu_robot")).json()
    robot = client.post(BASE + "/" + other["task_id"] + "/artifact", json={"generate": True}).json()
    assert client.post(url + "/artifact", json={"artifact_asset_id": robot["artifact_asset_id"]}).status_code == 409
    db = store.repository.connection
    db.execute("""CREATE TRIGGER reject_attach BEFORE INSERT ON execution_task_events
                  WHEN NEW.event_type='artifact_generated' BEGIN SELECT RAISE(ABORT,'failure'); END""")
    with pytest.raises(sqlite3.IntegrityError):
        Tasks(store).attach_artifact(task["task_id"], generate=True)
    assert Tasks(store).get_task(task["task_id"]) == task
    loaded = client.post(url + "/artifact", json={"generate":True}).json()
    assert loaded["events"][-1]["event_type"] == "artifact_loaded"
    assert client.post(url + "/acknowledge").status_code == 200
    with store.repository.atomic():
        db.execute("UPDATE revisions SET status='legacy' WHERE asset_id=?", (loaded["artifact_asset_id"],))
    assert client.post(url + "/wait-for-device").status_code == 409
    assert client.post(url + "/cancel").json()["status"] == "cancelled"
