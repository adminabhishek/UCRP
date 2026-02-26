"""
app/core/enums.py
------------------
All enumerated constants for UCRP (Phases 1-3 combined).

Using Python Enum (with str mixin) ensures:
  - Values are stored as plain strings in MongoDB
  - FastAPI auto-generates correct OpenAPI schema choices
  - Typo-safe usage throughout the codebase

IMPORTANT: Do not change enum values after data has been written to MongoDB
without a migration script.
"""

from enum import Enum


# ── User Roles ────────────────────────────────────────────────────────────────

class UserRole(str, Enum):
    """
    Hierarchy (lowest → highest privilege):
      CITIZEN → DEPARTMENT_OFFICER → DEPARTMENT_ADMIN → SUPER_ADMIN
    """
    CITIZEN = "citizen"
    DEPARTMENT_OFFICER = "department_officer"
    DEPARTMENT_ADMIN = "department_admin"
    SUPER_ADMIN = "super_admin"


# ── Complaint Status ──────────────────────────────────────────────────────────

class ComplaintStatus(str, Enum):
    """
    Lifecycle of a complaint from submission to closure.

    Flow:
      SUBMITTED → ROUTED → ASSIGNED → IN_PROGRESS → RESOLVED
                                   ↘ REJECTED
                                   ↘ ESCALATED → IN_PROGRESS
    """
    SUBMITTED = "submitted"         # Just created, not yet routed
    ROUTED = "routed"               # AI routing completed, awaiting assignment
    ASSIGNED = "assigned"           # Assigned to an officer
    IN_PROGRESS = "in_progress"     # Officer is actively working on it
    RESOLVED = "resolved"           # Marked resolved by officer/admin
    CLOSED = "closed"               # Confirmed resolved, no re-open possible
    REJECTED = "rejected"           # Invalid complaint or duplicate
    ESCALATED = "escalated"         # Escalated due to SLA breach or citizen escalation


# ── Complaint Priority ────────────────────────────────────────────────────────

class ComplaintPriority(str, Enum):
    """
    Priority score buckets.
    Computed by the AI priority scoring engine.
    Default is MEDIUM on submission.
    """
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


# ── Complaint Categories ──────────────────────────────────────────────────────

class ComplaintCategory(str, Enum):
    """
    Initial deployment categories as specified in the project brief.
    New categories can be added here + to the routing engine.
    """
    GARBAGE_SANITATION = "garbage_sanitation"
    WATER_LEAKAGE = "water_leakage"
    ELECTRICITY_STREETLIGHT = "electricity_streetlight"
    ROAD_POTHOLE = "road_pothole"
    SEWER_BLOCKAGE = "sewer_blockage"
    POLICE_SAFETY = "police_safety"
    OTHER = "other"                 # Fallback when AI cannot classify


# ── Department Status ─────────────────────────────────────────────────────────

class DepartmentStatus(str, Enum):
    """Operational status of a government department on the platform."""
    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"


# ── Notification Channel ──────────────────────────────────────────────────────

class NotificationChannel(str, Enum):
    """
    Delivery channels for notifications.
    Phase 1: EMAIL only.
    Phase 2+: SMS and PUSH.
    """
    EMAIL = "email"
    SMS = "sms"
    PUSH = "push"


# ── Notification Status ───────────────────────────────────────────────────────

class NotificationStatus(str, Enum):
    """Delivery status of an outbound notification."""
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"
