"""
Unit tests for helper functions in routes/ai_routes.py

Covers:
  - calculate_booked_minutes   (empty, single slot, multiple slots)
  - build_flexible_suggestions (fully booked, partial booking)
"""

import pytest


# ──────────────────────────────────────────────
# calculate_booked_minutes
# ──────────────────────────────────────────────

class TestCalculateBookedMinutes:

    @pytest.mark.unit
    def test_empty_slots_returns_zero(self):
        from routes.ai_routes import calculate_booked_minutes
        assert calculate_booked_minutes([]) == 0

    @pytest.mark.unit
    def test_single_one_hour_slot(self):
        from routes.ai_routes import calculate_booked_minutes
        slots = [{"start_time": "19:00", "end_time": "20:00"}]
        assert calculate_booked_minutes(slots) == 60

    @pytest.mark.unit
    def test_multiple_slots_sum(self):
        from routes.ai_routes import calculate_booked_minutes
        slots = [
            {"start_time": "07:00", "end_time": "07:30"},   # 30 min
            {"start_time": "19:00", "end_time": "20:00"},   # 60 min
        ]
        assert calculate_booked_minutes(slots) == 90

    @pytest.mark.unit
    def test_30_min_slot(self):
        from routes.ai_routes import calculate_booked_minutes
        slots = [{"start_time": "06:30", "end_time": "07:00"}]
        assert calculate_booked_minutes(slots) == 30


# ──────────────────────────────────────────────
# build_flexible_suggestions
# ──────────────────────────────────────────────

class TestBuildFlexibleSuggestions:

    SAMPLE_TASK = {
        "id": 1, "task_name": "Study Python",
        "deadline": "2026-12-01", "priority": "high"
    }

    SAMPLE_AI = {
        "ai_estimated_minutes": 120, "priority_score": 80,
        "micro_steps": [], "ai_reason": "r", "focus_tip": "f",
        "motivation": "m", "tips": []
    }

    @pytest.mark.unit
    def test_fully_booked_returns_success_messages(self):
        from routes.ai_routes import build_flexible_suggestions
        suggestions = build_flexible_suggestions(
            self.SAMPLE_TASK, self.SAMPLE_AI,
            available_minutes=120, remaining_minutes=0
        )
        assert len(suggestions) == 3
        assert any("All required time" in s for s in suggestions)

    @pytest.mark.unit
    def test_partial_booking_returns_warning_messages(self):
        from routes.ai_routes import build_flexible_suggestions
        suggestions = build_flexible_suggestions(
            self.SAMPLE_TASK, self.SAMPLE_AI,
            available_minutes=60, remaining_minutes=60
        )
        # Should contain info about remaining minutes
        assert any("60 minutes" in s for s in suggestions)
        assert any("remaining" in s for s in suggestions)

    @pytest.mark.unit
    def test_partial_booking_includes_available_minutes(self):
        from routes.ai_routes import build_flexible_suggestions
        suggestions = build_flexible_suggestions(
            self.SAMPLE_TASK, self.SAMPLE_AI,
            available_minutes=45, remaining_minutes=75
        )
        assert any("45 minutes" in s for s in suggestions)

    @pytest.mark.unit
    def test_fully_booked_when_remaining_exactly_zero(self):
        from routes.ai_routes import build_flexible_suggestions
        suggestions = build_flexible_suggestions(
            self.SAMPLE_TASK, self.SAMPLE_AI,
            available_minutes=120, remaining_minutes=0
        )
        # Exactly zero should be treated as full booking
        assert any("All required time" in s for s in suggestions)

    @pytest.mark.unit
    def test_partial_suggestions_contain_scheduling_advice(self):
        from routes.ai_routes import build_flexible_suggestions
        suggestions = build_flexible_suggestions(
            self.SAMPLE_TASK, self.SAMPLE_AI,
            available_minutes=30, remaining_minutes=90
        )
        assert any("weekend" in s.lower() or "mini-sessions" in s.lower()
                   or "deadline" in s.lower() for s in suggestions)
