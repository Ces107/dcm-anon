"""dcm-anon public entry point. Real logic lives in submodules; import from
here to keep the package surface stable. CLI: ``dcm-anon src dst``.
"""
from __future__ import annotations

from dcm_anon._version import __version__
from dcm_anon.actions import DEFAULT_REGISTRY, Action, ActionRegistry
from dcm_anon.audit import (
    AuditRecord,
    AuditSummary,
    ProcessingError,
    audit_sha256,
    render_markdown_report,
)
from dcm_anon.cli import main
from dcm_anon.dateshift import shift_dates
from dcm_anon.manifest import (
    ComplianceManifest,
    build_manifest,
    render_markdown,
    verify_manifest,
)
from dcm_anon.phi_table import BURNED_IN_TAG, PHI_TAGS, PLACEHOLDERS
from dcm_anon.pipeline import (
    AnonymizationConfig,
    ProgressCallback,
    TagSet,
    anonymize_file,
    anonymize_path,
    parse_keep_tag,
)
from dcm_anon.uid_mapper import UIDMapper
from dcm_anon.verify_output import VerificationResult, scan_outputs

__all__ = [
    "BURNED_IN_TAG",
    "DEFAULT_REGISTRY",
    "PHI_TAGS",
    "PLACEHOLDERS",
    "Action",
    "ActionRegistry",
    "AnonymizationConfig",
    "AuditRecord",
    "AuditSummary",
    "ComplianceManifest",
    "ProcessingError",
    "ProgressCallback",
    "TagSet",
    "UIDMapper",
    "VerificationResult",
    "__version__",
    "anonymize_file",
    "anonymize_path",
    "audit_sha256",
    "build_manifest",
    "main",
    "parse_keep_tag",
    "render_markdown",
    "render_markdown_report",
    "scan_outputs",
    "shift_dates",
    "verify_manifest",
]
