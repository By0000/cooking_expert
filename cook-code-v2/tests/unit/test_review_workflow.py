import copy
from concurrent.futures import ThreadPoolExecutor

import pytest

from cooking.compiler import pipeline
from cooking.infra.asset_store import AssetStore
from cooking.infra.registry.sqlite import SQLiteAssetRepository
from cooking.recipes.service import RecipeOperationError
from cooking.reviews.service import ReviewService
from phase1_helpers import RAW, business, pending_result, fixed_review


def create_review(business, monkeypatch, target=None):
    store, recipes, reviews, fake = business
    result = pending_result(fake, monkeypatch)
    return reviews.create_from_compile(result, raw_content=RAW, input_type="structured_json", source_name="原始.txt", target_recipe_id=target)


def test_review_lifecycle_success_history_and_retry(business, monkeypatch):
    store, recipes, reviews, fake = business
    row = create_review(business, monkeypatch)
    rid = row["review_id"]
    assert store.list_recipes() == []
    reviews.change(rid, "save", fixed_review(row), "已检查")
    reviews.change(rid, "approve")
    assert store.list_recipes() == []
    calls = len(fake.call_log)
    output = reviews.resume_review(rid)
    assert output["status"] == "ok" and output["revision"] == 1
    assert all(recipes.detail(output["recipe_id"])["layers"].values())
    n = store.repository.connection.execute('select count(*) from revisions').fetchone()[0]
    assert reviews.resume_review(rid)["revision"] == 1
    assert store.repository.connection.execute('select count(*) from revisions').fetchone()[0] == n
    assert len(fake.call_log) == calls
    assert [e['action'] for e in reviews.history(rid)['events']] == ['created', 'edit_saved', 'approved', 'completed']
    assert 'snapshot' not in reviews.history(rid)['events'][0]
    assert reviews.history(rid, True)['events'][0]['snapshot']


def test_invalid_resume_returns_to_pending_and_rejects(business, monkeypatch):
    store, _, reviews, _ = business
    row = create_review(business, monkeypatch)
    rid = row['review_id']
    reviews.change(rid, 'approve')
    assert reviews.resume_review(rid)['status'] == 'pending_review'
    assert store.list_recipes() == []
    reviews.change(rid, 'reject', note='需重新提交')
    assert reviews.get_review(rid)['status'] == 'rejected'
    with pytest.raises(RecipeOperationError):
        reviews.resume_review(rid)


def test_resume_commit_failure_rolls_back_and_retries(business, monkeypatch):
    store, _, reviews, _ = business
    row = create_review(business, monkeypatch)
    rid = row['review_id']
    reviews.change(rid, 'approve', fixed_review(row))
    original = reviews._event
    def injected(review_id, action, *args, **kwargs):
        if action == 'completed':
            raise RuntimeError('crash after asset persistence, before completed marker')
        return original(review_id, action, *args, **kwargs)
    monkeypatch.setattr(reviews, '_event', injected)
    with pytest.raises(RuntimeError):
        reviews.resume_review(rid)
    assert reviews.get_review(rid)['status'] == 'resume_failed'
    assert store.repository.connection.execute('select count(*) from revisions').fetchone()[0] == 0
    monkeypatch.setattr(reviews, '_event', original)
    assert reviews.resume_review(rid)['revision'] == 1
    assert store.repository.connection.execute('select count(*) from revisions').fetchone()[0] == 3


def test_edit_review_appends_and_deleted_target_can_retry(business, monkeypatch):
    store, recipes, reviews, _ = business
    first = recipes.compile(raw_content=RAW)
    row = create_review(business, monkeypatch, first['recipe_id'])
    structured = fixed_review(row)
    next(iter(structured['steps'].values()))[0]['name'] = '人工修订后的切配步骤'
    reviews.change(row['review_id'], 'approve', structured)
    recipes.update_metadata(first['recipe_id'], deleted=True)
    with pytest.raises(RecipeOperationError):
        reviews.resume_review(row['review_id'])
    assert reviews.get_review(row['review_id'])['status'] == 'resume_failed'
    recipes.update_metadata(first['recipe_id'], deleted=False)
    output = reviews.resume_review(row['review_id'])
    assert output['revision'] == 2 and output['process_revision'] == 2
    assert recipes.detail(first['recipe_id'])['layers']['process']


def test_concurrent_review_resumes_only_one_revision(business, monkeypatch):
    store, _, reviews, _ = business
    row = create_review(business, monkeypatch)
    reviews.change(row['review_id'], 'approve', fixed_review(row))
    def run():
        repo = SQLiteAssetRepository(store.repository.database, store.repository.blob_root)
        try:
            return ReviewService(AssetStore(repo)).resume_review(row['review_id'])
        finally:
            repo.close()
    with ThreadPoolExecutor(max_workers=2) as pool:
        outputs = list(pool.map(lambda _: run(), range(2)))
    assert [o['revision'] for o in outputs] == [1, 1]
    assert store.repository.connection.execute('select count(*) from revisions').fetchone()[0] == 3


def test_missing_fields_during_resume_are_retryable(business, monkeypatch):
    _, _, reviews, _ = business
    row = create_review(business, monkeypatch)
    reviews.change(row['review_id'], 'approve', fixed_review(row))
    original = pipeline.resume_from_review
    def fail(*args, **kwargs):
        raise KeyError('simulated malformed intermediate data')
    monkeypatch.setattr(pipeline, 'resume_from_review', fail)
    with pytest.raises(KeyError):
        reviews.resume_review(row['review_id'])
    assert reviews.get_review(row['review_id'])['status'] == 'resume_failed'
    monkeypatch.setattr(pipeline, 'resume_from_review', original)
    assert reviews.resume_review(row['review_id'])['status'] == 'ok'


def test_review_named_conflict_has_no_new_assets(business, monkeypatch):
    store, recipes, reviews, _ = business
    recipes.compile(raw_content={**RAW, 'steps': ['另一份原始记录']})
    row = create_review(business, monkeypatch)
    reviews.change(row['review_id'], 'approve', fixed_review(row))
    before = store.repository.connection.execute('select count(*) from revisions').fetchone()[0]
    from cooking.infra.asset_store import DuplicateRecipeConflict
    with pytest.raises(DuplicateRecipeConflict):
        reviews.resume_review(row['review_id'])
    assert reviews.get_review(row['review_id'])['status'] == 'resume_failed'
    assert store.repository.connection.execute('select count(*) from revisions').fetchone()[0] == before
