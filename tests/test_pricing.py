"""
ParkSmart — Parking Pricing Service Unit Tests
==============================================
Verifies rate lookups, Decimal fee calculations, vehicle multipliers,
grace periods, minimum charges, and audit history.
Follows TQM Q09 (Reduce Bugs).
"""

import unittest
from database.connection import get_connection
from database.schema import initialize_database
from services.pricing_service import PricingService
from database.repositories import UserRepository
from utils.exceptions import ValidationError, SlotUnavailableError


class TestPricingService(unittest.TestCase):
    def setUp(self):
        self.conn = get_connection(":memory:")
        initialize_database(self.conn)
        self.pricing = PricingService(conn=self.conn)

    def tearDown(self):
        self.conn.close()

    def test_slot_rate_lookup(self):
        # All parking bays share uniform base rate; pricing varies strictly by vehicle type
        rate_p001 = self.pricing.get_slot_rate("P001")
        self.assertEqual(rate_p001, 30.00)

        rate_p019 = self.pricing.get_slot_rate("P019")
        self.assertEqual(rate_p019, 30.00)

        self.assertEqual(self.pricing.get_vehicle_hourly_rate("Car"), 30.00)
        self.assertEqual(self.pricing.get_vehicle_hourly_rate("Bike"), 15.00)
        self.assertEqual(self.pricing.get_vehicle_hourly_rate("Scooter"), 15.00)
        self.assertEqual(self.pricing.get_vehicle_hourly_rate("Other"), 45.00)

        with self.assertRaises(SlotUnavailableError):
            self.pricing.get_slot_rate("NON_EXISTENT")

    def test_grace_period_calculation(self):
        # Exiting within 15 minutes should be ₹0.00
        bill_10m = self.pricing.calculate_bill(
            base_hourly_rate=50.0,
            vehicle_type="Car",
            duration_minutes=10
        )
        self.assertTrue(bill_10m["is_grace_period"])
        self.assertEqual(bill_10m["total_amount"], 0.00)

        bill_15m = self.pricing.calculate_bill(
            base_hourly_rate=50.0,
            vehicle_type="Car",
            duration_minutes=15
        )
        self.assertTrue(bill_15m["is_grace_period"])
        self.assertEqual(bill_15m["total_amount"], 0.00)

    def test_hourly_rounding_and_calculation(self):
        # 16 minutes -> 1 hour chargeable (exceeded 15m grace)
        bill_16m = self.pricing.calculate_bill(
            base_hourly_rate=30.0,
            vehicle_type="Car",
            duration_minutes=16
        )
        self.assertFalse(bill_16m["is_grace_period"])
        self.assertEqual(bill_16m["chargeable_hours"], 1)
        self.assertEqual(bill_16m["total_amount"], 30.00)

        # 65 minutes -> 2 hours chargeable
        bill_65m = self.pricing.calculate_bill(
            base_hourly_rate=30.0,
            vehicle_type="Car",
            duration_minutes=65
        )
        self.assertEqual(bill_65m["chargeable_hours"], 2)
        self.assertEqual(bill_65m["total_amount"], 60.00)

    def test_vehicle_multipliers(self):
        # Bike has 0.5x multiplier
        bill_bike = self.pricing.calculate_bill(
            base_hourly_rate=40.0,
            vehicle_type="Bike",
            duration_minutes=60
        )
        self.assertEqual(bill_bike["effective_hourly_rate"], 20.00)
        self.assertEqual(bill_bike["total_amount"], 20.00)

        # Other has 1.5x multiplier
        bill_other = self.pricing.calculate_bill(
            base_hourly_rate=40.0,
            vehicle_type="Other",
            duration_minutes=60
        )
        self.assertEqual(bill_other["effective_hourly_rate"], 60.00)
        self.assertEqual(bill_other["total_amount"], 60.00)

    def test_minimum_charge_enforcement(self):
        # Even if base rate is low (e.g. ₹10 for 1 hr), minimum fee of ₹20 applies
        bill_min = self.pricing.calculate_bill(
            base_hourly_rate=10.0,
            vehicle_type="Car",
            duration_minutes=30,
            custom_grace_period=5,
            custom_min_charge=20.0
        )
        self.assertEqual(bill_min["subtotal"], 10.00)
        self.assertEqual(bill_min["total_amount"], 20.00)

    def test_update_slot_pricing_and_audit(self):
        # Create an admin user for user_id foreign key
        user_repo = UserRepository(self.conn)
        from utils.security import hash_password, generate_salt
        salt = generate_salt()
        pwd_hash = hash_password("Pass1234", salt)
        admin_id = user_repo.create("pricing_admin", pwd_hash, salt, "Price Admin", 1)
        self.conn.commit()

        # Update P001 rate & audit log
        self.pricing.update_slot_pricing(
            slot_id="P001",
            new_rate=45.0,
            category="General",
            changed_by_user_id=admin_id,
            username="pricing_admin",
            reason="Special zone upgrade"
        )

        # Verify new rate
        new_rate = self.pricing.get_slot_rate("P001")
        self.assertEqual(new_rate, 45.00)

        # Verify audit history
        history = self.pricing.get_pricing_history("P001")
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["old_rate"], 30.00)
        self.assertEqual(history[0]["new_rate"], 45.00)
        self.assertEqual(history[0]["reason"], "Special zone upgrade")

    def test_negative_fee_rejected(self):
        with self.assertRaises(ValidationError):
            self.pricing.update_slot_pricing(
                slot_id="P001",
                new_rate=-25.0,
                category="Standard",
                changed_by_user_id=1,
                username="admin"
            )


if __name__ == "__main__":
    unittest.main()

