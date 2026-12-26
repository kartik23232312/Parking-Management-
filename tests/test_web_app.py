"""
ParkSmart — Web Application & REST API Tests
============================================
Exercises the WSGI application, signed session cookies, RBAC boundaries,
parking entry/exit endpoints, CSV exports, and static frontend serving.
"""

import io
import json
import os
import tempfile
import unittest

from web.app import create_app


class TestWebApp(unittest.TestCase):
    def setUp(self):
        fd, self.db_path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.app = create_app(db_path=self.db_path)

    def tearDown(self):
        for suffix in ("", "-wal", "-shm"):
            p = self.db_path + suffix
            if os.path.exists(p):
                try:
                    os.remove(p)
                except OSError:
                    pass

    def _call(self, method, path, body=None, cookie=None, query=""):
        raw_body = json.dumps(body).encode("utf-8") if body is not None else b""
        environ = {
            "REQUEST_METHOD": method,
            "PATH_INFO": path,
            "QUERY_STRING": query,
            "CONTENT_LENGTH": str(len(raw_body)),
            "wsgi.input": io.BytesIO(raw_body),
            "wsgi.url_scheme": "http",
        }
        if cookie:
            environ["HTTP_COOKIE"] = cookie

        captured = {}

        def start_response(status, headers):
            captured["status"] = int(status.split(" ", 1)[0])
            captured["headers"] = dict(headers)
            captured["raw_headers"] = headers

        chunks = self.app(environ, start_response)
        raw_resp = b"".join(chunks)
        ctype = captured["headers"].get("Content-Type", "")
        parsed = json.loads(raw_resp.decode("utf-8")) if "application/json" in ctype else raw_resp
        return captured["status"], captured["raw_headers"], parsed

    @staticmethod
    def _extract_cookie(raw_headers):
        for k, v in raw_headers:
            if k.lower() == "set-cookie" and "parksmart_session=" in v:
                return v.split(";", 1)[0]
        return None

    def test_static_assets_and_health(self):
        st, _, html = self._call("GET", "/")
        self.assertEqual(st, 200)
        self.assertIn(b"ParkSmart", html)
        self.assertIn(b"home-screen", html)
        self.assertIn(b"home-signin-btn", html)

        st_css, _, css = self._call("GET", "/styles.css")
        self.assertEqual(st_css, 200)
        self.assertIn(b"--bg-primary", css)
        self.assertIn(b".home-navbar", css)

        st_js, _, js = self._call("GET", "/app.js")
        self.assertEqual(st_js, 200)
        self.assertIn(b"/api/bootstrap", js)
        self.assertIn(b"renderHomeScreen", js)

        st_health, _, health = self._call("GET", "/api/health")
        self.assertEqual(st_health, 200)
        self.assertEqual(health["status"], "ok")

    def test_first_run_setup_rbac_and_full_parking_flow(self):
        # 1. Bootstrap reports first run & safe public home summary
        st, _, boot = self._call("GET", "/api/bootstrap")
        self.assertEqual(st, 200)
        self.assertTrue(boot["is_first_run"])
        self.assertIsNone(boot["user"])
        self.assertIn("public_summary", boot)
        self.assertGreater(boot["public_summary"]["total_slots"], 0)
        self.assertGreater(len(boot["public_summary"]["floors"]), 0)
        self.assertIn("vehicle_rates", boot)

        # 2. Protected route rejects unauthenticated access
        st_unauth, _, _ = self._call("GET", "/api/dashboard")
        self.assertEqual(st_unauth, 403)

        # 3. Setup initial admin
        st_setup, headers, setup_res = self._call(
            "POST",
            "/api/setup",
            body={
                "full_name": "Web Admin",
                "username": "webadmin",
                "password": "Password1",
                "confirm_password": "Password1",
            },
        )
        self.assertEqual(st_setup, 201)
        admin_cookie = self._extract_cookie(headers)
        self.assertIsNotNone(admin_cookie)
        self.assertTrue(setup_res["user"]["is_admin"])

        # 4. Second setup attempt is blocked
        st_dup_setup, _, _ = self._call(
            "POST",
            "/api/setup",
            body={
                "full_name": "Attacker",
                "username": "attacker",
                "password": "Password1",
                "confirm_password": "Password1",
            },
        )
        self.assertEqual(st_dup_setup, 403)

        # 5. Admin creates an Attendant employee
        st_emp, _, emp_res = self._call(
            "POST",
            "/api/employees",
            cookie=admin_cookie,
            body={
                "full_name": "Gate Attendant",
                "username": "gate_staff",
                "password": "StaffPass1",
                "role_name": "Attendant",
            },
        )
        self.assertEqual(st_emp, 201)
        emp_id = emp_res["employee"]["user_id"]

        # 6. Admin adjusts capacity, updates slot status, and sets vehicle-type pricing
        st_cap, _, cap_res = self._call(
            "POST",
            "/api/capacity",
            cookie=admin_cookie,
            body={"capacity": 22},
        )
        self.assertEqual(st_cap, 200)
        self.assertEqual(cap_res["new_capacity"], 22)

        st_status, _, _ = self._call(
            "POST",
            "/api/slots/P001/status",
            cookie=admin_cookie,
            body={"status": "Available"},
        )
        self.assertEqual(st_status, 200)

        st_rules, _, _ = self._call(
            "POST",
            "/api/billing-rules",
            cookie=admin_cookie,
            body={
                "grace_period_minutes": 15,
                "minimum_charge": 20.0,
                "vehicle_rates": {"Car": 50.0, "Bike": 20.0},
            },
        )
        self.assertEqual(st_rules, 200)

        # 7. Attendant logs in and checks RBAC boundaries
        st_login, att_headers, login_res = self._call(
            "POST",
            "/api/auth/login",
            body={"username": "gate_staff", "password": "StaffPass1"},
        )
        self.assertEqual(st_login, 200)
        att_cookie = self._extract_cookie(att_headers)
        self.assertFalse(login_res["user"]["is_admin"])

        # Attendant blocked from admin routes
        st_forbid_cap, _, _ = self._call(
            "POST", "/api/capacity", cookie=att_cookie, body={"capacity": 25}
        )
        self.assertEqual(st_forbid_cap, 403)

        st_forbid_rep, _, _ = self._call("GET", "/api/reports", cookie=att_cookie)
        self.assertEqual(st_forbid_rep, 403)

        # 8. Attendant previews vehicle-type pricing, registers entry, and checks out
        st_prev, _, prev_res = self._call(
            "POST",
            "/api/pricing/preview",
            cookie=att_cookie,
            body={"slot_id": "P001", "vehicle_type": "Car"},
        )
        self.assertEqual(st_prev, 200)
        self.assertEqual(prev_res["effective_rate"], 50.0)

        st_prev_bike, _, prev_bike_res = self._call(
            "POST",
            "/api/pricing/preview",
            cookie=att_cookie,
            body={"slot_id": "P001", "vehicle_type": "Bike"},
        )
        self.assertEqual(st_prev_bike, 200)
        self.assertEqual(prev_bike_res["effective_rate"], 20.0)

        st_entry, _, entry_res = self._call(
            "POST",
            "/api/parking/entry",
            cookie=att_cookie,
            body={
                "vehicle_number": "MH 12 XY 9999",
                "vehicle_type": "Car",
                "slot_id": "P001",
                "customer_name": "Test Driver",
                "customer_phone": "9876543210",
            },
        )
        self.assertEqual(st_entry, 201)
        rec_id = entry_res["record"]["record_id"]

        # Duplicate active vehicle rejected with 409
        st_dup_veh, _, _ = self._call(
            "POST",
            "/api/parking/entry",
            cookie=att_cookie,
            body={"vehicle_number": "MH 12 XY 9999", "vehicle_type": "Car", "slot_id": "P002"},
        )
        self.assertEqual(st_dup_veh, 409)

        # Search active & process exit
        st_active, _, active_res = self._call(
            "GET", "/api/parking/active", cookie=att_cookie, query="q=MH%2012%20XY%209999"
        )
        self.assertEqual(st_active, 200)
        self.assertTrue(active_res["found"])

        st_exit, _, exit_res = self._call(
            "POST",
            "/api/parking/exit",
            cookie=att_cookie,
            body={"record_id": rec_id, "payment_status": "Paid"},
        )
        self.assertEqual(st_exit, 200)
        self.assertIn("PARKSMART PARKING SYSTEM", exit_res["receipt_text"])
        self.assertIn("OFFICIAL PARKING RECEIPT", exit_res["receipt_html"])

        # Fetch historical receipt JSON & downloadable HTML receipt
        st_rec_json, _, rec_json = self._call(
            "GET", f"/api/records/{rec_id}/receipt", cookie=att_cookie
        )
        self.assertEqual(st_rec_json, 200)
        self.assertEqual(rec_json["receipt_number"], exit_res["receipt_number"])

        st_rec_dl, dl_headers, dl_body = self._call(
            "GET", f"/api/records/{rec_id}/receipt/download", cookie=att_cookie
        )
        self.assertEqual(st_rec_dl, 200)
        self.assertIn(b"OFFICIAL PARKING RECEIPT", dl_body)
        self.assertTrue(any("attachment" in v and ".html" in v for _, v in dl_headers))

        # 9. Bug tracker create + update + CSV exports
        st_bug, _, bug_res = self._call(
            "POST",
            "/api/bugs",
            cookie=att_cookie,
            body={
                "title": "Sample Web Defect",
                "description": "Test defect via web API",
                "severity": "Medium",
                "priority": "High",
            },
        )
        self.assertEqual(st_bug, 201)
        bug_id = bug_res["bug"]["bug_id"]

        st_bug_upd, _, _ = self._call(
            "POST",
            f"/api/bugs/{bug_id}/status",
            cookie=att_cookie,
            body={"status": "Resolved", "resolution_notes": "Verified via test"},
        )
        self.assertEqual(st_bug_upd, 200)

        st_csv, csv_headers, csv_body = self._call("GET", "/api/records/export", cookie=att_cookie)
        self.assertEqual(st_csv, 200)
        self.assertIn(b"MH 12 XY 9999", csv_body)
        self.assertTrue(any("attachment" in v for _, v in csv_headers))

        st_rep_csv, _, rep_csv_body = self._call("GET", "/api/reports/export", cookie=admin_cookie)
        self.assertEqual(st_rep_csv, 200)
        self.assertIn(b"PARKSMART EXECUTIVE FINANCIAL", rep_csv_body)

        # 10. Deactivating employee immediately invalidates their existing session cookie
        st_deact, _, _ = self._call(
            "POST",
            f"/api/employees/{emp_id}/status",
            cookie=admin_cookie,
            body={"is_active": False},
        )
        self.assertEqual(st_deact, 200)

        st_revoked, _, _ = self._call("GET", "/api/dashboard", cookie=att_cookie)
        self.assertEqual(st_revoked, 403)

    def test_concurrent_worker_boot_initialization(self):
        import threading

        fd, race_db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        errors = []
        barrier = threading.Barrier(4)

        def worker():
            try:
                barrier.wait(timeout=5)
                create_app(db_path=race_db)
            except Exception as exc:
                errors.append(exc)

        try:
            threads = [threading.Thread(target=worker) for _ in range(4)]
            for t in threads:
                t.start()
            for t in threads:
                t.join(timeout=15)
            self.assertEqual(errors, [], f"Concurrent boot failed: {errors}")
        finally:
            for suffix in ("", "-wal", "-shm"):
                p = race_db + suffix
                if os.path.exists(p):
                    try:
                        os.remove(p)
                    except OSError:
                        pass


if __name__ == "__main__":
    unittest.main()
