import json
import pytest
from types import SimpleNamespace

from cooking.compiler.canonicalize import to_canonical
from cooking.cdm.types import Provenance
from cooking.process.service import build_process, _fill_with_llm
from cooking.process.validator import StandardProcessError
from cooking.infra.asset_store import AssetStore
from cooking.infra.registry import SQLiteAssetRepository
from cooking.compiler.pipeline import CompileResult
from legacy_graph_helpers import contract_sample


class FillGateway:
    def __init__(self, fail=False): self.fail, self.calls = fail, 0
    def complete(self, task, messages):
        self.calls += 1
        assert task == 'standard_process'
        if self.fail: raise ConnectionError('offline')
        document = json.loads(messages[-1]['content'].split('\nPrevious candidate')[0])['skeleton']
        return SimpleNamespace(text=json.dumps(document), provider='fixture', model='fill')


def test_fill_retries_and_fallback_keeps_structure():
    canonical = to_canonical(contract_sample(), Provenance('test', [], 'sha256:test'))
    gateway = FillGateway()
    filled = build_process(canonical, use_llm=True, gateway=gateway)
    assert filled.metadata['generation_mode'] == 'llm'
    assert filled.metadata['llm'] == {'provider': 'fixture', 'model': 'fill'}
    broken = FillGateway(fail=True)
    fallback = build_process(canonical, use_llm=True, gateway=broken, max_retry=2)
    assert broken.calls == 3
    assert fallback.metadata['generation_mode'] == 'deterministic_fallback'
    assert fallback.metadata['llm']['error']
    assert 'StandardProcessError' in fallback.metadata['llm']['error']
    assert 'NameError' not in fallback.metadata['llm']['error']
    assert fallback.to_dict() == build_process(canonical, use_llm=False).to_dict()


def test_store_and_ensure_process_fill_and_persist_metadata(tmp_path, monkeypatch):
    gateway = FillGateway()
    monkeypatch.setattr('cooking.process.service.LLMGateway', lambda: gateway)
    canonical = to_canonical(contract_sample(), Provenance('test', [], 'sha256:test'))
    with SQLiteAssetRepository(tmp_path/'registry.sqlite3', tmp_path/'assets') as repo:
        store = AssetStore(repo)
        store.save_compile_result(CompileResult('ok', 'complete', canonical=canonical))
        assert gateway.calls == 1
        assert repo.latest_for_recipe(canonical.recipe_id)['process'].provenance.metadata['generation_mode'] == 'llm'
        store.process_version = 'test-next'
        assert store.ensure_process(canonical.recipe_id)['status'] == 'MISS'
        assert gateway.calls == 2
        monkeypatch.setattr('cooking.process.service.LLMGateway', lambda: FillGateway(fail=True))
        store.process_version = 'test-fallback'
        assert store.ensure_process(canonical.recipe_id)['status'] == 'MISS'
        metadata = repo.latest_for_recipe(canonical.recipe_id)['process'].provenance.metadata
        assert metadata['generation_mode'] == 'deterministic_fallback' and metadata['llm']['error']


def test_protected_structure_changes_are_rejected_before_fallback():
    canonical = to_canonical(contract_sample(), Provenance('test', [], 'sha256:test'))
    class InvalidGateway(FillGateway):
        def complete(self, task, messages):
            response = super().complete(task, messages)
            document = json.loads(response.text)
            document['root_function']['function_id'] = 'invented'
            response.text = json.dumps(document)
            return response
    gateway = InvalidGateway()
    result = build_process(canonical, use_llm=True, gateway=gateway, max_retry=1)
    assert gateway.calls == 2 and result.metadata['generation_mode'] == 'deterministic_fallback'
    assert result.to_dict() == build_process(canonical, use_llm=False).to_dict()


@pytest.mark.parametrize('response', ['exception', 'invalid_json', 'invalid_structure'])
def test_fill_failure_raises_standard_process_error_with_original_cause(response):
    canonical = to_canonical(contract_sample(), Provenance('test', [], 'sha256:test'))
    skeleton = build_process(canonical, use_llm=False).to_dict()
    class InvalidGateway:
        def complete(self, task, messages):
            if response == 'exception': raise ConnectionError('controlled transport error')
            return SimpleNamespace(text='not JSON' if response == 'invalid_json' else '{}', provider='fixture', model='fill')
    with pytest.raises(StandardProcessError) as failure:
        _fill_with_llm(skeleton, canonical, InvalidGateway(), max_retry=1)
    assert failure.value.__cause__ is not None
    result = build_process(canonical, use_llm=True, gateway=InvalidGateway(), max_retry=1)
    assert result.metadata['generation_mode'] == 'deterministic_fallback'
    assert 'StandardProcessError' in result.metadata['llm']['error'] and 'NameError' not in result.metadata['llm']['error']


@pytest.mark.parametrize('mode', ['listening', 'unavailable', 'stopped'])
def test_recompile_promotion_requires_verified_stopped_port(monkeypatch, mode):
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location('recompile_guard', Path('scripts/recompile_legacy_dishes.py'))
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    output = 'Active Connections\n'
    if mode == 'listening': output += ' TCP 127.0.0.1:8003 0.0.0.0:0 LISTENING 8904\n'
    monkeypatch.setattr(script.subprocess, 'run', lambda *args, **kwargs: SimpleNamespace(
        returncode=1 if mode == 'unavailable' else 0, stdout=output))
    if mode == 'stopped':
        script.require_port_stopped()
    else:
        with pytest.raises(RuntimeError): script.require_port_stopped()
