from cooking.infra.canonical import ENV_WHITELIST, SEMANTIC_EXCLUDED, canonicalize, content_hash, make_gen_key, semantic_fingerprint
from cooking.domain.assets.envelope import AssetRef
from cooking.golden import canonicalize as gm_canonicalize


def test_canonicalization_is_stable_sorted_utf8_and_shared_with_gm() -> None:
    first = {"z": 1, "中文": "菜"}
    second = {"中文": "菜", "z": 1}
    assert canonicalize(first) == canonicalize(second)
    assert "菜".encode("utf-8") in canonicalize(first)
    assert gm_canonicalize is canonicalize


def test_environment_metadata_is_normalized_by_frozen_whitelist() -> None:
    assert content_hash({"source_graph_ref": "dish_炒饭_graph.json"}) == content_hash({"source_graph_ref": "dish_青椒_graph.json"})
    assert ENV_WHITELIST["absolute_path"] == "<path>"
    assert content_hash({"path": "C:\\data\\a.json"}) == content_hash({"path": "/tmp/a.json"})


def test_rename_changes_content_hash_but_not_semantic_fingerprint() -> None:
    original = {"dish_id": "dish_a", "recipe_name": "A", "source": "manual", "ingredients": [{"name": "盐"}], "steps": ["炒"]}
    renamed = {**original, "dish_id": "dish_b", "recipe_name": "B"}
    assert content_hash(original) != content_hash(renamed)
    assert semantic_fingerprint(original, "recipe") == semantic_fingerprint(renamed, "recipe")


def test_process_exclusions_are_exact_and_exclusion_based() -> None:
    assert SEMANTIC_EXCLUDED["process"] == frozenset({"dish_id", "recipe_name", "source_graph_ref"})
    process_a = {"dish_id": "a", "recipe_name": "A", "source_graph_ref": "dish_a_graph.json", "schema_version": "V1.2", "root_function": {"name": "炒"}}
    process_b = {**process_a, "dish_id": "b", "recipe_name": "B", "source_graph_ref": "dish_b_graph.json"}
    assert semantic_fingerprint(process_a, "process") == semantic_fingerprint(process_b, "process")
    assert semantic_fingerprint(process_a, "process") != semantic_fingerprint({**process_a, "new_business_field": 1}, "process")


def test_gen_key_uses_kind_asset_id_and_effective_fingerprint_only() -> None:
    def key(ref: AssetRef) -> str:
        return make_gen_key("process", [ref], generator={"id": "g", "version": "1"}, schema={"name": "p", "version": "1"}, params={}, config_digest=None)

    recipe_v1 = AssetRef("recipe", "recipe-1", 1, "content-v1", "semantic-stable")
    recipe_renamed = AssetRef("recipe", "recipe-1", 2, "content-v2", "semantic-stable")
    assert key(recipe_v1) == key(recipe_renamed)
    assert key(AssetRef("device", "device-1", 1, "device-hash-1", None)) != key(AssetRef("device", "device-1", 2, "device-hash-2", None))
