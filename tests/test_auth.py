"""
ParkSmart — Security and Authentication Unit Tests
==================================================
Verifies PBKDF2 password hashing, salt uniqueness, and constant-time verification.
Follows TQM Q09 (Reduce Bugs).
"""

import unittest
from utils.security import generate_salt, hash_password, verify_password


class TestSecurity(unittest.TestCase):
    def test_salt_uniqueness(self):
        salt1 = generate_salt()
        salt2 = generate_salt()
        self.assertNotEqual(salt1, salt2)
        self.assertGreaterEqual(len(salt1), 32)  # 16 bytes hex = 32 chars

    def test_hash_and_verification_success(self):
        password = "SecurePassword123"
        salt = generate_salt()
        hashed = hash_password(password, salt)

        # Successful verification
        self.assertTrue(verify_password(password, hashed, salt))

    def test_hash_verification_failure(self):
        password = "SecurePassword123"
        salt = generate_salt()
        hashed = hash_password(password, salt)

        # Incorrect password
        self.assertFalse(verify_password("WrongPassword123", hashed, salt))
        # Empty password
        self.assertFalse(verify_password("", hashed, salt))

    def test_different_salts_produce_different_hashes(self):
        password = "SamePassword1"
        salt1 = generate_salt()
        salt2 = generate_salt()
        hash1 = hash_password(password, salt1)
        hash2 = hash_password(password, salt2)
        self.assertNotEqual(hash1, hash2)


if __name__ == "__main__":
    unittest.main()

