"""
Unit tests for services/ai_service.py

Covers:
  - calculate_priority_score   (deadline bands, priority levels, importance levels, cap)
  - fallback_ai_response       (study / project / fitness / generic branches)
  - generate_ai_breakdown_and_estimate (no key, missing URL/model, 200 ok, non-200, parse error)
  - save_ai_recommendation     (happy path, DB error + rollback)
"""

import json
import pytest
import pytest_asyncio
from datetime import date, timedelta
from unittest.mock import MagicMock, patch, AsyncMock


# ──────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────

def _task(days_ahead=30, priority="high", importance="critical", goal_type="study",
           task_name="Learn Python"):
    deadline = str(date.today() + timedelta(days=days_ahead))
    return {
        "id": 99,
        "task_name": task_name,
        "deadline": deadline,
        "priority": priority,
        "energy_level": "high",
        "focus_level": "medium",
        "goal_type": goal_type,
        "importance": importance,
    }


def _gemini_response(ai_json: dict, status: int = 200):
    """Build a mock httpx response carrying an OpenAI-compatible Gemini body."""
    mock_resp = MagicMock()
    mock_resp.status_code = status
    body = {
        "choices": [
            {"message": {"content": json.dumps(ai_json)}}
        ]
    }
    mock_resp.json.return_value = body
    return mock_resp


# ──────────────────────────────────────────────
# calculate_priority_score
# ──────────────────────────────────────────────

class TestCalculatePriorityScore:

    @pytest.mark.unit
    def test_deadline_0_days_high_critical(self):
        from services.ai_service import calculate_priority_score
        task = _task(days_ahead=0, priority="high", importance="critical")
        score = calculate_priority_score(task)
        # 45 (deadline ≤2) + 30 (high) + 25 (critical) = 100, capped at 100
        assert score == 100

    @pytest.mark.unit
    def test_deadline_1_day(self):
        from services.ai_service import calculate_priority_score
        task = _task(days_ahead=1, priority="medium", importance="normal")
        score = calculate_priority_score(task)
        # 45 + 20 + 15 = 80
        assert score == 80

    @pytest.mark.unit
    def test_deadline_5_days(self):
        from services.ai_service import calculate_priority_score
        task = _task(days_ahead=5, priority="low", importance="flexible")
        score = calculate_priority_score(task)
        # 35 + 10 + 5 = 50
        assert score == 50

    @pytest.mark.unit
    def test_deadline_15_days(self):
        from services.ai_service import calculate_priority_score
        task = _task(days_ahead=15, priority="medium", importance="normal")
        score = calculate_priority_score(task)
        # 20 + 20 + 15 = 55
        assert score == 55

    @pytest.mark.unit
    def test_deadline_far_future(self):
        from services.ai_service import calculate_priority_score
        task = _task(days_ahead=90, priority="low", importance="flexible")
        score = calculate_priority_score(task)
        # 10 + 10 + 5 = 25
        assert score == 25

    @pytest.mark.unit
    def test_cap_at_100(self):
        from services.ai_service import calculate_priority_score
        task = _task(days_ahead=0, priority="high", importance="critical")
        score = calculate_priority_score(task)
        assert score <= 100

    @pytest.mark.unit
    def test_unknown_priority_defaults_to_10(self):
        from services.ai_service import calculate_priority_score
        task = _task(days_ahead=5, priority="unknown_value", importance="critical")
        score = calculate_priority_score(task)
        # 35 + 10 (default) + 25 = 70
        assert score == 70

    @pytest.mark.unit
    def test_unknown_importance_defaults_to_10(self):
        from services.ai_service import calculate_priority_score
        task = _task(days_ahead=5, priority="high", importance="unknown_value")
        score = calculate_priority_score(task)
        # 35 + 30 + 10 (default) = 75
        assert score == 75


# ──────────────────────────────────────────────
# fallback_ai_response
# ──────────────────────────────────────────────

