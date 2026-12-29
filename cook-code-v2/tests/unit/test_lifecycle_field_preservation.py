from cooking.cdm.lifecycle import as_refined, as_standardized, as_structured, legacy_recipe, legacy_structured


def test_standardized_roundtrip_preserves_new_business_fields():
    value = {"dish_id": "dish_x", "name": "x", "ingredients": [], "steps": ["step"], "nutrition": {"energy": 10}}
    assert legacy_recipe(as_standardized(value))["nutrition"] == {"energy": 10}


def test_refined_roundtrip_preserves_new_business_fields_and_missing_quantity():
    value = {"dish_id": "dish_x", "name": "x", "ingredients": [{"name": "盐", "amount": None, "unit": "", "category": "seasoning"}], "steps": ["加盐"], "allergens": ["none-recorded"]}
    roundtrip = legacy_recipe(as_refined(value))
    assert roundtrip["ingredients"][0]["amount"] is None
    assert roundtrip["allergens"] == ["none-recorded"]


def test_structured_roundtrip_preserves_new_business_fields():
    recipe = {"dish_id": "dish_x", "name": "x", "ingredients": []}
    value = {"tags": [], "phases": [], "abstracts": {}, "steps": {}, "quality_grade": "reviewed"}
    assert legacy_structured(as_structured(value, recipe))["quality_grade"] == "reviewed"
