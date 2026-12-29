import cooking.compiler.pipeline as pipeline


RAW = {"name": "菜名", "recipeInstructions": ["步骤"]}


def _fail_stage(monkeypatch, name, error):
    monkeypatch.setattr(pipeline, name, lambda *args, **kwargs: (_ for _ in ()).throw(error))


def test_adapt_failure_keeps_safe_source_and_input_type(monkeypatch):
    _fail_stage(monkeypatch, "adapt", ValueError("bad input"))
    result = pipeline.compile_recipe(raw_content=RAW, input_type="structured_json", file_path=r"C:\private\dish.json")
    assert result.failure["context"] == {"input_source": "dish.json", "input_type": "structured_json"}
    assert "private" not in repr(result.failure["context"])


def test_standardize_failure_keeps_redacted_draft(monkeypatch):
    _fail_stage(monkeypatch, "standardize", ValueError("bad draft"))
    result = pipeline.compile_recipe(raw_content=RAW, input_type="structured_json")
    assert result.failure["context"]["draft"]["hint_name"] == "菜名"


def test_refine_failure_keeps_standardized_recipe(fake_llm, monkeypatch):
    from test_pipeline_integration import _register_full_success_handlers

    _register_full_success_handlers(fake_llm)
    _fail_stage(monkeypatch, "refine_recipe", ValueError("bad refined"))
    result = pipeline.compile_recipe(raw_content=RAW, input_type="structured_json")
    assert result.failure["context"]["recipe"]["name"] == "青椒炒肉丝"


def test_structure_failure_keeps_refined_recipe(fake_llm, monkeypatch):
    from test_pipeline_integration import _register_full_success_handlers

    _register_full_success_handlers(fake_llm)
    _fail_stage(monkeypatch, "structure_recipe", ValueError("bad structure"))
    result = pipeline.compile_recipe(raw_content=RAW, input_type="structured_json")
    assert result.failure["context"]["recipe"]["name"] == "青椒炒肉丝"


def test_validate_failure_keeps_generated_structure(fake_llm, monkeypatch):
    from test_pipeline_integration import _register_full_success_handlers

    _register_full_success_handlers(fake_llm)
    _fail_stage(monkeypatch, "validate_recipe_graph", ValueError("bad validation"))
    result = pipeline.compile_recipe(raw_content=RAW, input_type="structured_json")
    assert result.failure["context"]["structured"]["steps"]


def test_failure_context_redacts_common_credential_shapes():
    text = '{"api_key": "abc123", "authorization": "Bearer zxy987"} https://user:pass@example.invalid'
    redacted = pipeline._redact(text)
    assert "abc123" not in redacted
    assert "zxy987" not in redacted
    assert "user:pass" not in redacted
