"""Capability artifact 的 strict decoder registry。"""

from __future__ import annotations

from workflow_skill_router.schemas.registry import SchemaRegistry

from .codecs import (
    CAPABILITY_SCHEMA_ID,
    CAPABILITY_SNAPSHOT_SCHEMA_ID,
    SCHEMA_VERSION,
    decode_capability,
    decode_snapshot,
)
from .drift import CAPABILITY_DRIFT_SCHEMA_ID, decode_drift


CAPABILITY_SCHEMA_REGISTRY = SchemaRegistry()
for _schema_id, _artifact_kind, _decoder in (
    (CAPABILITY_SCHEMA_ID, "capability", decode_capability),
    (CAPABILITY_SNAPSHOT_SCHEMA_ID, "capability-snapshot", decode_snapshot),
    (CAPABILITY_DRIFT_SCHEMA_ID, "capability-drift", decode_drift),
):
    CAPABILITY_SCHEMA_REGISTRY.register(_schema_id, SCHEMA_VERSION, _artifact_kind, _decoder)

__all__ = ["CAPABILITY_SCHEMA_REGISTRY"]
