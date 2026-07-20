"""Backend-only building blocks for the Agentic AI projects in sections 12--20.

The package intentionally contains no browser/UI code.  External long-running
workers communicate through the small job protocol in :mod:`job_protocol`.
"""

from .job_protocol import JobRecord, JobStore
from .security_guardian import SecurityGuardianService
from .secret_auditor import SecretAuditorService
from .xhs_publisher import XhsPublisherService

__all__ = [
    "JobRecord",
    "JobStore",
    "SecurityGuardianService",
    "SecretAuditorService",
    "XhsPublisherService",
]
