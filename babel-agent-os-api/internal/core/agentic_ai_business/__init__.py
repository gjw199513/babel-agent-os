"""Backend contracts for the Agentic AI business solution line.

The three solutions registered by the section 12-20 plan share a small
runtime boundary: a manifest is validated before execution, deterministic
workers report a structured status, and completion is only true when required
artifacts (including read-back evidence for external writes) are present.
"""

from .runtime import (
    REQUIRED_MANIFEST_KEYS,
    REQUIRED_ROLES,
    build_run_receipt,
    validate_manifest,
)

__all__ = ["REQUIRED_MANIFEST_KEYS", "REQUIRED_ROLES", "build_run_receipt", "validate_manifest"]
