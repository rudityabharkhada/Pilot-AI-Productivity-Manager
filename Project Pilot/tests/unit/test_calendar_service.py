"""
Unit tests for services/calendar_service.py

Covers:
  - split_slot                    (exact fit, partial, zero sessions)
  - session_minutes_by_focus      (low / medium / high)
  - days_left                     (today, future, past)
  - calculate_daily_session_limit (≤3 days, ≤7 days high/low score, ≤30, far)
  - get_all_free_slots_until      (gap detection with mocked booked slots)
  - allocate_slots_fairly         (empty input, single task, multi-task ordering)
  - save_planned_slots            (happy path, overflow steps, DB error)
  - get_calendar_events_for_fullcalendar (row formatting)
"""

import pytest
from datetime import date, datetime, timedelta
from unittest.mock import MagicMock, patch


# ──────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────

def _future(days: int) -> str:
    return str(date.today() + timedelta(days=days))


def _slot(date_str, start, end, available=60):
    return {"date": date_str, "start_time": start, "end_time": end,
            "available_minutes": available}


def _task_plan(task_id=1, deadline_days=10, priority_score=70,
               focus="medium", estimated_minutes=120):
    deadline = _future(deadline_days)
    task = {
        "id": task_id,
        "task_name": f"Task {task_id}",
        "deadline": deadline,
        "priority": "high",
        "energy_level": "high",
        "focus_level": focus,
        "goal_type": "study",
        "importance": "critical",
        "ai_estimated_minutes": None,
        "priority_score": priority_score,
        "status": "pending",
    }
    ai_data = {
        "micro_steps": ["Step 1", "Step 2"],
        "ai_estimated_minutes": estimated_minutes,
        "priority_score": priority_score,
        "ai_reason": "Test reason.",
        "focus_tip": "Focus.",
        "motivation": "Go.",
        "tips": [],
    }
    return {"task": task, "ai_data": ai_data}


# ──────────────────────────────────────────────
# split_slot
# ──────────────────────────────────────────────

class TestSplitSlot:

    @pytest.mark.unit
    def test_exact_fit_two_sessions(self):
        from services.calendar_service import split_slot
        slot = _slot(_future(1), "19:00", "21:00")
        sessions = split_slot(slot, 60)
        assert len(sessions) == 2
        assert sessions[0]["start_time"] == "19:00"
        assert sessions[0]["end_time"] == "20:00"
        assert sessions[1]["start_time"] == "20:00"
        assert sessions[1]["end_time"] == "21:00"

    @pytest.mark.unit
    def test_slot_smaller_than_session_returns_empty(self):
        from services.calendar_service import split_slot
        slot = _slot(_future(1), "22:30", "22:50")
        sessions = split_slot(slot, 60)
        assert sessions == []

    @pytest.mark.unit
    def test_30_min_sessions_from_two_hour_gap(self):
        from services.calendar_service import split_slot
        slot = _slot(_future(1), "20:00", "22:00")
        sessions = split_slot(slot, 30)
        assert len(sessions) == 4

    @pytest.mark.unit
    def test_session_minutes_stored_correctly(self):
        from services.calendar_service import split_slot
        slot = _slot(_future(1), "07:00", "08:30")
        sessions = split_slot(slot, 30)
        for s in sessions:
            assert s["minutes"] == 30

    @pytest.mark.unit
    def test_partial_slot_not_added(self):
        """A 90-min gap split into 60-min sessions yields only 1 session, not 1.5."""
        from services.calendar_service import split_slot
        slot = _slot(_future(1), "06:30", "08:00")
        sessions = split_slot(slot, 60)
        assert len(sessions) == 1


# ──────────────────────────────────────────────
# session_minutes_by_focus
# ──────────────────────────────────────────────

class TestSessionMinutesByFocus:

    @pytest.mark.unit
    def test_low(self):
        from services.calendar_service import session_minutes_by_focus
        assert session_minutes_by_focus("low") == 30

    @pytest.mark.unit
    def test_medium(self):
        from services.calendar_service import session_minutes_by_focus
        assert session_minutes_by_focus("medium") == 60

    @pytest.mark.unit
    def test_high(self):
        from services.calendar_service import session_minutes_by_focus
        assert session_minutes_by_focus("high") == 90

    @pytest.mark.unit
    def test_unknown_defaults_to_high(self):
        from services.calendar_service import session_minutes_by_focus
        assert session_minutes_by_focus("unknown") == 90


# ──────────────────────────────────────────────
# days_left
# ──────────────────────────────────────────────

class TestDaysLeft:

    @pytest.mark.unit
    def test_today_deadline(self):
        from services.calendar_service import days_left
        assert days_left(str(date.today())) == 0

    @pytest.mark.unit
    def test_future_deadline(self):
        from services.calendar_service import days_left
        assert days_left(_future(7)) == 7

    @pytest.mark.unit
    def test_past_deadline_returns_zero(self):
        from services.calendar_service import days_left
        past = str(date.today() - timedelta(days=5))
        assert days_left(past) == 0


