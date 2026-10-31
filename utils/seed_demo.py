"""
ParkSmart — Optional Demonstration Data Seeder
==============================================
Populates realistic demonstration records clearly tagged as DEMO data.
Complies with TQM Q09 and Rule 13 (realistic sample data clearly identified).
Uses PBKDF2 hashing for all demo passwords.
"""

from datetime import datetime, timedelta
from database.connection import get_connection
from database.schema import initialize_database
from database.repositories import UserRepository, SlotRepository, ParkingRecordRepository, BugRepository
from utils.security import hash_password, generate_salt
from utils.helpers import now_iso
from models.bug_report import BugReport


def seed_realistic_demo_data():
    conn = get_connection()
    initialize_database(conn)

    user_repo = UserRepository(conn)
    slot_repo = SlotRepository(conn)
    record_repo = ParkingRecordRepository(conn)
    bug_repo = BugRepository(conn)

    # 1. Create Demo Admin if none exists
    admin_user = user_repo.get_by_username("admin")
    if not admin_user:
        salt = generate_salt()
        pwd_hash = hash_password("Admin@1234", salt)
        admin_id = user_repo.create("admin", pwd_hash, salt, "Demonstration Administrator", 1)
        print(f"Created Demo Admin: username='admin', password='Admin@1234'")
    else:
        admin_id = admin_user.user_id

    # 2. Create Demo Attendant if none exists
    attendant_user = user_repo.get_by_username("attendant_demo")
    if not attendant_user:
        salt = generate_salt()
        pwd_hash = hash_password("Attendant@1234", salt)
        attendant_id = user_repo.create("attendant_demo", pwd_hash, salt, "Rajesh Attendant (Demo)", 2)
        print(f"Created Demo Attendant: username='attendant_demo', password='Attendant@1234'")
    else:
        attendant_id = attendant_user.user_id

    # 3. Seed sample vehicle records (some exited, some currently parked)
    now = datetime.now()
    sample_records = [
        # (reg, type, cust_name, phone, slot, entry_offset_hrs, exit_offset_hrs, fee, receipt)
        ("MH 12 AB 1001", "Car", "Rohan Sharma (Demo)", "9876543210", "P001", 4, 1, 90.0, "REC-20261031-0001"),
        ("DL 01 CD 2002", "Car", "Pooja Verma (Demo)", "9811223344", "P002", 3, 0.5, 90.0, "REC-20261031-0002"),
        ("KA 05 EF 3003", "Bike", "Anil Kumar (Demo)", "9988776655", "P003", 2, 0.2, 30.0, "REC-20261031-0003"),
        ("HR 26 GH 4004", "Scooter", "Kavita Singh (Demo)", "9123456780", "P004", 5, 2, 45.0, "REC-20261031-0004"),
        # Actively parked vehicles
        ("TN 07 IJ 5005", "Car", "David Raj (Demo)", "9445566778", "P005", 2, None, None, None),
        ("TS 09 KL 6006", "Car", "Suresh Reddy (Demo)", "9332211009", "P006", 1, None, None, None),
        ("GJ 01 MN 7007", "Bike", "Meera Patel (Demo)", "9778899001", "P007", 0.5, None, None, None),
    ]

    for reg, vtype, cust, phone, slot_id, in_hrs, out_hrs, fee, receipt in sample_records:
        # Check if already seeded
        existing = record_repo.get_active_by_vehicle(reg)
        if existing:
            continue

        entry_time = (now - timedelta(hours=in_hrs)).strftime("%Y-%m-%d %H:%M:%S")
        rec_id = record_repo.create_entry(
            vehicle_number=reg,
            vehicle_type=vtype,
            customer_name=cust,
            customer_phone=phone,
            slot_id=slot_id,
            entry_by_user_id=attendant_id,
            hourly_rate_applied=30.0,
            entry_time=entry_time
        )

        if out_hrs is not None:
            exit_time = (now - timedelta(hours=out_hrs)).strftime("%Y-%m-%d %H:%M:%S")
            duration_mins = int((in_hrs - out_hrs) * 60)
            record_repo.complete_exit(
                record_id=rec_id,
                exit_time=exit_time,
                exit_by_user_id=attendant_id,
                duration_minutes=duration_mins,
                total_amount=fee,
                receipt_number=receipt
            )
            slot_repo.update_status(slot_id, "Available")
        else:
            slot_repo.update_status(slot_id, "Occupied")

    # 4. Seed sample TQM Q09 Defect record
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM bug_reports;")
    if cur.fetchone()[0] == 0:
        demo_bug = BugReport(
            bug_id="BUG-001",
            title="Monospace column alignment during thermal receipt printing",
            description="On high DPI Windows displays, table columns in the text receipt preview had minor alignment shifts.",
            steps_to_reproduce="1. Complete vehicle checkout\n2. Open Receipt Modal\n3. Inspect total amount column",
            expected_result="Column aligns exactly with divider line",
            actual_result="Slight 2-character shift",
            severity="Medium",
            priority="High",
            reported_by_user_id=attendant_id,
            assigned_to_user_id=admin_id,
            status="Resolved",
            resolution_notes="Adjusted monospace receipt tab-stops to 40-character fixed width in parking_service.py",
            reported_at=(now - timedelta(days=2)).strftime("%Y-%m-%d %H:%M:%S"),
            resolved_at=(now - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S")
        )
        bug_repo.create(demo_bug)

    conn.commit()
    conn.close()


if __name__ == "__main__":
    seed_realistic_demo_data()

