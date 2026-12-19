import unittest
import run  # registers the extra API routes
from app import app

class SmokeTests(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True)
        self.client = app.test_client()

    def test_api_requires_login(self):
        response = self.client.get("/api/dashboard")
        self.assertEqual(response.status_code, 401)

    def test_admin_login_and_dashboard(self):
        response = self.client.post("/login", data={"username":"admin","password":"admin"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get("/api/dashboard").status_code, 200)

    def test_viewer_cannot_write(self):
        with self.client.session_transaction() as session:
            session["user"] = "readonly"
            session["role"] = "viewer"
        response = self.client.post("/api/employees", json={})
        self.assertEqual(response.status_code, 403)

if __name__ == "__main__":
    unittest.main()
