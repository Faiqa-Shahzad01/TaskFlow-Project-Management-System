import unittest
from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base, get_db, engine as app_engine
from backend.models import User
from backend.main import app


TEST_ENGINE = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=TEST_ENGINE, expire_on_commit=False)
Base.metadata.create_all(bind=TEST_ENGINE)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


class TaskFlowAPITests(unittest.TestCase):
    def setUp(self):
        Base.metadata.drop_all(bind=TEST_ENGINE)
        Base.metadata.create_all(bind=TEST_ENGINE)
        self.client = TestClient(app)
        self.token = self.register("Primary User", "primary@example.com")

    def tearDown(self):
        self.client.close()

    def register(self, name, email):
        response = self.client.post("/api/auth/register", json={
            "name": name,
            "email": email,
            "password": "secure-password-123",
        })
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()["token"]

    def headers(self, token=None):
        return {"Authorization": f"Bearer {token or self.token}"}

    def create_task(self, **overrides):
        payload = {
            "title": "Prepare release plan",
            "description": "Review milestones and owners.",
            "priority": "high",
            "status": "todo",
            "tag": "Planning",
            "due_date": (date.today() + timedelta(days=2)).isoformat(),
        }
        payload.update(overrides)
        response = self.client.post("/api/tasks/", json=payload, headers=self.headers())
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def test_register_login_and_profile(self):
        response = self.client.post("/api/auth/login", json={
            "email": "primary@example.com",
            "password": "secure-password-123",
        })
        self.assertEqual(response.status_code, 200, response.text)
        profile = self.client.get("/api/auth/me", headers=self.headers(response.json()["token"]))
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(profile.json()["email"], "primary@example.com")


    def test_legacy_password_is_upgraded_after_successful_login(self):
        import hashlib
        salt = "old-salt"
        password = "old-password-123"
        legacy = f"{salt}:{hashlib.sha256(f'{salt}{password}'.encode()).hexdigest()}"
        db = TestingSessionLocal()
        db.add(User(name="Legacy User", email="legacy@example.com", password_hash=legacy, avatar_color="#4f7cff"))
        db.commit()
        db.close()
        response = self.client.post("/api/auth/login", json={"email": "legacy@example.com", "password": password})
        self.assertEqual(response.status_code, 200, response.text)
        db = TestingSessionLocal()
        user = db.query(User).filter(User.email == "legacy@example.com").first()
        self.assertTrue(user.password_hash.startswith("pbkdf2_sha256$"))
        db.close()

    def test_duplicate_registration_is_rejected(self):
        response = self.client.post("/api/auth/register", json={
            "name": "Another User",
            "email": "primary@example.com",
            "password": "secure-password-123",
        })
        self.assertEqual(response.status_code, 409)

    def test_create_update_clear_due_date_and_completion_sync(self):
        task = self.create_task()
        task_id = task["id"]
        update = self.client.put(f"/api/tasks/{task_id}", json={"due_date": None}, headers=self.headers())
        self.assertEqual(update.status_code, 200, update.text)
        self.assertIsNone(update.json()["due_date"])

        complete = self.client.put(f"/api/tasks/{task_id}", json={"completed": True}, headers=self.headers())
        self.assertEqual(complete.status_code, 200, complete.text)
        self.assertTrue(complete.json()["completed"])
        self.assertEqual(complete.json()["status"], "completed")

        reopen = self.client.put(f"/api/tasks/{task_id}", json={"completed": False}, headers=self.headers())
        self.assertEqual(reopen.status_code, 200)
        self.assertFalse(reopen.json()["completed"])
        self.assertEqual(reopen.json()["status"], "todo")

    def test_invalid_priority_is_rejected(self):
        response = self.client.post("/api/tasks/", json={"title": "Bad priority", "priority": "critical"}, headers=self.headers())
        self.assertEqual(response.status_code, 422)

    def test_tasks_are_isolated_between_users(self):
        task = self.create_task()
        second_token = self.register("Second User", "second@example.com")
        other_list = self.client.get("/api/tasks/", headers=self.headers(second_token))
        self.assertEqual(other_list.status_code, 200)
        self.assertEqual(other_list.json(), [])
        foreign_edit = self.client.put(f"/api/tasks/{task['id']}", json={"title": "Hijack"}, headers=self.headers(second_token))
        self.assertEqual(foreign_edit.status_code, 404)

    def test_summary_and_csv_export(self):
        self.create_task(priority="urgent", due_date=(date.today() - timedelta(days=1)).isoformat())
        summary = self.client.get("/api/tasks/stats/summary", headers=self.headers())
        self.assertEqual(summary.status_code, 200)
        self.assertEqual(summary.json()["total"], 1)
        self.assertEqual(summary.json()["overdue"], 1)
        export = self.client.get("/api/tasks/export.csv", headers=self.headers())
        self.assertEqual(export.status_code, 200)
        self.assertIn("text/csv", export.headers.get("content-type", ""))
        self.assertIn("Prepare release plan", export.text)


    def test_csv_export_neutralises_spreadsheet_formulas(self):
        self.create_task(title="=HYPERLINK(\"https://example.invalid\",\"open\")")
        export = self.client.get("/api/tasks/export.csv", headers=self.headers())
        self.assertEqual(export.status_code, 200)
        self.assertIn("'=HYPERLINK", export.text)


    def test_page_and_logo_assets_are_served(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertIn("TaskFlow", self.client.get("/dashboard").text)
        logo = self.client.get("/static/taskflow-logo.png")
        self.assertEqual(logo.status_code, 200)
        self.assertIn("image/png", logo.headers.get("content-type", ""))

    def test_forged_token_is_rejected_by_protected_api(self):
        forged = "eyJhbGciOiJub25lIiwidHlwIjoiSldUIn0.eyJzdWIiOiIxIiwiZXhwIjo5OTk5OTk5OTk5fQ.signature"
        response = self.client.get("/api/tasks/", headers={"Authorization": f"Bearer {forged}"})
        self.assertEqual(response.status_code, 401)

    def test_health_endpoint(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")


if __name__ == "__main__":
    unittest.main()


def tearDownModule():
    TEST_ENGINE.dispose()
    app_engine.dispose()
