"""Apply BTBU ingredient/seasoning lead times to generated call sequences."""
from __future__ import annotations

import re

INGREDIENT_LEAD_TIME_MS, SEASONING_LEAD_TIME_MS = 15000, 3000


SLEEP_RE = re.compile(r"^(\s*device\.sleep\(duration_ms=)(\d+)(\)\s*)$")
DELIVERY_RE = re.compile(r"^\s*device\.(deliver_ingredient|deliver_seasoning)\(.*\)\s*$")


class LeadTimeValidationError(ValueError):
    """Raised when an adjusted call sequence fails deterministic validation."""


def _apply(lines: list[str]) -> tuple[list[str], list[dict], list[dict]]:
    """Return a folded copy and audit records; input lines are never mutated."""
    output = list(lines)
    changes: list[dict] = []
    skipped: list[dict] = []
    removed_indices: set[int] = set()
    sleep_index: int | None = None
    sleep_ms: int | None = None
    deliveries: list[tuple[int, str, int]] = []

    def flush() -> None:
        nonlocal sleep_index, sleep_ms, deliveries
        if deliveries and sleep_index is not None and sleep_ms is not None:
            lead_ms = max(item[2] for item in deliveries)
            adjusted = sleep_ms - lead_ms
            removed = adjusted <= 0
            if removed:
                removed_indices.add(sleep_index)
            else:
                match = SLEEP_RE.match(output[sleep_index])
                if match:
                    output[sleep_index] = f"{match.group(1)}{adjusted}{match.group(3)}"
            line_no, instruction, _ = deliveries[0]
            changes.append({
                "line": line_no,
                "instruction": instruction,
                "instructions": [item[1] for item in deliveries],
                "lead_ms": lead_ms,
                "previous_sleep_ms": sleep_ms,
                "adjusted_sleep_ms": adjusted,
                "sleep_removed": removed,
            })
        sleep_index = None
        sleep_ms = None
        deliveries = []

    for index, line in enumerate(lines):
        sleep_match = SLEEP_RE.match(line)
        if sleep_match:
            flush()
            sleep_index = index
            sleep_ms = int(sleep_match.group(2))
            continue
        delivery_match = DELIVERY_RE.match(line)
        if delivery_match:
            method = delivery_match.group(1)
            lead_ms = INGREDIENT_LEAD_TIME_MS if method == "deliver_ingredient" else SEASONING_LEAD_TIME_MS
            if sleep_index is None:
                skipped.append({
                    "line": index + 1,
                    "instruction": line,
                    "reason": "no_previous_sleep",
                })
            else:
                deliveries.append((index + 1, line, lead_ms))
    flush()

    return [line for index, line in enumerate(output) if index not in removed_indices], changes, skipped


def apply_lead_time(lines: list[str]) -> tuple[list[str], list[dict]]:
    """Fold one raw call sequence; regenerate raw calls before invoking it again."""
    adjusted, changes, _ = _apply(lines)
    return adjusted, changes


def apply_lead_time_with_skipped(lines: list[str]) -> tuple[list[str], list[dict], list[dict]]:
    return _apply(lines)


def validate_lead_adjustment(
    original_lines: list[str], adjusted_lines: list[str], changes: list[dict]
) -> None:
    """Verify an adjustment against a fresh deterministic re-fold of raw calls.

    This check deliberately starts from ``original_lines`` so it cannot bless a
    sequence that was accidentally adjusted twice or otherwise mutated in place.
    """
    expected_lines, expected_changes, _ = apply_lead_time_with_skipped(original_lines)
    errors: list[str] = []
    if adjusted_lines != expected_lines:
        errors.append("折算后 calls 与原始 calls 重新折算结果不一致")
    if changes != expected_changes:
        errors.append("changes 记录与重新折算结果不一致，可能存在重复扣减")

    for index, line in enumerate(adjusted_lines, start=1):
        sleep_match = SLEEP_RE.match(line)
        if "device.sleep(" not in line:
            continue
        if not sleep_match:
            errors.append(f"第 {index} 行 sleep 格式非法")
            continue
        value = int(sleep_match.group(2))
        if value <= 0:
            errors.append(f"第 {index} 行 sleep 数值必须大于 0，实际为 {value}")

    for change in changes:
        previous = change.get("previous_sleep_ms")
        lead = change.get("lead_ms")
        adjusted = change.get("adjusted_sleep_ms")
        removed = change.get("sleep_removed")
        if not all(isinstance(value, int) for value in (previous, lead, adjusted)):
            errors.append(f"第 {change.get('line')} 条 changes 数值字段非法")
            continue
        expected = previous - lead
        if adjusted != expected:
            errors.append(
                f"第 {change.get('line')} 条 adjusted_sleep_ms 错误："
                f"应为 {expected}，实际为 {adjusted}"
            )
        if removed is not (expected <= 0):
            errors.append(f"第 {change.get('line')} 条 sleep_removed 与折算结果不一致")

    if errors:
        raise LeadTimeValidationError("；".join(errors))
