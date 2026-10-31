"""
ParkSmart — Bug Report Domain Model (TQM Q09)
============================================
"""

from dataclasses import dataclass
from typing import Optional


@dataclass
class BugReport:
    bug_id: str
    title: str
    description: str
    steps_to_reproduce: Optional[str]
    expected_result: Optional[str]
    actual_result: Optional[str]
    severity: str  # Low, Medium, High, Critical
    priority: str  # Low, Medium, High, Urgent
    reported_by_user_id: int
    assigned_to_user_id: Optional[int]
    status: str = "Open"  # Open, In Progress, Resolved, Closed, Reopened
    resolution_notes: Optional[str] = None
    reported_at: Optional[str] = None
    resolved_at: Optional[str] = None
    reporter_username: Optional[str] = None
    assignee_username: Optional[str] = None

