"""
Unit tests for services/task_service.py and services/dashboard_service.py

task_service covers:
  - add_task              (happy path, DB error + rollback)
  - get_all_tasks         (empty, multiple rows)
  - get_task_by_id        (found, not found, DB error)
  - update_ai_task_values (happy path, DB error)
  - delete_task           (happy path, DB error)
  - complete_task         (happy path, DB error)
  - get_task_plan_details (full plan, task not found, no AI data)

dashboard_service covers:
  - get_dashboard_data    (typical, zero tasks, DB error)
"""

import json
import pytest
from datetime import date, timedelta
from unittest.mock import MagicMock, patch, call


def _future(days=30):
    return str(date.today() + timedelta(days=days))


# ──────────────────────────────────────────────
# Canonical row fixtures
# ──────────────────────────────────────────────

TASK_ROW = (
    1, "Learn FastAPI", date.today() + timedelta(days=30),
    "high", "high", "medium", "study", "critical",
    300, 75, "pending"
)

AI_ROW = (
    json.dumps(["Step 1", "Step 2"]),  # ai_plan
    180,                               # ai_estimated_minutes
    80,                                # priority_score
    "Focus tip",                       # focus_tip
    "Stay motivated",                  # motivation
    json.dumps(["Tip A"])              # tips
)

SLOT_ROW = (
    10, "Task: Step 1", date.today() + timedelta(days=1),
    "19:00", "20:00", "Step 1", "AI reason", "pending"
)


# ──────────────────────────────────────────────
# add_task
# ──────────────────────────────────────────────

class TestAddTask:

    @pytest.mark.unit
    def test_happy_path_returns_task_id(self):
        from services.task_service import add_task

        task = MagicMock()
        task.task_name = "Learn FastAPI"
        task.deadline = date.today() + timedelta(days=30)
        task.priority = "high"
        task.energy_level = "high"
        task.focus_level = "medium"
        task.goal_type = "study"
        task.importance = "critical"

        conn = MagicMock()
        cursor = MagicMock()
        cursor.fetchone.return_value = (42,)
        conn.cursor.return_value = cursor

        with patch("services.task_service.get_db_connection", return_value=conn):
            result = add_task(task)

        assert result == 42
        conn.commit.assert_called_once()

    @pytest.mark.unit
    def test_db_error_triggers_rollback_and_raises(self):
        from services.task_service import add_task

        task = MagicMock()
        conn = MagicMock()
        cursor = MagicMock()
        cursor.execute.side_effect = Exception("Insert failed")
        conn.cursor.return_value = cursor

        with patch("services.task_service.get_db_connection", return_value=conn):
            with pytest.raises(Exception, match="Insert failed"):
                add_task(task)

        conn.rollback.assert_called_once()


# ──────────────────────────────────────────────
# get_all_tasks
# ──────────────────────────────────────────────

class TestGetAllTasks:

    @pytest.mark.unit
    def test_empty_db_returns_empty_list(self):
        from services.task_service import get_all_tasks

        conn = MagicMock()
        cursor = MagicMock()
        cursor.fetchall.return_value = []
        conn.cursor.return_value = cursor

        with patch("services.task_service.get_db_connection", return_value=conn):
            result = get_all_tasks()

        assert result == []

    @pytest.mark.unit
    def test_returns_list_of_dicts(self):
        from services.task_service import get_all_tasks

        conn = MagicMock()
        cursor = MagicMock()
        cursor.fetchall.return_value = [TASK_ROW]
        conn.cursor.return_value = cursor

        with patch("services.task_service.get_db_connection", return_value=conn):
            result = get_all_tasks()

        assert len(result) == 1
        assert result[0]["id"] == 1
        assert result[0]["task_name"] == "Learn FastAPI"
        assert result[0]["status"] == "pending"

    @pytest.mark.unit
    def test_deadline_serialised_as_string(self):
        from services.task_service import get_all_tasks

        conn = MagicMock()
        cursor = MagicMock()
        cursor.fetchall.return_value = [TASK_ROW]
        conn.cursor.return_value = cursor

        with patch("services.task_service.get_db_connection", return_value=conn):
            result = get_all_tasks()

        assert isinstance(result[0]["deadline"], str)


# ──────────────────────────────────────────────
# get_task_by_id
# ──────────────────────────────────────────────

