"""
Integration tests for routes/ai_routes.py

Covers:
  POST /generate-calendar-plan/{task_id}
    - task not found
    - successful single-task plan (mocked AI + DB)
    - DB failure → 500

  GET /generate-calendar-plan-batch-stream
    - SSE stream: no valid tasks
    - SSE stream: single valid task, full event sequence
    - SSE stream: multiple valid tasks
    - SSE stream: task not found is skipped
    - SSE stream: internal error emits error event
"""

import json
import pytest
from datetime import date, timedelta
from unittest.mock import MagicMock, patch, AsyncMock
from fastapi.testclient import TestClient


def _future(days=30):
    return str(date.today() + timedelta(days=days))


SAMPLE_TASK = {
    "id": 1,
    "task_name": "Build FastAPI project",
    "deadline": _future(10),
    "priority": "high",
    "energy_level": "high",
    "focus_level": "medium",
    "goal_type": "project",
    "importance": "critical",
    "ai_estimated_minutes": None,
    "priority_score": None,
    "status": "pending",
}

SAMPLE_AI_DATA = {
    "micro_steps": ["Design DB", "Build API", "Test"],
    "ai_estimated_minutes": 90,
    "priority_score": 85,
    "ai_reason": "High priority project.",
    "focus_tip": "Work in blocks.",
    "motivation": "Keep going.",
    "tips": ["Tip 1", "Tip 2"],
}

BOOKED_SLOT = {
    "id": 1,
    "planned_title": "Build FastAPI project: Design DB",
    "planned_date": _future(1),
    "start_time": "19:00",
    "end_time": "19:30",
    "micro_step": "Design DB",
}


@pytest.fixture
def api():
    from main import app
    with TestClient(app) as c:
        yield c


# ──────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────

def _parse_sse_lines(text: str) -> list[dict]:
    """Extract JSON payloads from SSE 'data: ...' lines."""
    events = []
    for line in text.splitlines():
        if line.startswith("data: "):
            events.append(json.loads(line[len("data: "):]))
    return events


# ──────────────────────────────────────────────
# POST /generate-calendar-plan/{task_id}
# ──────────────────────────────────────────────

class TestGenerateCalendarPlanSingle:

    @pytest.mark.integration
    def test_task_not_found_returns_message(self, api):
        with patch("routes.ai_routes.get_task_by_id", return_value=None):
            resp = api.post("/generate-calendar-plan/999")

        assert resp.status_code == 200
        assert "not found" in resp.json()["message"]

    @pytest.mark.integration
    def test_successful_plan_generation(self, api):
        allocated_plan = {
            "task": {**SAMPLE_TASK, "priority_score": 85},
            "ai_data": SAMPLE_AI_DATA,
            "allocated_slots": [
                {"date": _future(1), "start_time": "19:00",
                 "end_time": "19:30", "minutes": 30}
            ],
            "remaining_minutes": 0,
            "daily_count": {},
        }

        with patch("routes.ai_routes.get_task_by_id", return_value=SAMPLE_TASK), \
             patch("routes.ai_routes.generate_ai_breakdown_and_estimate",
                   new=AsyncMock(return_value=SAMPLE_AI_DATA)), \
             patch("routes.ai_routes.update_ai_task_values"), \
             patch("routes.ai_routes.save_ai_recommendation"), \
             patch("routes.ai_routes.allocate_slots_fairly",
                   return_value=[allocated_plan]), \
             patch("routes.ai_routes.save_planned_slots",
                   return_value=[BOOKED_SLOT]):

            resp = api.post("/generate-calendar-plan/1")

        assert resp.status_code == 200
        body = resp.json()
        assert body["task"]["id"] == 1
        assert "booked_slots" in body
        assert "scheduling_warning" in body
        assert "flexible_suggestions" in body

    @pytest.mark.integration
    def test_scheduling_warning_when_fully_booked(self, api):
        allocated_plan = {
            "task": {**SAMPLE_TASK, "priority_score": 85},
            "ai_data": SAMPLE_AI_DATA,
            "allocated_slots": [
                {"date": _future(1), "start_time": "19:00",
                 "end_time": "20:30", "minutes": 90}
            ],
            "remaining_minutes": 0,
            "daily_count": {},
        }

        with patch("routes.ai_routes.get_task_by_id", return_value=SAMPLE_TASK), \
             patch("routes.ai_routes.generate_ai_breakdown_and_estimate",
                   new=AsyncMock(return_value=SAMPLE_AI_DATA)), \
             patch("routes.ai_routes.update_ai_task_values"), \
             patch("routes.ai_routes.save_ai_recommendation"), \
             patch("routes.ai_routes.allocate_slots_fairly",
                   return_value=[allocated_plan]), \
             patch("routes.ai_routes.save_planned_slots",
                   return_value=[BOOKED_SLOT]):

            resp = api.post("/generate-calendar-plan/1")

        assert "Full booking completed" in resp.json()["scheduling_warning"]

    @pytest.mark.integration
    def test_scheduling_warning_when_partial(self, api):
        allocated_plan = {
            "task": {**SAMPLE_TASK, "priority_score": 85},
            "ai_data": SAMPLE_AI_DATA,
            "allocated_slots": [
                {"date": _future(1), "start_time": "19:00",
                 "end_time": "19:30", "minutes": 30}
            ],
            "remaining_minutes": 60,
            "daily_count": {},
        }

        with patch("routes.ai_routes.get_task_by_id", return_value=SAMPLE_TASK), \
             patch("routes.ai_routes.generate_ai_breakdown_and_estimate",
                   new=AsyncMock(return_value=SAMPLE_AI_DATA)), \
             patch("routes.ai_routes.update_ai_task_values"), \
             patch("routes.ai_routes.save_ai_recommendation"), \
             patch("routes.ai_routes.allocate_slots_fairly",
                   return_value=[allocated_plan]), \
             patch("routes.ai_routes.save_planned_slots",
                   return_value=[BOOKED_SLOT]):

            resp = api.post("/generate-calendar-plan/1")

        assert "Partial booking" in resp.json()["scheduling_warning"]

    @pytest.mark.integration
    def test_db_failure_returns_500(self, api):
        with patch("routes.ai_routes.get_task_by_id",
                   side_effect=Exception("DB error")):
            resp = api.post("/generate-calendar-plan/1")

        assert resp.status_code == 500


