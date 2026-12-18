"""
Original smoke tests — upgraded to mock the database so they
work without a live PostgreSQL instance.
"""

import pytest
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_home():
    response = client.get("/")
    assert response.status_code == 200
    assert "message" in response.json()


def test_dashboard():
    cursor = MagicMock()
    # fetchone: total, completed, pending, planned_slots, deadline_risk
    cursor.fetchone.side_effect = [(5,), (2,), (3,), (8,), (1,)]
    # fetchall: goal_rows, priority_rows, workload_rows
    cursor.fetchall.side_effect = [
        [("study", 3)],
        [("high", 4)],
        [("Mon", 3)],
    ]
    conn = MagicMock()
    conn.cursor.return_value = cursor

    with patch("services.dashboard_service.get_db_connection", return_value=conn):
        response = client.get("/dashboard")

    assert response.status_code == 200
    assert "dashboard" in response.json()
