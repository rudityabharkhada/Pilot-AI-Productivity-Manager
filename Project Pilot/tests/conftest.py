"""
Shared pytest fixtures and configuration for Project Pilot test suite.

Provides:
  - A fully mocked database connection (mock_db_connection / mock_db)
  - A FastAPI TestClient with all DB calls patched out
  - Canonical sample data (tasks, AI plans, booked slots, dashboard)
  - Async test support via pytest-asyncio
"""

import json
import pytest
from datetime import date, timedelta
from unittest.mock import MagicMock, patch, AsyncMock
from fastapi.testclient import TestClient


# ──────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────

def _future_date(days: int = 30) -> str:
    return str(date.today() + timedelta(days=days))


def _make_cursor(rows=None, one=None, fetchone_value=None):
    """Build a mock psycopg2 cursor."""
    cursor = MagicMock()
    cursor.fetchall.return_value = rows or []
    cursor.fetchone.return_value = fetchone_value if fetchone_value is not None else one
    return cursor


def _make_connection(cursor):
    """Build a mock psycopg2 connection that always returns *cursor*."""
    conn = MagicMock()
    conn.cursor.return_value = cursor
    return conn


# ──────────────────────────────────────────────
# Canonical sample data
# ──────────────────────────────────────────────

SAMPLE_TASK = {
    "id": 1,
    "task_name": "Learn FastAPI",
    "deadline": _future_date(30),
    "priority": "high",
    "energy_level": "high",
    "focus_level": "medium",
    "goal_type": "study",
    "importance": "critical",
    "ai_estimated_minutes": 300,
    "priority_score": 75,
    "status": "pending",
}

SAMPLE_TASK_ROW = (
    SAMPLE_TASK["id"],
    SAMPLE_TASK["task_name"],
    date.today() + timedelta(days=30),   # deadline as date object
    SAMPLE_TASK["priority"],
    SAMPLE_TASK["energy_level"],
    SAMPLE_TASK["focus_level"],
    SAMPLE_TASK["goal_type"],
    SAMPLE_TASK["importance"],
    SAMPLE_TASK["ai_estimated_minutes"],
    SAMPLE_TASK["priority_score"],
    SAMPLE_TASK["status"],
)

SAMPLE_AI_DATA = {
    "micro_steps": ["Step 1", "Step 2", "Step 3"],
    "ai_estimated_minutes": 180,
    "priority_score": 80,
    "ai_reason": "High priority study task with upcoming deadline.",
    "focus_tip": "Work in 60-minute blocks.",
    "motivation": "Keep going!",
    "tips": ["Tip A", "Tip B"],
}

SAMPLE_BOOKED_SLOT = {
    "id": 10,
    "planned_title": "Learn FastAPI: Step 1",
    "planned_date": _future_date(1),
    "start_time": "19:00",
    "end_time": "20:00",
    "micro_step": "Step 1",
    "ai_reason": "High priority.",
    "status": "pending",
}

SAMPLE_DASHBOARD = {
    "total_tasks": 5,
    "completed_tasks": 2,
    "pending_tasks": 3,
    "planned_slots": 8,
    "deadline_risk": 1,
    "completion_rate": 40.0,
    "goal_labels": ["study", "fitness"],
    "goal_values": [3, 2],
    "priority_labels": ["high", "medium"],
    "priority_values": [4, 1],
    "workload_labels": ["Mon", "Tue"],
    "workload_values": [3, 5],
    "improvement_tips": [],
}


# ──────────────────────────────────────────────
# Low-level DB fixture
# ──────────────────────────────────────────────

@pytest.fixture
def mock_db_connection():
    """
    Returns a factory: call mock_db_connection(rows, fetchone_value)
    to get a (connection, cursor) pair wired together correctly.
    """
    def _factory(rows=None, fetchone_value=None):
        cursor = _make_cursor(rows=rows, fetchone_value=fetchone_value)
        conn = _make_connection(cursor)
        return conn, cursor
    return _factory


# ──────────────────────────────────────────────
# FastAPI TestClient with all DB calls mocked
# ──────────────────────────────────────────────

@pytest.fixture
def client():
    """
    A FastAPI TestClient whose every call to get_db_connection is intercepted.
    Individual tests override the cursor / connection behaviour as needed.
    """
    from main import app

    conn = MagicMock()
    cursor = MagicMock()
    conn.cursor.return_value = cursor
    cursor.fetchall.return_value = []
    cursor.fetchone.return_value = None

    targets = [
        "services.task_service.get_db_connection",
        "services.calendar_service.get_db_connection",
        "services.ai_service.get_db_connection",
        "services.dashboard_service.get_db_connection",
        "database.db.get_db_connection",
    ]

    patches = [patch(t, return_value=conn) for t in targets]
    for p in patches:
        p.start()

    with TestClient(app) as c:
        yield c

    for p in patches:
        p.stop()


# ──────────────────────────────────────────────
# Pytest markers
# ──────────────────────────────────────────────

def pytest_configure(config):
    config.addinivalue_line("markers", "unit: fast isolated unit tests")
    config.addinivalue_line("markers", "integration: end-to-end API tests using TestClient")
