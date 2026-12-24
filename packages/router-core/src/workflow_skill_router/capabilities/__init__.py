"""Runtime capability contracts、strict codecs 與 schema registry。"""

from __future__ import annotations

from workflow_skill_router._lazy import lazy_exports


__getattr__, __dir__, __all__ = lazy_exports(__name__, {
    "availability": ("derive_availability",),
    "codecs": (
        "CAPABILITY_SCHEMA_ID",
        "CAPABILITY_SNAPSHOT_SCHEMA_ID",
        "decode_capability",
        "decode_snapshot",
        "encode_capability",
        "encode_snapshot",
    ),
    "discovery": ("DiscoveryResult", "DiscoveryService", "ProviderFailure"),
    "drift": ("CAPABILITY_DRIFT_SCHEMA_ID", "compare_snapshots", "decode_drift", "encode_drift"),
    "filesystem": ("FilesystemMetadataProvider", "InstallerContentClaim", "InstallerManifestIndex"),
    "frontmatter": ("FrontmatterError", "parse_frontmatter", "read_frontmatter_stream"),
    "merge": ("CapabilityMergeError", "merge_observations"),
    "models": (
        "AuthState",
        "Availability",
        "AvailabilityResult",
        "Capability",
        "CapabilityDrift",
        "CapabilityKind",
        "CapabilitySnapshot",
        "Compatibility",
        "DriftKind",
        "Eligibility",
        "Exposure",
        "FieldObservation",
        "Freshness",
        "Presence",
        "ProvenanceRecord",
        "Requirement",
        "RiskAvailability",
        "RiskLevel",
        "SCHEMA_VERSION",
        "SideEffect",
        "TrustLevel",
    ),
    "providers": (
        "CapabilityObservation",
        "CapabilityProvider",
        "DiscoveryContext",
        "ProviderResult",
    ),
    "schema_registry": ("CAPABILITY_SCHEMA_REGISTRY",),
    "snapshot": ("build_snapshot", "rebuild_snapshot_id"),
})
