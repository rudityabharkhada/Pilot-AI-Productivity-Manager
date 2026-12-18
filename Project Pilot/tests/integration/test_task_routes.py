"""
Integration tests for routes/task_routes.py

All DB calls are patched at the service layer so no real database is needed.
Tests use FastAPI's TestClient to send live HTTP requests through the full
FastAPI middleware stack.

Covers:
  POST   /add-task            (valid, validation error, DB failure → 500)
  GET    /tasks               (empty, populated, DB failure → 500)
  DELETE /tasks/{task_id}     (success, DB failure → 500)
  PUT    /complete-task/{id}  (success, DB failure → 500)
  GET    /task-plan/{id}      (found, not found, DB failure → 500)
"""

import json
import pytest
from datetime import date, timedelta
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient


def _future(days=30):
    return str(date.today() + timedelta(days=days))


# ──────────────────────────────────────────────
# Shared task payload
# ──────────────────────────────────────────────

VALID_TASK = {
    "task_name": "Learn FastAPI",
    "deadline": _future(30),
    "priority": "high",
    "energy_level": "high",
    "focus_level": "medium",
    "goal_type": "study",
    "importance": "critical",
}

TASK_ROW = (
    1, "Learn FastAPI", date.today() + timedelta(days=30),
    "high", "high", "medium", "study", "critical",
    300, 75, "pending"
)


@pytest.fixture
def api():
    from main import app
    with TestClient(app) as c:
        yield c


# ──────────────────────────────────────────────
# POST /add-task
# ──────────────────────────────────────────────

class TestAddTaskRoute:

    @pytest.mark.integration
    def test_valid_task_returns_200_with_task_id(self, api):
        conn = MagicMock()
        cursor = MagicMock()
        cursor.fetchone.return_value = (42,)
        conn.cursor.return_value = cursor

        with patch("services.task_service.get_db_connection", return_value=conn):
            resp = api.post("/add-task", json=VALID_TASK)

        assert resp.status_code == 200
        body = resp.json()
        assert body["task_id"] == 42
        assert "Task added successfully" in body["message"]

    @pytest.mark.integration
    def test_missing_field_returns_422(self, api):
        bad = {k: v for k, v in VALID_TASK.items() if k != "task_name"}
        resp = api.post("/add-task", json=bad)
        assert resp.status_code == 422

    @pytest.mark.integration
    def test_invalid_deadline_format_returns_422(self, api):
        bad = {**VALID_TASK, "deadline": "not-a-date"}
        resp = api.post("/add-task", json=bad)
        assert resp.status_code == 422

    @pytest.mark.integration
    def test_db_failure_returns_500(self, api):
        conn = MagicMock()
        cursor = MagicMock()
        cursor.execute.side_effect = Exception("DB down")
        conn.cursor.return_value = cursor

        with patch("services.task_service.get_db_connection", return_value=conn):
            resp = api.post("/add-task", json=VALID_TASK)

        assert resp.status_code == 500


# ──────────────────────────────────────────────
# GET /tasks
# ──────────────────────────────────────────────

class TestReadTasksRoute:

    @pytest.mark.integration
    def test_empty_db_returns_empty_list(self, api):
        conn = MagicMock()
        cursor = MagicMock()
        cursor.fetchall.return_value = []
        conn.cursor.return_value = cursor

        with patch("services.task_service.get_db_connection", return_value=conn):
            resp = api.get("/tasks")

        assert resp.status_code == 200
        assert resp.json()["tasks"] == []

    @pytest.mark.integration
    def test_returns_task_list(self, api):
        conn = MagicMock()
        cursor = MagicMock()
        cursor.fetchall.return_value = [TASK_ROW]
        conn.cursor.return_value = cursor

        with patch("services.task_service.get_db_connection", return_value=conn):
            resp = api.get("/tasks")

        assert resp.status_code == 200
        tasks = resp.json()["tasks"]
        assert len(tasks) == 1
        assert tasks[0]["task_name"] == "Learn FastAPI"

    @pytest.mark.integration
    def test_db_failure_returns_500(self, api):
        conn = MagicMock()
        cursor = MagicMock()
        cursor.execute.side_effect = Exception("DB error")
        conn.cursor.return_value = cursor

        with patch("services.task_service.get_db_connection", return_value=conn):
            resp = api.get("/tasks")

        assert resp.status_code == 500