class TestGetTaskById:

    @pytest.mark.unit
    def test_returns_task_dict(self):
        from services.task_service import get_task_by_id

        conn = MagicMock()
        cursor = MagicMock()
        cursor.fetchone.return_value = TASK_ROW
        conn.cursor.return_value = cursor

        with patch("services.task_service.get_db_connection", return_value=conn):
            result = get_task_by_id(1)

        assert result["id"] == 1
        assert result["task_name"] == "Learn FastAPI"

    @pytest.mark.unit
    def test_returns_none_when_not_found(self):
        from services.task_service import get_task_by_id

        conn = MagicMock()
        cursor = MagicMock()
        cursor.fetchone.return_value = None
        conn.cursor.return_value = cursor

        with patch("services.task_service.get_db_connection", return_value=conn):
            result = get_task_by_id(999)

        assert result is None

    @pytest.mark.unit
    def test_db_error_raises(self):
        from services.task_service import get_task_by_id

        conn = MagicMock()
        cursor = MagicMock()
        cursor.execute.side_effect = Exception("Query failed")
        conn.cursor.return_value = cursor

        with patch("services.task_service.get_db_connection", return_value=conn):
            with pytest.raises(Exception, match="Query failed"):
                get_task_by_id(1)


# ──────────────────────────────────────────────
# update_ai_task_values
# ──────────────────────────────────────────────

class TestUpdateAiTaskValues:

    @pytest.mark.unit
    def test_happy_path_commits(self):
        from services.task_service import update_ai_task_values

        conn = MagicMock()
        cursor = MagicMock()
        conn.cursor.return_value = cursor

        with patch("services.task_service.get_db_connection", return_value=conn):
            result = update_ai_task_values(1, 180, 85)

        assert result is True
        conn.commit.assert_called_once()

    @pytest.mark.unit
    def test_db_error_rollback_and_raise(self):
        from services.task_service import update_ai_task_values

        conn = MagicMock()
        cursor = MagicMock()
        cursor.execute.side_effect = Exception("Update failed")
        conn.cursor.return_value = cursor

        with patch("services.task_service.get_db_connection", return_value=conn):
            with pytest.raises(Exception, match="Update failed"):
                update_ai_task_values(1, 180, 85)

        conn.rollback.assert_called_once()


# ──────────────────────────────────────────────
# delete_task
# ──────────────────────────────────────────────

class TestDeleteTask:

    @pytest.mark.unit
    def test_happy_path_commits(self):
        from services.task_service import delete_task

        conn = MagicMock()
        cursor = MagicMock()
        conn.cursor.return_value = cursor

        with patch("services.task_service.get_db_connection", return_value=conn):
            result = delete_task(1)

        assert result is True
        conn.commit.assert_called_once()

    @pytest.mark.unit
    def test_db_error_rollback_and_raise(self):
        from services.task_service import delete_task

        conn = MagicMock()
        cursor = MagicMock()
        cursor.execute.side_effect = Exception("Delete failed")
        conn.cursor.return_value = cursor

        with patch("services.task_service.get_db_connection", return_value=conn):
            with pytest.raises(Exception, match="Delete failed"):
                delete_task(1)

        conn.rollback.assert_called_once()


# ──────────────────────────────────────────────
# complete_task
# ──────────────────────────────────────────────

class TestCompleteTask:

    @pytest.mark.unit
    def test_happy_path_commits(self):
        from services.task_service import complete_task

        conn = MagicMock()
        cursor = MagicMock()
        conn.cursor.return_value = cursor

        with patch("services.task_service.get_db_connection", return_value=conn):
            result = complete_task(1)

        assert result is True
        conn.commit.assert_called_once()

    @pytest.mark.unit
    def test_db_error_rollback_and_raise(self):
        from services.task_service import complete_task

        conn = MagicMock()
        cursor = MagicMock()
        cursor.execute.side_effect = Exception("Update failed")
        conn.cursor.return_value = cursor

        with patch("services.task_service.get_db_connection", return_value=conn):
            with pytest.raises(Exception, match="Update failed"):
                complete_task(1)

        conn.rollback.assert_called_once()


# ──────────────────────────────────────────────
# get_task_plan_details
# ──────────────────────────────────────────────

