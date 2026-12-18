"""
Integration tests for:
  - routes/calendar_routes.py   (POST /generate-default-calendar, GET /calendar-view)
  - routes/dashboard_routes.py  (GET /dashboard)
"""

import pytest
from datetime import date, timedelta
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient


@pytest.fixture
def api():
    from main import app
    with TestClient(app) as c:
        yield c


# ──────────────────────────────────────────────
# POST /generate-default-calendar
# ──────────────────────────────────────────────

class TestGenerateDefaultCalendarRoute:

    @pytest.mark.integration
    def test_success_returns_200(self, api):
        conn = MagicMock()
        cursor = MagicMock()
        conn.cursor.return_value = cursor

        with patch("services.calendar_service.get_db_connection", return_value=conn):
            resp = api.post("/generate-default-calendar")

        assert resp.status_code == 200
        assert "calendar generated" in resp.json()["message"].lower()

    @pytest.mark.integration
    def test_db_failure_returns_500(self, api):
        conn = MagicMock()
        cursor = MagicMock()
        cursor.execute.side_effect = Exception("DB failure")
        conn.cursor.return_value = cursor

        with patch("services.calendar_service.get_db_connection", return_value=conn):
            resp = api.post("/generate-default-calendar")

        assert resp.status_code == 500

    @pytest.mark.integration
    def test_response_contains_message_key(self, api):
        conn = MagicMock()
        cursor = MagicMock()
        conn.cursor.return_value = cursor

        with patch("services.calendar_service.get_db_connection", return_value=conn):
            resp = api.post("/generate-default-calendar")

        assert "message" in resp.json()


# ──────────────────────────────────────────────
# GET /calendar-view
# ──────────────────────────────────────────────

class TestCalendarViewRoute:

    @pytest.mark.integration
    def test_returns_events_list(self, api):
        row = ("Sleep", date.today(), "00:00", "06:30", "fixed")

        conn = MagicMock()
        cursor = MagicMock()
        cursor.fetchall.return_value = [row]
        conn.cursor.return_value = cursor

        with patch("services.calendar_service.get_db_connection", return_value=conn):
            resp = api.get("/calendar-view")

        assert resp.status_code == 200
        body = resp.json()
        assert "events" in body
        assert len(body["events"]) == 1
        assert body["events"][0]["title"] == "Sleep"
        assert body["events"][0]["type"] == "fixed"

    @pytest.mark.integration
    def test_empty_db_returns_empty_events(self, api):
        conn = MagicMock()
        cursor = MagicMock()
        cursor.fetchall.return_value = []
        conn.cursor.return_value = cursor

        with patch("services.calendar_service.get_db_connection", return_value=conn):
            resp = api.get("/calendar-view")

        assert resp.status_code == 200
        assert resp.json()["events"] == []

    @pytest.mark.integration
    def test_event_start_contains_T_separator(self, api):
        row = ("Meeting", date.today(), "09:00", "10:00", "fixed")

        conn = MagicMock()
        cursor = MagicMock()
        cursor.fetchall.return_value = [row]
        conn.cursor.return_value = cursor

        with patch("services.calendar_service.get_db_connection", return_value=conn):
            resp = api.get("/calendar-view")

        event = resp.json()["events"][0]
        assert "T" in event["start"]
        assert "T" in event["end"]

    @pytest.mark.integration
    def test_db_failure_returns_500(self, api):
        conn = MagicMock()
        cursor = MagicMock()
        cursor.execute.side_effect = Exception("DB error")
        conn.cursor.return_value = cursor

        with patch("services.calendar_service.get_db_connection", return_value=conn):
            resp = api.get("/calendar-view")

        assert resp.status_code == 500


# ──────────────────────────────────────────────
# GET /dashboard
# ──────────────────────────────────────────────

class TestDashboardRoute:

    def _setup_cursor(self, total=5, completed=2, pending=3, planned=8, risk=1):
        cursor = MagicMock()
        cursor.fetchone.side_effect = [
            (total,), (completed,), (pending,), (planned,), (risk,)
        ]
        cursor.fetchall.side_effect = [
            [("study", 3), ("fitness", 2)],
            [("high", 4), ("medium", 1)],
            [("Mon", 3), ("Tue", 5)],
        ]
        return cursor

    @pytest.mark.integration
    def test_returns_200_with_dashboard_key(self, api):
        conn = MagicMock()
        cursor = self._setup_cursor()
        conn.cursor.return_value = cursor

        with patch("services.dashboard_service.get_db_connection", return_value=conn):
            resp = api.get("/dashboard")

        assert resp.status_code == 200
        assert "dashboard" in resp.json()

    @pytest.mark.integration
    def test_dashboard_contains_expected_keys(self, api):
        conn = MagicMock()
        cursor = self._setup_cursor()
        conn.cursor.return_value = cursor

        with patch("services.dashboard_service.get_db_connection", return_value=conn):
            resp = api.get("/dashboard")

        dashboard = resp.json()["dashboard"]
        for key in ["total_tasks", "completed_tasks", "pending_tasks",
                    "planned_slots", "deadline_risk", "completion_rate",
                    "goal_labels", "goal_values", "priority_labels",
                    "priority_values", "workload_labels", "workload_values",
                    "improvement_tips"]:
            assert key in dashboard, f"Missing key: {key}"

    @pytest.mark.integration
    def test_completion_rate_is_correct(self, api):
        conn = MagicMock()
        cursor = self._setup_cursor(total=4, completed=2)
        conn.cursor.return_value = cursor

        with patch("services.dashboard_service.get_db_connection", return_value=conn):
            resp = api.get("/dashboard")

        assert resp.json()["dashboard"]["completion_rate"] == 50.0

    @pytest.mark.integration
    def test_improvement_tips_is_non_empty_list(self, api):
        conn = MagicMock()
        cursor = self._setup_cursor()
        conn.cursor.return_value = cursor

        with patch("services.dashboard_service.get_db_connection", return_value=conn):
            resp = api.get("/dashboard")

        tips = resp.json()["dashboard"]["improvement_tips"]
        assert isinstance(tips, list)
        assert len(tips) > 0

    @pytest.mark.integration
    def test_db_failure_returns_500(self, api):
        conn = MagicMock()
        cursor = MagicMock()
        cursor.execute.side_effect = Exception("DB error")
        conn.cursor.return_value = cursor

        with patch("services.dashboard_service.get_db_connection", return_value=conn):
            resp = api.get("/dashboard")

        assert resp.status_code == 500