# ──────────────────────────────────────────────
# DELETE /tasks/{task_id}
# ──────────────────────────────────────────────

class TestDeleteTaskRoute:

    @pytest.mark.integration
    def test_delete_returns_200(self, api):
        conn = MagicMock()
        cursor = MagicMock()
        conn.cursor.return_value = cursor

        with patch("services.task_service.get_db_connection", return_value=conn):
            resp = api.delete("/tasks/1")

        assert resp.status_code == 200
        assert "deleted" in resp.json()["message"]

    @pytest.mark.integration
    def test_db_failure_returns_500(self, api):
        conn = MagicMock()
        cursor = MagicMock()
        cursor.execute.side_effect = Exception("DB failure")
        conn.cursor.return_value = cursor

        with patch("services.task_service.get_db_connection", return_value=conn):
            resp = api.delete("/tasks/1")

        assert resp.status_code == 500


# ──────────────────────────────────────────────
# PUT /complete-task/{task_id}
# ──────────────────────────────────────────────

class TestCompleteTaskRoute:

    @pytest.mark.integration
    def test_complete_returns_200(self, api):
        conn = MagicMock()
        cursor = MagicMock()
        conn.cursor.return_value = cursor

        with patch("services.task_service.get_db_connection", return_value=conn):
            resp = api.put("/complete-task/1")

        assert resp.status_code == 200
        assert "completed" in resp.json()["message"]

    @pytest.mark.integration
    def test_db_failure_returns_500(self, api):
        conn = MagicMock()
        cursor = MagicMock()
        cursor.execute.side_effect = Exception("DB failure")
        conn.cursor.return_value = cursor

        with patch("services.task_service.get_db_connection", return_value=conn):
            resp = api.put("/complete-task/1")

        assert resp.status_code == 500


# ──────────────────────────────────────────────
# GET /task-plan/{task_id}
# ──────────────────────────────────────────────

class TestReadTaskPlanRoute:

    @pytest.mark.integration
    def test_task_not_found_returns_message(self, api):
        conn = MagicMock()
        cursor = MagicMock()
        cursor.fetchone.return_value = None
        conn.cursor.return_value = cursor

        with patch("services.task_service.get_db_connection", return_value=conn):
            resp = api.get("/task-plan/999")

        assert resp.status_code == 200
        assert "not found" in resp.json()["message"]

    @pytest.mark.integration
    def test_task_plan_found_returns_plan(self, api):
        import json as _json
        ai_row = (
            _json.dumps(["Step 1"]), 180, 80,
            "Focus tip", "Motivation", _json.dumps(["Tip A"])
        )
        slot_row = (
            10, "Task: Step 1",
            date.today() + timedelta(days=1),
            "19:00", "20:00", "Step 1", "reason", "pending"
        )

        conn = MagicMock()
        cursor = MagicMock()
        cursor.fetchone.side_effect = [TASK_ROW, ai_row]
        cursor.fetchall.return_value = [slot_row]
        conn.cursor.return_value = cursor

        with patch("services.task_service.get_db_connection", return_value=conn):
            resp = api.get("/task-plan/1")

        assert resp.status_code == 200
        plan = resp.json()["plan"]
        assert plan["task"]["id"] == 1
        assert plan["ai_data"]["micro_steps"] == ["Step 1"]
        assert len(plan["booked_slots"]) == 1

    @pytest.mark.integration
    def test_db_failure_returns_500(self, api):
        conn = MagicMock()
        cursor = MagicMock()
        cursor.execute.side_effect = Exception("DB failure")
        conn.cursor.return_value = cursor

        with patch("services.task_service.get_db_connection", return_value=conn):
            resp = api.get("/task-plan/1")

        assert resp.status_code == 500
