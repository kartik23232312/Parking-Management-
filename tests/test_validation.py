"""
ParkSmart — Validation Unit Tests
=================================
Verifies input validation routines conforming to TQM Q09 (Reduce Bugs).
"""

import unittest
from utils.validators import (
    validate_registration_number,
    validate_vehicle_type,
    validate_phone_number,
    validate_username,
    validate_password_strength,
    validate_parking_fee,
    validate_capacity,
    validate_slot_category
)
from utils.exceptions import ValidationError


class TestValidation(unittest.TestCase):
    def test_valid_registration_numbers(self):
        self.assertEqual(validate_registration_number("mh12ab1234"), "MH12AB1234")
        self.assertEqual(validate_registration_number("  dl 01 cd 5678 "), "DL 01 CD 5678")
        self.assertEqual(validate_registration_number("KA-05-NB-9999"), "KA-05-NB-9999")
        self.assertEqual(validate_registration_number("22bh1234ab"), "22BH1234AB")

    def test_invalid_registration_numbers(self):
        invalid_samples = [
            "",
            "   ",
            "ABC",          # too short
            "123456",       # digits only
            "ABCDEF",       # letters only
            "UK33333",      # missing series letters & invalid digit block
            "UKUKPKUK64",   # arbitrary alphanumeric string
            "MH12AB12",     # incomplete digits
            "A" * 25,       # too long
            "MH12@#$1234",  # invalid symbols
        ]
        for sample in invalid_samples:
            with self.assertRaises(ValidationError, msg=f"Should reject '{sample}'"):
                validate_registration_number(sample)

    def test_vehicle_type_validation(self):
        self.assertEqual(validate_vehicle_type("car"), "Car")
        self.assertEqual(validate_vehicle_type("BIKE"), "Bike")
        self.assertEqual(validate_vehicle_type("Scooter"), "Scooter")
        with self.assertRaises(ValidationError):
            validate_vehicle_type("Aeroplane")
        with self.assertRaises(ValidationError):
            validate_vehicle_type("")

    def test_phone_number_validation(self):
        self.assertEqual(validate_phone_number("9876543210"), "9876543210")
        self.assertEqual(validate_phone_number("+91 98765 43210"), "+919876543210")
        self.assertEqual(validate_phone_number(""), "")  # optional
        with self.assertRaises(ValidationError):
            validate_phone_number("1234")  # too short
        with self.assertRaises(ValidationError):
            validate_phone_number("abcdefghijk")

    def test_username_validation(self):
        self.assertEqual(validate_username("admin"), "admin")
        self.assertEqual(validate_username("john_doe-99"), "john_doe-99")
        with self.assertRaises(ValidationError):
            validate_username("ab")  # too short
        with self.assertRaises(ValidationError):
            validate_username("user name with space")
        with self.assertRaises(ValidationError):
            validate_username("user@name")

    def test_password_strength_validation(self):
        self.assertEqual(validate_password_strength("Admin123"), "Admin123")
        with self.assertRaises(ValidationError):
            validate_password_strength("12345")  # too short
        with self.assertRaises(ValidationError):
            validate_password_strength("pureletters")  # no number
        with self.assertRaises(ValidationError):
            validate_password_strength("12345678")  # no letter

    def test_parking_fee_validation(self):
        self.assertEqual(validate_parking_fee(30), 30.0)
        self.assertEqual(validate_parking_fee("45.50"), 45.50)
        self.assertEqual(validate_parking_fee(0), 0.0)
        with self.assertRaises(ValidationError):
            validate_parking_fee(-10)
        with self.assertRaises(ValidationError):
            validate_parking_fee("abc")

    def test_capacity_validation(self):
        self.assertEqual(validate_capacity(20), 20)
        self.assertEqual(validate_capacity("50"), 50)
        with self.assertRaises(ValidationError):
            validate_capacity(0)
        with self.assertRaises(ValidationError):
            validate_capacity(1000)
        with self.assertRaises(ValidationError):
            validate_capacity("twenty")


if __name__ == "__main__":
    unittest.main()

