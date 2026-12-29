from dataclasses import replace

import pytest

from cooking.core.errors import MissingEffectiveFingerprint
from cooking.domain.assets.envelope import AssetRef, effective_fingerprint


@pytest.mark.parametrize(
    ("kind", "semantic", "content", "expected"),
    [
        ("recipe", "sem-r", "content-r", "sem-r"),
        ("process", "sem-p", "content-p", "sem-p"),
        ("device", None, "content-d", "content-d"),
        ("video", None, "content-v", "content-v"),
    ],
)
def test_effective_fingerprint_uses_explicit_kind_rule(kind: str, semantic: str | None, content: str, expected: str) -> None:
    assert effective_fingerprint(AssetRef(kind, "id", 1, content, semantic)) == expected


@pytest.mark.parametrize(
    ("kind", "semantic", "content"),
    [("recipe", None, "content"), ("process", "", "content"), ("device", None, "")],
)
def test_missing_effective_fingerprint_fails_without_fallback(kind: str, semantic: str | None, content: str) -> None:
    with pytest.raises(MissingEffectiveFingerprint):
        effective_fingerprint(AssetRef(kind, "id", 1, content, semantic))
