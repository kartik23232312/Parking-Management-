"""
ParkSmart — Reporting & Analytics Service
=========================================
Aggregates financial revenue, vehicle-type distributions, peak entry hours,
most-utilized parking slots, and staff productivity from SQLite.
Follows TQM Q09 (Reduce Bugs).
"""

import os
import csv
from typing import Dict, Any, List
from datetime import datetime, timedelta
from database.connection import get_connection
from config.settings import EXPORT_DIR, CURRENCY_SYMBOL
from utils.helpers import now_iso


class ReportService:
    def __init__(self, conn=None):
        self._conn = conn

    def _get_conn(self):
        if self._conn:
            return self._conn
        return get_connection()

    def get_financial_summary(self) -> Dict[str, float]:
        """Calculates total, monthly, weekly, and today's revenue."""
        conn = self._get_conn()
        cur = conn.cursor()
        now = datetime.now()
        today_str = now.strftime("%Y-%m-%d")
        week_ago_str = (now - timedelta(days=7)).strftime("%Y-%m-%d")
        month_str = now.strftime("%Y-%m")

        # Total revenue
        cur.execute("SELECT COALESCE(SUM(total_amount), 0.0) FROM parking_records WHERE exit_time IS NOT NULL;")
        total_rev = cur.fetchone()[0]

        # Today's revenue
        cur.execute("SELECT COALESCE(SUM(total_amount), 0.0) FROM parking_records WHERE exit_time LIKE ?;", (f"{today_str}%",))
        today_rev = cur.fetchone()[0]

        # Weekly revenue
        cur.execute("SELECT COALESCE(SUM(total_amount), 0.0) FROM parking_records WHERE exit_time >= ?;", (week_ago_str,))
        week_rev = cur.fetchone()[0]

        # Monthly revenue
        cur.execute("SELECT COALESCE(SUM(total_amount), 0.0) FROM parking_records WHERE exit_time LIKE ?;", (f"{month_str}%",))
        month_rev = cur.fetchone()[0]

        # Total vehicles count
        cur.execute("SELECT COUNT(*) FROM parking_records;")
        total_vehicles = cur.fetchone()[0]

        return {
            "total_revenue": total_rev,
            "today_revenue": today_rev,
            "week_revenue": week_rev,
            "month_revenue": month_rev,
            "total_vehicles": total_vehicles
        }

    def get_daily_revenue_trend(self, days: int = 7) -> Dict[str, list]:
        """Returns the last N days date labels and corresponding daily revenues."""
        conn = self._get_conn()
        cur = conn.cursor()
        labels = []
        values = []

        now = datetime.now()
        for i in range(days - 1, -1, -1):
            day = now - timedelta(days=i)
            day_str = day.strftime("%Y-%m-%d")
            display_label = day.strftime("%a %d")  # e.g. 'Mon 26'

            cur.execute(
                "SELECT COALESCE(SUM(total_amount), 0.0) FROM parking_records WHERE exit_time LIKE ?;",
                (f"{day_str}%",)
            )
            val = cur.fetchone()[0]
            labels.append(display_label)
            values.append(round(val, 2))

        return {"labels": labels, "values": values}

    def get_vehicle_type_distribution(self) -> Dict[str, tuple]:
        """Returns vehicle type distribution formatted for DonutChart: {type: (count, color)}."""
        conn = self._get_conn()
        cur = conn.cursor()
        cur.execute(
            "SELECT vehicle_type, COUNT(*) FROM parking_records GROUP BY vehicle_type;"
        )
        counts = {r[0]: r[1] for r in cur.fetchall()}

        colors = {
            "Car": "#3B82F6",
            "Bike": "#10B981",
            "Scooter": "#F59E0B",
            "Other": "#8B5CF6"
        }
        res = {}
        for vtype, color in colors.items():
            cnt = counts.get(vtype, 0)
            res[vtype] = (cnt, color)
        return res

    def get_most_used_slots(self, limit: int = 5) -> List[Dict[str, Any]]:
        """Returns top most utilized slots with floor info and revenue generated."""
        conn = self._get_conn()
        cur = conn.cursor()
        cur.execute(
            """SELECT r.slot_id, COALESCE(f.floor_name, 'Ground Floor (G)') as floor_name,
                      COUNT(r.record_id) as total_uses,
                      COALESCE(SUM(r.total_amount), 0.0) as revenue_generated
               FROM parking_records r
               JOIN parking_slots s ON r.slot_id = s.slot_id
               LEFT JOIN floors f ON s.floor_id = f.floor_id
               GROUP BY r.slot_id, f.floor_name
               ORDER BY total_uses DESC, revenue_generated DESC
               LIMIT ?;""",
            (limit,)
        )
        return [dict(row) for row in cur.fetchall()]

    def get_floor_utilization(self) -> List[Dict[str, Any]]:
        """Returns utilization and revenue metrics grouped by building floor."""
        conn = self._get_conn()
        cur = conn.cursor()
        cur.execute(
            """SELECT f.floor_id, f.floor_code, f.floor_name, f.floor_number, f.is_active,
                      COUNT(DISTINCT CASE WHEN s.is_enabled = 1 THEN s.slot_id END) AS total_slots,
                      COUNT(DISTINCT CASE WHEN s.is_enabled = 1 AND s.status = 'Occupied' THEN s.slot_id END) AS occupied_slots,
                      COUNT(r.record_id) AS total_uses,
                      COALESCE(SUM(r.total_amount), 0.0) AS revenue_generated
               FROM floors f
               LEFT JOIN parking_slots s ON s.floor_id = f.floor_id
               LEFT JOIN parking_records r ON r.slot_id = s.slot_id
               GROUP BY f.floor_id
               ORDER BY f.floor_number ASC, f.floor_id ASC;"""
        )
        rows = []
        for row in cur.fetchall():
            d = dict(row)
            d["is_active"] = bool(d["is_active"])
            rows.append(d)
        return rows

    def export_summary_csv(self, filepath: str = None) -> str:
        """Exports financial summary and slot performance metrics to CSV."""
        fin = self.get_financial_summary()
        top_slots = self.get_most_used_slots(limit=20)

        target_path = filepath
        if not target_path:
            os.makedirs(EXPORT_DIR, exist_ok=True)
            filename = f"financial_summary_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            target_path = str(EXPORT_DIR / filename)

        with open(target_path, mode="w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["PARKSMART EXECUTIVE FINANCIAL & PERFORMANCE REPORT"])
            writer.writerow(["Generated At", now_iso()])
            writer.writerow([])
            writer.writerow(["Financial Metric", f"Amount ({CURRENCY_SYMBOL})"])
            writer.writerow(["Today's Revenue", f"{fin['today_revenue']:.2f}"])
            writer.writerow(["This Week's Revenue", f"{fin['week_revenue']:.2f}"])
            writer.writerow(["This Month's Revenue", f"{fin['month_revenue']:.2f}"])
            writer.writerow(["All-Time Total Revenue", f"{fin['total_revenue']:.2f}"])
            writer.writerow(["Total Vehicles Processed", fin["total_vehicles"]])
            writer.writerow([])
            writer.writerow(["MOST UTILIZED PARKING SLOTS"])
            writer.writerow(["Slot ID", "Floor", "Total Uses", f"Revenue ({CURRENCY_SYMBOL})"])
            for s in top_slots:
                writer.writerow([s["slot_id"], s["floor_name"], s["total_uses"], f"{s['revenue_generated']:.2f}"])

        return target_path

