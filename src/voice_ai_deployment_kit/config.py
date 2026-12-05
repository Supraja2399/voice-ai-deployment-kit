"""Configuration for the Voice AI Deployment Kit."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_DIR.parent.parent
DATA_PATH = PROJECT_ROOT / "data" / "synthetic" / "docs.json"
CRM_PATH = PROJECT_ROOT / "data" / "synthetic" / "crm.json"
TRANSCRIPTS_PATH = PROJECT_ROOT / "data" / "synthetic" / "transcripts.json"

# Retrieval guardrails (tuned against the frozen eval set; see BUILD_NOTES.md)
CONFIDENCE_THRESHOLD = 0.10
MIN_TOKEN_COVERAGE = 2  # distinct query content tokens in the top document
TOP_K = 3

# Audit log: runtime location only, never inside the repo. Override with
# DEPLOYMENT_KIT_AUDIT_LOG to point it elsewhere. JSONL; each line is one
# approval request / confirmation / refusal event.
AUDIT_LOG_PATH = Path(
    os.environ.get(
        "DEPLOYMENT_KIT_AUDIT_LOG",
        str(Path(tempfile.gettempdir()) / "voice-ai-deployment-kit" / "audit.jsonl"),
    )
)

# Fictional client identity (synthetic data only).
CLIENT_NAME = "Blue Ridge Heating & Air"
CLIENT_PHONE = "804-555-0148"
# The client's own published phone number is not PII: the Verifier
# strips it before the PII-in-output check, so grounded answers that
# quote the office number are not refused. Caller-supplied numbers are
# still blocked by the Router's PII check.
CLIENT_PUBLIC_NUMBERS = ["804-555-0148"]

# Towns in the fictional service area (AREA-001) and towns explicitly
# not served (AREA-002). Booking requests from an unserved town are
# refused, never booked.
SERVED_TOWNS = [
    "Richmond", "Chesterfield", "Henrico", "Midlothian", "Glen Allen",
    "Short Pump", "Mechanicsville", "Ashland", "Hanover", "Goochland",
    "Powhatan", "Colonial Heights", "Petersburg",
]
UNSERVED_TOWNS = [
    "Charlottesville", "Virginia Beach", "Norfolk", "Roanoke",
    "Fredericksburg",
]