class TestFallbackAiResponse:

    @pytest.mark.unit
    def test_study_goal_type(self):
        from services.ai_service import fallback_ai_response
        task = _task(goal_type="study", task_name="Generic Study")
        result = fallback_ai_response(task)
        assert result["ai_estimated_minutes"] == 540
        assert len(result["micro_steps"]) > 0
        assert "priority_score" in result
        assert "tips" in result

    @pytest.mark.unit
    def test_python_in_task_name_triggers_study_path(self):
        from services.ai_service import fallback_ai_response
        task = _task(goal_type="other", task_name="Learn Python basics")
        result = fallback_ai_response(task)
        assert result["ai_estimated_minutes"] == 540

    @pytest.mark.unit
    def test_project_goal_type(self):
        from services.ai_service import fallback_ai_response
        task = _task(goal_type="project", task_name="Build dashboard")
        result = fallback_ai_response(task)
        assert result["ai_estimated_minutes"] == 420
        assert "Requirement analysis" in result["micro_steps"]

    @pytest.mark.unit
    def test_fastapi_in_name_triggers_project_path(self):
        from services.ai_service import fallback_ai_response
        task = _task(goal_type="other", task_name="FastAPI REST API")
        result = fallback_ai_response(task)
        assert result["ai_estimated_minutes"] == 420

    @pytest.mark.unit
    def test_fitness_goal_type(self):
        from services.ai_service import fallback_ai_response
        task = _task(goal_type="fitness", task_name="Get fit")
        result = fallback_ai_response(task)
        assert result["ai_estimated_minutes"] == 210
        assert any("Core" in s for s in result["micro_steps"])

    @pytest.mark.unit
    def test_abs_in_name_triggers_fitness_path(self):
        from services.ai_service import fallback_ai_response
        task = _task(goal_type="other", task_name="Get six-pack abs")
        result = fallback_ai_response(task)
        assert result["ai_estimated_minutes"] == 210

    @pytest.mark.unit
    def test_generic_fallback(self):
        from services.ai_service import fallback_ai_response
        task = _task(goal_type="other", task_name="Random task")
        result = fallback_ai_response(task)
        assert result["ai_estimated_minutes"] == 240
        assert "Understand the task" in result["micro_steps"]

    @pytest.mark.unit
    def test_response_structure(self):
        from services.ai_service import fallback_ai_response
        task = _task()
        result = fallback_ai_response(task)
        for key in ["micro_steps", "ai_estimated_minutes", "priority_score",
                    "ai_reason", "focus_tip", "motivation", "tips"]:
            assert key in result, f"Missing key: {key}"

    @pytest.mark.unit
    def test_tips_is_a_list(self):
        from services.ai_service import fallback_ai_response
        result = fallback_ai_response(_task())
        assert isinstance(result["tips"], list)


# ──────────────────────────────────────────────
# generate_ai_breakdown_and_estimate (async)
# ──────────────────────────────────────────────

