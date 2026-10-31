"""
ParkSmart — Bug Tracking & Defect Management Service (TQM Q09)
=============================================================
Manages software defects, reproduction steps, severity lifecycles,
and quality metrics for TQM Goal Q09 (Reduce Bugs).
"""

import os
import csv
from typing import List, Dict, Any, Optional
from datetime import datetime
from database.connection import get_connection
from database.repositories import BugRepository, AuditRepository, UserRepository
from models.bug_report import BugReport
from utils.exceptions import ValidationError, ParkSmartError
from utils.helpers import now_iso
from utils.logger import log_info, log_error
from config.settings import EXPORT_DIR


class BugService:
    def __init__(self, conn=None):
        self._conn = conn

    def _get_conn(self):
        if self._conn:
            return self._conn
        return get_connection()

    def create_bug(
        self,
        title: str,
        description: str,
        severity: str,
        priority: str,
        reported_by_user_id: int,
        reporter_username: str,
        steps_to_reproduce: Optional[str] = None,
        expected_result: Optional[str] = None,
        actual_result: Optional[str] = None,
        assigned_to_user_id: Optional[int] = None
    ) -> BugReport:
        """Creates and logs a new defect report conforming to TQM Q09 standards."""
        if not title or not title.strip():
            raise ValidationError("Bug title cannot be empty.", field="title")
        if not description or not description.strip():
            raise ValidationError("Bug description cannot be empty.", field="description")

        valid_severities = ("Low", "Medium", "High", "Critical")
        if severity not in valid_severities:
            raise ValidationError(f"Invalid severity '{severity}'. Allowed: {', '.join(valid_severities)}")

        valid_priorities = ("Low", "Medium", "High", "Urgent")
        if priority not in valid_priorities:
            raise ValidationError(f"Invalid priority '{priority}'. Allowed: {', '.join(valid_priorities)}")

        conn = self._get_conn()
        bug_repo = BugRepository(conn)
        audit_repo = AuditRepository(conn)

        bug_id = bug_repo.get_next_bug_id()
        reported_at = now_iso()

        bug = BugReport(
            bug_id=bug_id,
            title=title.strip(),
            description=description.strip(),
            steps_to_reproduce=steps_to_reproduce.strip() if steps_to_reproduce else None,
            expected_result=expected_result.strip() if expected_result else None,
            actual_result=actual_result.strip() if actual_result else None,
            severity=severity,
            priority=priority,
            reported_by_user_id=reported_by_user_id,
            assigned_to_user_id=assigned_to_user_id,
            status="Open",
            reported_at=reported_at
        )

        bug_repo.create(bug)
        audit_repo.log(
            action="BUG_REPORTED",
            module="bug_service",
            details=f"Defect {bug_id} [{severity}/{priority}] '{title.strip()}' logged by {reporter_username}.",
            user_id=reported_by_user_id,
            username=reporter_username
        )
        conn.commit()
        log_info("bug_service", "create_bug", f"Bug {bug_id} created: {title}")
        return bug

    def update_status(
        self,
        bug_id: str,
        new_status: str,
        user_id: int,
        username: str,
        resolution_notes: Optional[str] = None,
        assigned_to_user_id: Optional[int] = None
    ):
        """Updates bug status (Open, In Progress, Resolved, Closed, Reopened) with resolution notes."""
        valid_statuses = ("Open", "In Progress", "Resolved", "Closed", "Reopened")
        if new_status not in valid_statuses:
            raise ValidationError(f"Invalid bug status '{new_status}'. Allowed: {', '.join(valid_statuses)}")

        conn = self._get_conn()
        bug_repo = BugRepository(conn)
        audit_repo = AuditRepository(conn)

        bug_repo.update_status(
            bug_id=bug_id,
            new_status=new_status,
            resolution_notes=resolution_notes.strip() if resolution_notes else None,
            assigned_to_user_id=assigned_to_user_id
        )

        audit_repo.log(
            action="BUG_STATUS_CHANGED",
            module="bug_service",
            details=f"Defect {bug_id} updated to '{new_status}' by {username}. Notes: {resolution_notes or 'None'}",
            user_id=user_id,
            username=username
        )
        conn.commit()
        log_info("bug_service", "update_status", f"Bug {bug_id} status changed to {new_status}")

    def list_bugs(self, status_filter: str = "All", severity_filter: str = "All") -> List[BugReport]:
        """Lists bug reports matching optional status and severity filters."""
        conn = self._get_conn()
        bug_repo = BugRepository(conn)
        return bug_repo.list_all(status_filter=status_filter, severity_filter=severity_filter)

    def get_statistics(self) -> Dict[str, Any]:
        """Returns defect counts for TQM Pareto analysis and status metrics."""
        conn = self._get_conn()
        bug_repo = BugRepository(conn)
        return bug_repo.get_statistics()

    def export_bugs_to_csv(self, filepath: str = None) -> str:
        """Exports defect tracker records to a structured CSV file for TQM audits."""
        conn = self._get_conn()
        bug_repo = BugRepository(conn)
        bugs = bug_repo.list_all()

        target_path = filepath
        if not target_path:
            os.makedirs(EXPORT_DIR, exist_ok=True)
            filename = f"bug_reports_q09_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            target_path = str(EXPORT_DIR / filename)

        with open(target_path, mode="w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "Bug ID", "Title", "Severity", "Priority", "Status",
                "Reported By", "Reported At", "Assigned To", "Resolved At",
                "Description", "Steps to Reproduce", "Expected Result", "Actual Result", "Resolution Notes"
            ])
            for b in bugs:
                writer.writerow([
                    b.bug_id, b.title, b.severity, b.priority, b.status,
                    b.reporter_username or "", b.reported_at or "",
                    b.assignee_username or "Unassigned", b.resolved_at or "",
                    b.description, b.steps_to_reproduce or "",
                    b.expected_result or "", b.actual_result or "",
                    b.resolution_notes or ""
                ])

        log_info("bug_service", "export_bugs_to_csv", f"Exported {len(bugs)} bug reports to {target_path}")
        return target_path