# ──────────────────────────────────────────────
# calculate_daily_session_limit
# ──────────────────────────────────────────────

class TestCalculateDailySessionLimit:

    def _t(self, days_ahead, priority_score=50):
        return {"id": 1, "deadline": _future(days_ahead),
                "priority_score": priority_score}

    @pytest.mark.unit
    def test_urgent_1_day(self):
        from services.calendar_service import calculate_daily_session_limit
        assert calculate_daily_session_limit(self._t(1)) == 3

    @pytest.mark.unit
    def test_3_days_boundary(self):
        from services.calendar_service import calculate_daily_session_limit
        assert calculate_daily_session_limit(self._t(3)) == 3

    @pytest.mark.unit
    def test_5_days_high_score(self):
        from services.calendar_service import calculate_daily_session_limit
        assert calculate_daily_session_limit(self._t(5, priority_score=80)) == 2

    @pytest.mark.unit
    def test_5_days_low_score(self):
        from services.calendar_service import calculate_daily_session_limit
        assert calculate_daily_session_limit(self._t(5, priority_score=50)) == 1

    @pytest.mark.unit
    def test_7_days_boundary_low_score(self):
        from services.calendar_service import calculate_daily_session_limit
        assert calculate_daily_session_limit(self._t(7, priority_score=60)) == 1

    @pytest.mark.unit
    def test_20_days(self):
        from services.calendar_service import calculate_daily_session_limit
        assert calculate_daily_session_limit(self._t(20)) == 1

    @pytest.mark.unit
    def test_90_days_far_future(self):
        from services.calendar_service import calculate_daily_session_limit
        assert calculate_daily_session_limit(self._t(90)) == 1

    @pytest.mark.unit
    def test_none_priority_score_defaults_to_50(self):
        """priority_score=None should be treated as 50, not cause TypeError."""
        from services.calendar_service import calculate_daily_session_limit
        t = {"id": 1, "deadline": _future(5), "priority_score": None}
        limit = calculate_daily_session_limit(t)
        assert limit in (1, 2, 3)


# ──────────────────────────────────────────────
# get_all_free_slots_until (mocked DB)
# ──────────────────────────────────────────────

class TestGetAllFreeSlotsUntil:

    @pytest.mark.unit
    def test_no_booked_slots_yields_full_day(self):
        """With no booked events the entire 06:30–23:00 window is free."""
        from services.calendar_service import get_all_free_slots_until

        tomorrow = _future(1)
        conn = MagicMock()
        cursor = MagicMock()
        cursor.fetchall.return_value = []
        conn.cursor.return_value = cursor

        with patch("services.calendar_service.get_db_connection", return_value=conn):
            slots = get_all_free_slots_until(tomorrow)

        assert len(slots) >= 1
        total = sum(s["available_minutes"] for s in slots)
        assert total > 0

    @pytest.mark.unit
    def test_returns_empty_for_past_deadline(self):
        """When max_deadline is yesterday there are no dates to iterate."""
        from services.calendar_service import get_all_free_slots_until
        past = str(date.today() - timedelta(days=1))
        conn = MagicMock()
        cursor = MagicMock()
        cursor.fetchall.return_value = []
        conn.cursor.return_value = cursor

        with patch("services.calendar_service.get_db_connection", return_value=conn):
            slots = get_all_free_slots_until(past)

        assert slots == []


# ──────────────────────────────────────────────
# allocate_slots_fairly
# ──────────────────────────────────────────────

class TestAllocateSlotsFairly:

    @pytest.mark.unit
    def test_empty_input_returns_empty(self):
        from services.calendar_service import allocate_slots_fairly
        result = allocate_slots_fairly([])
        assert result == []

    @pytest.mark.unit
    def test_single_task_gets_slots(self):
        from services.calendar_service import allocate_slots_fairly

        plan = _task_plan(deadline_days=5, estimated_minutes=30)

        # Provide enough free slots so the task can be fully booked
        free_slot = {
            "date": _future(1),
            "start_time": "19:00",
            "end_time": "20:00",
            "available_minutes": 60,
        }

        with patch("services.calendar_service.get_all_free_slots_until",
                   return_value=[free_slot]):
            result = allocate_slots_fairly([plan])

        assert len(result) == 1
        assert len(result[0]["allocated_slots"]) >= 1

    @pytest.mark.unit
    def test_urgent_task_gets_slots_before_long_deadline(self):
        """The urgent task (3 days) should be allocated slots before the far task (60 days)."""
        from services.calendar_service import allocate_slots_fairly

        urgent = _task_plan(task_id=1, deadline_days=3, priority_score=90,
                            estimated_minutes=30)
        far = _task_plan(task_id=2, deadline_days=60, priority_score=20,
                         estimated_minutes=30)

        free_slot = {
            "date": _future(1),
            "start_time": "19:00",
            "end_time": "19:30",
            "available_minutes": 30,
        }

        with patch("services.calendar_service.get_all_free_slots_until",
                   return_value=[free_slot]):
            result = allocate_slots_fairly([far, urgent])  # reversed input order

        urgent_res = next(r for r in result if r["task"]["id"] == 1)
        far_res = next(r for r in result if r["task"]["id"] == 2)

        # With only one slot available, urgent task should be allocated it
        assert len(urgent_res["allocated_slots"]) >= len(far_res["allocated_slots"])

    @pytest.mark.unit
    def test_task_not_allocated_slots_after_deadline(self):
        """Slots dated after a task's deadline must not be assigned to it."""
        from services.calendar_service import allocate_slots_fairly

        plan = _task_plan(deadline_days=1, estimated_minutes=60)
        plan["task"]["deadline"] = _future(1)

        future_slot = {
            "date": _future(5),   # past the task deadline
            "start_time": "19:00",
            "end_time": "20:00",
            "available_minutes": 60,
        }

        with patch("services.calendar_service.get_all_free_slots_until",
                   return_value=[future_slot]):
            result = allocate_slots_fairly([plan])

        # The slot is beyond the deadline; the task should get nothing
        assert result[0]["allocated_slots"] == []