class TestGenerateAiBreakdownAndEstimate:

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_no_api_key_uses_fallback(self):
        from services import ai_service
        task = _task()
        with patch.object(ai_service, "GEMINI_API_KEY", None):
            result = await ai_service.generate_ai_breakdown_and_estimate(task)
        assert "micro_steps" in result
        assert result["ai_estimated_minutes"] > 0

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_missing_base_url_uses_fallback(self):
        from services import ai_service
        task = _task()
        with patch.object(ai_service, "GEMINI_API_KEY", "fake-key"), \
             patch.object(ai_service, "GEMINI_BASE_URL", None):
            result = await ai_service.generate_ai_breakdown_and_estimate(task)
        assert "micro_steps" in result

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_missing_model_uses_fallback(self):
        from services import ai_service
        task = _task()
        with patch.object(ai_service, "GEMINI_API_KEY", "fake-key"), \
             patch.object(ai_service, "GEMINI_BASE_URL", "https://example.com"), \
             patch.object(ai_service, "GEMINI_MODEL", None):
            result = await ai_service.generate_ai_breakdown_and_estimate(task)
        assert "micro_steps" in result

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_successful_gemini_response(self):
        from services import ai_service

        ai_json = {
            "micro_steps": ["Read docs", "Write code"],
            "ai_estimated_minutes": 120,
            "priority_score": 85,
            "ai_reason": "Deadline is soon.",
            "focus_tip": "Focus in blocks.",
            "motivation": "You can do it.",
            "tips": ["Tip 1"],
        }
        mock_resp = _gemini_response(ai_json)

        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(return_value=mock_resp)

        task = _task()
        with patch.object(ai_service, "GEMINI_API_KEY", "key"), \
             patch.object(ai_service, "GEMINI_BASE_URL", "https://api.example.com"), \
             patch.object(ai_service, "GEMINI_MODEL", "gemini-pro"), \
             patch("httpx.AsyncClient", return_value=mock_client):
            result = await ai_service.generate_ai_breakdown_and_estimate(task)

        assert result["micro_steps"] == ["Read docs", "Write code"]
        assert result["ai_estimated_minutes"] == 120
        assert result["priority_score"] == 85

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_gemini_injects_priority_score_when_missing(self):
        from services import ai_service

        ai_json = {
            "micro_steps": ["Step 1"],
            "ai_estimated_minutes": 60,
            "ai_reason": "OK.",
            "focus_tip": "Focus.",
            "motivation": "Go.",
            "tips": [],
            # deliberately missing priority_score
        }
        mock_resp = _gemini_response(ai_json)

        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(return_value=mock_resp)

        task = _task(days_ahead=1, priority="high", importance="critical")
        with patch.object(ai_service, "GEMINI_API_KEY", "key"), \
             patch.object(ai_service, "GEMINI_BASE_URL", "https://api.example.com"), \
             patch.object(ai_service, "GEMINI_MODEL", "gemini-pro"), \
             patch("httpx.AsyncClient", return_value=mock_client):
            result = await ai_service.generate_ai_breakdown_and_estimate(task)

        assert "priority_score" in result
        assert result["priority_score"] == 100  # capped

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_non_200_response_uses_fallback(self):
        from services import ai_service

        mock_resp = MagicMock()
        mock_resp.status_code = 429
        mock_resp.json.return_value = {}

        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(return_value=mock_resp)

        task = _task()
        with patch.object(ai_service, "GEMINI_API_KEY", "key"), \
             patch.object(ai_service, "GEMINI_BASE_URL", "https://api.example.com"), \
             patch.object(ai_service, "GEMINI_MODEL", "gemini-pro"), \
             patch("httpx.AsyncClient", return_value=mock_client):
            result = await ai_service.generate_ai_breakdown_and_estimate(task)

        assert "micro_steps" in result  # fallback guaranteed

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_exception_during_api_call_uses_fallback(self):
        from services import ai_service

        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(side_effect=Exception("Network error"))

        task = _task()
        with patch.object(ai_service, "GEMINI_API_KEY", "key"), \
             patch.object(ai_service, "GEMINI_BASE_URL", "https://api.example.com"), \
             patch.object(ai_service, "GEMINI_MODEL", "gemini-pro"), \
             patch("httpx.AsyncClient", return_value=mock_client):
            result = await ai_service.generate_ai_breakdown_and_estimate(task)

        assert "micro_steps" in result

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_json_fences_are_stripped(self):
        """Gemini sometimes wraps output in ```json ... ``` fences."""
        from services import ai_service

        raw_json = {
            "micro_steps": ["Step A"],
            "ai_estimated_minutes": 90,
            "priority_score": 70,
            "ai_reason": "r",
            "focus_tip": "f",
            "motivation": "m",
            "tips": [],
        }
        fenced_content = f"```json\n{json.dumps(raw_json)}\n```"

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "choices": [{"message": {"content": fenced_content}}]
        }

        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(return_value=mock_resp)

        task = _task()
        with patch.object(ai_service, "GEMINI_API_KEY", "key"), \
             patch.object(ai_service, "GEMINI_BASE_URL", "https://api.example.com"), \
             patch.object(ai_service, "GEMINI_MODEL", "gemini-pro"), \
             patch("httpx.AsyncClient", return_value=mock_client):
            result = await ai_service.generate_ai_breakdown_and_estimate(task)

        assert result["micro_steps"] == ["Step A"]


# ──────────────────────────────────────────────
# save_ai_recommendation
# ──────────────────────────────────────────────

class TestSaveAiRecommendation:

    @pytest.mark.unit
    def test_happy_path_inserts_and_commits(self):
        from services.ai_service import save_ai_recommendation
        from tests.conftest import SAMPLE_AI_DATA

        conn = MagicMock()
        cursor = MagicMock()
        conn.cursor.return_value = cursor

        with patch("services.ai_service.get_db_connection", return_value=conn):
            save_ai_recommendation(1, SAMPLE_AI_DATA)

        cursor.execute.assert_called_once()
        conn.commit.assert_called_once()
        cursor.close.assert_called_once()
        conn.close.assert_called_once()

    @pytest.mark.unit
    def test_db_error_triggers_rollback_and_raises(self):
        from services.ai_service import save_ai_recommendation
        from tests.conftest import SAMPLE_AI_DATA

        conn = MagicMock()
        cursor = MagicMock()
        cursor.execute.side_effect = Exception("DB insert error")
        conn.cursor.return_value = cursor

        with patch("services.ai_service.get_db_connection", return_value=conn):
            with pytest.raises(Exception, match="DB insert error"):
                save_ai_recommendation(1, SAMPLE_AI_DATA)

        conn.rollback.assert_called_once()