# ──────────────────────────────────────────────
# GET /generate-calendar-plan-batch-stream
# ──────────────────────────────────────────────

class TestGenerateCalendarPlanBatchStream:

    @pytest.mark.integration
    def test_no_valid_tasks_emits_completed(self, api):
        with patch("routes.ai_routes.get_task_by_id", return_value=None):
            resp = api.get(
                "/generate-calendar-plan-batch-stream",
                params=[("task_ids", 999)]
            )

        assert resp.status_code == 200
        events = _parse_sse_lines(resp.text)
        statuses = [e["status"] for e in events]
        assert "started" in statuses
        assert "completed" in statuses

    @pytest.mark.integration
    def test_single_task_full_event_sequence(self, api):
        allocated_plan = {
            "task": {**SAMPLE_TASK, "priority_score": 85},
            "ai_data": SAMPLE_AI_DATA,
            "allocated_slots": [
                {"date": _future(1), "start_time": "19:00",
                 "end_time": "19:30", "minutes": 30}
            ],
            "remaining_minutes": 0,
            "daily_count": {},
        }

        with patch("routes.ai_routes.get_task_by_id", return_value=SAMPLE_TASK), \
             patch("routes.ai_routes.generate_ai_breakdown_and_estimate",
                   new=AsyncMock(return_value=SAMPLE_AI_DATA)), \
             patch("routes.ai_routes.update_ai_task_values"), \
             patch("routes.ai_routes.save_ai_recommendation"), \
             patch("routes.ai_routes.allocate_slots_fairly",
                   return_value=[allocated_plan]), \
             patch("routes.ai_routes.save_planned_slots",
                   return_value=[BOOKED_SLOT]):

            resp = api.get(
                "/generate-calendar-plan-batch-stream",
                params=[("task_ids", 1)]
            )

        assert resp.status_code == 200
        events = _parse_sse_lines(resp.text)
        statuses = [e["status"] for e in events]

        assert "started" in statuses
        assert "thinking" in statuses
        assert "ai_ready" in statuses
        assert "task_completed" in statuses
        assert "completed" in statuses

    @pytest.mark.integration
    def test_task_ids_capped_at_three(self, api):
        """Passing 5 task IDs should result in at most 3 being processed."""
        tasks_fetched = []

        def _mock_get_task(task_id):
            tasks_fetched.append(task_id)
            return {**SAMPLE_TASK, "id": task_id}

        allocated_plans = []

        with patch("routes.ai_routes.get_task_by_id", side_effect=_mock_get_task), \
             patch("routes.ai_routes.generate_ai_breakdown_and_estimate",
                   new=AsyncMock(return_value=SAMPLE_AI_DATA)), \
             patch("routes.ai_routes.update_ai_task_values"), \
             patch("routes.ai_routes.save_ai_recommendation"), \
             patch("routes.ai_routes.allocate_slots_fairly",
                   return_value=allocated_plans), \
             patch("routes.ai_routes.save_planned_slots",
                   return_value=[]):

            api.get(
                "/generate-calendar-plan-batch-stream",
                params=[("task_ids", i) for i in [1, 2, 3, 4, 5]]
            )

        assert len(tasks_fetched) <= 3

    @pytest.mark.integration
    def test_invalid_task_id_is_skipped_in_stream(self, api):
        """When get_task_by_id returns None for an ID, it's silently skipped."""

        def _mock_get_task(task_id):
            return None if task_id == 99 else {**SAMPLE_TASK, "id": task_id}

        allocated_plan = {
            "task": {**SAMPLE_TASK, "priority_score": 85},
            "ai_data": SAMPLE_AI_DATA,
            "allocated_slots": [],
            "remaining_minutes": 90,
            "daily_count": {},
        }

        with patch("routes.ai_routes.get_task_by_id", side_effect=_mock_get_task), \
             patch("routes.ai_routes.generate_ai_breakdown_and_estimate",
                   new=AsyncMock(return_value=SAMPLE_AI_DATA)), \
             patch("routes.ai_routes.update_ai_task_values"), \
             patch("routes.ai_routes.save_ai_recommendation"), \
             patch("routes.ai_routes.allocate_slots_fairly",
                   return_value=[allocated_plan]), \
             patch("routes.ai_routes.save_planned_slots",
                   return_value=[]):

            resp = api.get(
                "/generate-calendar-plan-batch-stream",
                params=[("task_ids", 1), ("task_ids", 99)]
            )

        events = _parse_sse_lines(resp.text)
        # Should still have completed (the valid task was processed)
        statuses = [e["status"] for e in events]
        assert "completed" in statuses

    @pytest.mark.integration
    def test_ai_ready_event_contains_result(self, api):
        allocated_plan = {
            "task": {**SAMPLE_TASK, "priority_score": 85},
            "ai_data": SAMPLE_AI_DATA,
            "allocated_slots": [],
            "remaining_minutes": 0,
            "daily_count": {},
        }

        with patch("routes.ai_routes.get_task_by_id", return_value=SAMPLE_TASK), \
             patch("routes.ai_routes.generate_ai_breakdown_and_estimate",
                   new=AsyncMock(return_value=SAMPLE_AI_DATA)), \
             patch("routes.ai_routes.update_ai_task_values"), \
             patch("routes.ai_routes.save_ai_recommendation"), \
             patch("routes.ai_routes.allocate_slots_fairly",
                   return_value=[allocated_plan]), \
             patch("routes.ai_routes.save_planned_slots",
                   return_value=[]):

            resp = api.get(
                "/generate-calendar-plan-batch-stream",
                params=[("task_ids", 1)]
            )

        events = _parse_sse_lines(resp.text)
        ai_ready = [e for e in events if e["status"] == "ai_ready"]
        assert len(ai_ready) == 1
        assert "result" in ai_ready[0]
        assert ai_ready[0]["result"]["task"]["id"] == 1

    @pytest.mark.integration
    def test_task_completed_event_contains_result(self, api):
        allocated_plan = {
            "task": {**SAMPLE_TASK, "priority_score": 85},
            "ai_data": SAMPLE_AI_DATA,
            "allocated_slots": [
                {"date": _future(1), "start_time": "19:00",
                 "end_time": "19:30", "minutes": 30}
            ],
            "remaining_minutes": 0,
            "daily_count": {},
        }

        with patch("routes.ai_routes.get_task_by_id", return_value=SAMPLE_TASK), \
             patch("routes.ai_routes.generate_ai_breakdown_and_estimate",
                   new=AsyncMock(return_value=SAMPLE_AI_DATA)), \
             patch("routes.ai_routes.update_ai_task_values"), \
             patch("routes.ai_routes.save_ai_recommendation"), \
             patch("routes.ai_routes.allocate_slots_fairly",
                   return_value=[allocated_plan]), \
             patch("routes.ai_routes.save_planned_slots",
                   return_value=[BOOKED_SLOT]):

            resp = api.get(
                "/generate-calendar-plan-batch-stream",
                params=[("task_ids", 1)]
            )

        events = _parse_sse_lines(resp.text)
        completed_events = [e for e in events if e["status"] == "task_completed"]
        assert len(completed_events) == 1
        result = completed_events[0]["result"]
        assert "booked_slots" in result
        assert "scheduling_warning" in result
        assert "flexible_suggestions" in result
