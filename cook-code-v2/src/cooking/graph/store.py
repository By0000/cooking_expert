"""Independent layered graph files, separate from semantic graph projections."""
from cooking.domain.assets.envelope import AssetRef, Provenance, ProvenanceInput
from cooking.infra.canonical import make_gen_key, content_hash
from .legacy_json import (to_legacy_graph_json, validate_legacy_graph_json,
                          historical_graph_tolerances, historical_graph_warnings)


class GraphFileError(ValueError):
    def __init__(self, errors):
        self.errors = errors
        super().__init__('图谱文件校验失败')


def asset_ref(env):
    return AssetRef(env.kind, env.asset_id, env.revision.revision,
                    env.revision.content_hash, env.revision.semantic_fingerprint)


def validate_graph_file(document, recipe_id, *, historical=False):
    errors = validate_legacy_graph_json(document, historical=historical)
    if not isinstance(document, dict) or not isinstance(document.get('dish'), dict) or document['dish'].get('dish_id') != recipe_id:
        errors.append('dish.dish_id: 图谱归属与菜谱不一致')
    if errors:
        raise GraphFileError(errors)


def export_graph(recipe, *, historical=False):
    rid = recipe.natural_keys['recipe_id']
    try:
        document = recipe.payload.get('graph_json') or to_legacy_graph_json(recipe.payload['canonical'])
        validate_graph_file(document, rid, historical=historical)
        return document
    except GraphFileError:
        raise
    except (ValueError, KeyError, TypeError, AttributeError, IndexError) as exc:
        raise GraphFileError(['标准菜谱缺失或无法导出合法图谱']) from exc


def valid_graph_file(repository, recipe_id):
    aid = f'artifact:{recipe_id}:structured_graph'
    for ref in reversed(repository.revisions('artifact', aid)):
        env = repository.get('artifact', aid, ref.revision)
        if env.revision.status == 'valid':
            if env.natural_keys != {'recipe_id': recipe_id, 'category': 'structured_graph'}:
                raise GraphFileError(['图谱文件自然键不匹配'])
            validate_graph_file(env.payload, recipe_id, historical=True)
            return env
    return None


def compatibility(document):
    return dict(validation_profile='historical', strict_errors=validate_legacy_graph_json(document),
                tolerances=historical_graph_tolerances(document), warnings=historical_graph_warnings(document))


def save_graph_file(repository, recipe_ref, document, *, historical=False):
    rid = recipe_ref.asset_id.removeprefix('recipe:')
    if recipe_ref.kind != 'recipe' or not recipe_ref.asset_id.startswith('recipe:'):
        raise GraphFileError(['图谱文件与主菜谱身份不匹配'])
    validate_graph_file(document, rid, historical=historical)
    key = make_gen_key('artifact', [recipe_ref], generator={'id': 'recipe-graph-exporter', 'version': '1.0'},
                       schema={'name': 'legacy-graph', 'version': '1.0'}, params={'category': 'structured_graph'}, config_digest=None)
    with repository.atomic():
        cached = repository.find_by_gen_key(key)
        if cached is not None and cached.content_hash == content_hash(document):
            validate_graph_file(repository.get('artifact', cached.asset_id, cached.revision).payload, rid, historical=True)
            return cached, False
        source = ProvenanceInput('recipe', recipe_ref.asset_id, recipe_ref.revision,
                                 recipe_ref.content_hash, recipe_ref.semantic_fingerprint)
        aid = f'artifact:{rid}:structured_graph'
        rev = max((r.revision for r in repository.revisions('artifact', aid)), default=0) + 1
        path = repository.blob_root / 'artifact' / aid.replace(':', '_') / f'r{rev}.json'
        targets = [p for p in (path, path.with_suffix('.tmp')) if not p.exists()]
        db = repository.connection
        db.execute('SAVEPOINT graph_file')
        try:
            ref = repository.put('artifact', document, natural_keys={'recipe_id': rid, 'category': 'structured_graph'},
                provenance=Provenance('recipe-graph-exporter', '1.0', inputs=(source,),
                    metadata=compatibility(document) if historical else {'validation_profile': 'strict'}), gen_key=key)
            for old in repository.revisions('artifact', ref.asset_id):
                if old.revision < ref.revision:
                    repository.mark_superseded(old, ref)
            repository.add_edge(recipe_ref, ref, 'recipe_to_graph')
            db.execute('RELEASE SAVEPOINT graph_file')
            return ref, True
        except BaseException:
            db.execute('ROLLBACK TO SAVEPOINT graph_file')
            db.execute('RELEASE SAVEPOINT graph_file')
            for target in targets:
                if target.exists():
                    target.unlink()
            raise


def ensure_graph_file(repository, recipe):
    existing = valid_graph_file(repository, recipe.natural_keys['recipe_id'])
    if existing is not None:
        return asset_ref(existing), False
    return save_graph_file(repository, asset_ref(recipe), export_graph(recipe, historical=True), historical=True)