class TestGetTaskPlanDetails:

    @pytest.mark.unit
    def test_returns_none_when_task_not_found(self):
        from services.task_service import get_task_plan_details

        conn = MagicMock()
        cursor = MagicMock()
        cursor.fetchone.return_value = None
        conn.cursor.return_value = cursor

        with patch("services.task_service.get_db_connection", return_value=conn):
            result = get_task_plan_details(999)

        assert result is None

    @pytest.mark.unit
    def test_returns_full_plan_when_all_data_present(self):
        from services.task_service import get_task_plan_details

        conn = MagicMock()
        cursor = MagicMock()

        # fetchone: first call = task row, second call = AI row
        cursor.fetchone.side_effect = [TASK_ROW, AI_ROW]
        # fetchall: slot rows
        cursor.fetchall.return_value = [SLOT_ROW]
        conn.cursor.return_value = cursor

        with patch("services.task_service.get_db_connection", return_value=conn):
            result = get_task_plan_details(1)

        assert result is not None
        assert result["task"]["id"] == 1
        assert result["ai_data"]["micro_steps"] == ["Step 1", "Step 2"]
        assert len(result["booked_slots"]) == 1
        assert result["booked_slots"][0]["micro_step"] == "Step 1"

    @pytest.mark.unit
    def test_returns_none_ai_data_when_no_recommendation(self):
        from services.task_service import get_task_plan_details

        conn = MagicMock()
        cursor = MagicMock()
        cursor.fetchone.side_effect = [TASK_ROW, None]
        cursor.fetchall.return_value = []
        conn.cursor.return_value = cursor

        with patch("services.task_service.get_db_connection", return_value=conn):
            result = get_task_plan_details(1)

        assert result["ai_data"] is None
        assert result["booked_slots"] == []

    @pytest.mark.unit
    def test_db_error_raises(self):
        from services.task_service import get_task_plan_details

        conn = MagicMock()
        cursor = MagicMock()
        cursor.execute.side_effect = Exception("DB failure")
        conn.cursor.return_value = cursor

        with patch("services.task_service.get_db_connection", return_value=conn):
            with pytest.raises(Exception, match="DB failure"):
                get_task_plan_details(1)


# ──────────────────────────────────────────────
# get_dashboard_data
# ──────────────────────────────────────────────

class TestGetDashboardData:

    def _mock_cursor(self, total=5, completed=2, pending=3, planned=8,
                     risk=1, goal_rows=None, priority_rows=None, workload_rows=None):
        cursor = MagicMock()
        cursor.fetchone.side_effect = [
            (total,), (completed,), (pending,), (planned,), (risk,)
        ]
        cursor.fetchall.side_effect = [
            goal_rows or [("study", 3), ("fitness", 2)],
            priority_rows or [("high", 4), ("medium", 1)],
            workload_rows or [("Mon", 3), ("Tue", 5)],
        ]
        return cursor

    @pytest.mark.unit
    def test_returns_correct_structure(self):
        from services.dashboard_service import get_dashboard_data

        conn = MagicMock()
        cursor = self._mock_cursor()
        conn.cursor.return_value = cursor

        with patch("services.dashboard_service.get_db_connection", return_value=conn):
            data = get_dashboard_data()

        for key in ["total_tasks", "completed_tasks", "pending_tasks",
                    "planned_slots", "deadline_risk", "completion_rate",
                    "goal_labels", "goal_values", "priority_labels",
                    "priority_values", "workload_labels", "workload_values",
                    "improvement_tips"]:
            assert key in data, f"Missing key: {key}"

    @pytest.mark.unit
    def test_completion_rate_calculated_correctly(self):
        from services.dashboard_service import get_dashboard_data

        conn = MagicMock()
        cursor = self._mock_cursor(total=4, completed=2)
        conn.cursor.return_value = cursor

        with patch("services.dashboard_service.get_db_connection", return_value=conn):
            data = get_dashboard_data()

        assert data["completion_rate"] == 50.0

    @pytest.mark.unit
    def test_zero_tasks_completion_rate_is_zero(self):
        from services.dashboard_service import get_dashboard_data

        conn = MagicMock()
        cursor = self._mock_cursor(total=0, completed=0, pending=0)
        conn.cursor.return_value = cursor

        with patch("services.dashboard_service.get_db_connection", return_value=conn):
            data = get_dashboard_data()

        assert data["completion_rate"] == 0

    @pytest.mark.unit
    def test_improvement_tips_is_list(self):
        from services.dashboard_service import get_dashboard_data

        conn = MagicMock()
        cursor = self._mock_cursor()
        conn.cursor.return_value = cursor

        with patch("services.dashboard_service.get_db_connection", return_value=conn):
            data = get_dashboard_data()

        assert isinstance(data["improvement_tips"], list)

    @pytest.mark.unit
    def test_db_error_raises(self):
        from services.dashboard_service import get_dashboard_data

        conn = MagicMock()
        cursor = MagicMock()
        cursor.execute.side_effect = Exception("DB error")
        conn.cursor.return_value = cursor

        with patch("services.dashboard_service.get_db_connection", return_value=conn):
            with pytest.raises(Exception, match="DB error"):
                get_dashboard_data()

        conn.rollback.assert_not_called()   # dashboard has no rollback; just raises