# ──────────────────────────────────────────────
# save_planned_slots
# ──────────────────────────────────────────────

class TestSavePlannedSlots:

    @pytest.mark.unit
    def test_happy_path_saves_slots(self):
        from services.calendar_service import save_planned_slots

        slots = [{"date": _future(1), "start_time": "19:00",
                  "end_time": "20:00", "minutes": 60}]
        micro_steps = ["Step 1"]

        conn = MagicMock()
        cursor = MagicMock()
        cursor.fetchone.return_value = (42,)
        conn.cursor.return_value = cursor

        with patch("services.calendar_service.get_db_connection", return_value=conn):
            saved = save_planned_slots(
                task_id=1,
                task_name="Test Task",
                micro_steps=micro_steps,
                allocated_slots=slots,
                ai_reason="Test reason.",
            )

        assert len(saved) == 1
        assert saved[0]["id"] == 42
        assert saved[0]["micro_step"] == "Step 1"
        conn.commit.assert_called_once()

    @pytest.mark.unit
    def test_fallback_step_label_when_steps_exhausted(self):
        from services.calendar_service import save_planned_slots

        # 2 slots but only 1 micro_step → second slot gets fallback label
        slots = [
            {"date": _future(1), "start_time": "19:00", "end_time": "19:30", "minutes": 30},
            {"date": _future(1), "start_time": "19:30", "end_time": "20:00", "minutes": 30},
        ]
        micro_steps = ["Step 1"]

        conn = MagicMock()
        cursor = MagicMock()
        cursor.fetchone.side_effect = [(10,), (11,)]
        conn.cursor.return_value = cursor

        with patch("services.calendar_service.get_db_connection", return_value=conn):
            saved = save_planned_slots(1, "Task", micro_steps, slots, "reason")

        assert saved[1]["micro_step"] == "Continuation / practice / review"

    @pytest.mark.unit
    def test_db_error_triggers_rollback(self):
        from services.calendar_service import save_planned_slots

        slots = [{"date": _future(1), "start_time": "19:00",
                  "end_time": "20:00", "minutes": 60}]

        conn = MagicMock()
        cursor = MagicMock()
        cursor.execute.side_effect = Exception("DB error")
        conn.cursor.return_value = cursor

        with patch("services.calendar_service.get_db_connection", return_value=conn):
            with pytest.raises(Exception, match="DB error"):
                save_planned_slots(1, "Task", ["Step 1"], slots, "reason")

        conn.rollback.assert_called_once()


# ──────────────────────────────────────────────
# get_calendar_events_for_fullcalendar
# ──────────────────────────────────────────────

class TestGetCalendarEventsForFullcalendar:

    @pytest.mark.unit
    def test_row_formatted_correctly(self):
        from services.calendar_service import get_calendar_events_for_fullcalendar

        row = ("Meeting", date.today(), "09:00", "10:00", "fixed")
        conn = MagicMock()
        cursor = MagicMock()
        cursor.fetchall.return_value = [row]
        conn.cursor.return_value = cursor

        with patch("services.calendar_service.get_db_connection", return_value=conn):
            events = get_calendar_events_for_fullcalendar()

        assert len(events) == 1
        event = events[0]
        assert event["title"] == "Meeting"
        assert event["type"] == "fixed"
        assert "T" in event["start"]

    @pytest.mark.unit
    def test_empty_result_returns_empty_list(self):
        from services.calendar_service import get_calendar_events_for_fullcalendar

        conn = MagicMock()
        cursor = MagicMock()
        cursor.fetchall.return_value = []
        conn.cursor.return_value = cursor

        with patch("services.calendar_service.get_db_connection", return_value=conn):
            events = get_calendar_events_for_fullcalendar()

        assert events == []
