import os
import json
import httpx
from datetime import datetime, date
from dotenv import load_dotenv
from database.db import get_db_connection
from logs.logger import logger

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_BASE_URL = os.getenv("GEMINI_BASE_URL")
GEMINI_MODEL = os.getenv("GEMINI_MODEL")


def calculate_priority_score(task):
    logger.info(f"Calculating priority score for task ID: {task.get('id')}")

    today = date.today()
    deadline = datetime.strptime(task["deadline"], "%Y-%m-%d").date()
    days_left = max((deadline - today).days, 0)

    if days_left <= 2:
        deadline_score = 45
    elif days_left <= 7:
        deadline_score = 35
    elif days_left <= 30:
        deadline_score = 20
    else:
        deadline_score = 10

    priority_score = {
        "high": 30,
        "medium": 20,
        "low": 10
    }.get(task["priority"], 10)

    importance_score = {
        "critical": 25,
        "normal": 15,
        "flexible": 5
    }.get(task["importance"], 10)

    final_score = min(deadline_score + priority_score + importance_score, 100)

    logger.info(
        f"Priority score calculated for task ID {task.get('id')}: "
        f"deadline={deadline_score}, priority={priority_score}, "
        f"importance={importance_score}, final={final_score}"
    )

    return final_score


def fallback_ai_response(task):
    logger.warning(f"Fallback AI response used for task ID: {task.get('id')}")

    goal_type = task["goal_type"].lower()
    task_name = task["task_name"].lower()
    score = calculate_priority_score(task)

    if "python" in task_name or goal_type == "study":
        micro_steps = [
            "Variables and data types",
            "Operators",
            "Conditional statements",
            "Loops",
            "Functions",
            "Lists, tuples, sets and dictionaries",
            "OOP basics",
            "Exception handling",
            "Mock test and revision"
        ]
        ai_estimated_minutes = 540

    elif "fastapi" in task_name or "project" in task_name or goal_type == "project":
        micro_steps = [
            "Requirement analysis",
            "Database schema design",
            "API route creation",
            "LLM integration",
            "Flask UI connection",
            "Testing",
            "Final demo preparation"
        ]
        ai_estimated_minutes = 420

    elif "abs" in task_name or "fitness" in task_name or goal_type == "fitness":
        micro_steps = [
            "Core strength assessment",
            "Plank and stability workout",
            "Crunches and leg raises",
            "HIIT or cardio session",
            "Diet and protein tracking",
            "Recovery and sleep check",
            "Weekly progress review"
        ]
        ai_estimated_minutes = 210

    else:
        micro_steps = [
            "Understand the task",
            "Break task into smaller parts",
            "Complete first section",
            "Review progress",
            "Final completion"
        ]
        ai_estimated_minutes = 240

    logger.info(
        f"Fallback response prepared for task ID {task.get('id')} "
        f"with {len(micro_steps)} micro-step(s)"
    )

    return {
        "micro_steps": micro_steps,
        "ai_estimated_minutes": ai_estimated_minutes,
        "priority_score": score,
        "ai_reason": "The task was prioritised using deadline, user priority, importance, goal type, energy level and focus level.",
        "focus_tip": "Use short focus sessions when focus is low and longer sessions only when energy is high.",
        "motivation": "Start with one small step and keep steady progress.",
        "tips": [
            "Short-term high-priority tasks should get calendar space first.",
            "Long-term tasks can be scheduled after urgent deadlines are completed.",
            "Fitness and long-term goals should be planned in small recurring sessions.",
            "Job, sleep, lunch, dinner and travel time should not be reduced.",
            "Optional free time can be reduced when urgent deadlines are close."
        ]
    }


async def generate_ai_breakdown_and_estimate(task):
    """
    Async handling is used only here while waiting for the LLM response.
    Other backend logic remains normal.
    """

    logger.info(f"Starting AI breakdown and estimate for task ID: {task.get('id')}")

    if not GEMINI_API_KEY:
        logger.warning("GEMINI_API_KEY not found. Using fallback AI response.")
        return fallback_ai_response(task)

    if not GEMINI_BASE_URL or not GEMINI_MODEL:
        logger.warning("Gemini base URL or model is missing. Using fallback AI response.")
        return fallback_ai_response(task)

    prompt = f"""
You are an AI Calendar Productivity Manager.

The user gives only task context. You must estimate time yourself.

Task Details:
Task Name: {task["task_name"]}
Deadline: {task["deadline"]}
Priority: {task["priority"]}
Energy Level: {task["energy_level"]}
Focus Level: {task["focus_level"]}
Goal Type: {task["goal_type"]}
Importance: {task["importance"]}

Rules:
1. Estimate total required time in minutes.
2. Prioritise short-term tasks over long-term tasks.
3. If study, break into proper topics.
4. If fitness, break into workout, diet, recovery and progress review.
5. If project, break into project phases.
6. Give calendar optimisation tips.
7. Mention that job, sleep, lunch, dinner and travel should not be reduced.
8. Keep output practical and concise.

Return ONLY valid JSON in this format:

{{
  "micro_steps": ["step 1", "step 2", "step 3"],
  "ai_estimated_minutes": 300,
  "priority_score": 85,
  "ai_reason": "short reason",
  "focus_tip": "short focus tip",
  "motivation": "short motivation",
  "tips": ["tip 1", "tip 2", "tip 3"]
}}
"""

    url = GEMINI_BASE_URL.rstrip("/") + "/chat/completions"

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {GEMINI_API_KEY}"
    }

    payload = {
        "model": GEMINI_MODEL,
        "messages": [
            {
                "role": "system",
                "content": "You are a productivity planning AI. Always return valid JSON only."
            },
            {
                "role": "user",
                "content": prompt
            }
        ]
    }

    try:
        logger.info(f"Sending request to Gemini API for task ID: {task.get('id')}")

        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(url, headers=headers, json=payload)

        logger.info(
            f"Gemini API response received for task ID {task.get('id')} "
            f"with status code {response.status_code}"
        )

        if response.status_code != 200:
            logger.warning(
                f"Gemini returned non-200 response for task ID {task.get('id')}. "
                "Using fallback AI response."
            )
            return fallback_ai_response(task)

        result = response.json()
        text = result["choices"][0]["message"]["content"]
        text = text.replace("```json", "").replace("```", "").strip()

        ai_data = json.loads(text)

        if "priority_score" not in ai_data:
            logger.warning("Priority score missing in Gemini response. Calculating score locally.")
            ai_data["priority_score"] = calculate_priority_score(task)

        logger.info(f"AI response parsed successfully for task ID: {task.get('id')}")
        return ai_data

    except Exception as error:
        logger.error(f"Gemini AI call failed for task ID {task.get('id')}: {error}")
        return fallback_ai_response(task)


def save_ai_recommendation(task_id, ai_data):
    connection = None
    cursor = None

    try:
        logger.info(f"Saving AI recommendation for task ID: {task_id}")

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO ai_recommendations
            (task_id, ai_plan, ai_estimated_minutes, priority_score, focus_tip, motivation, tips)
            VALUES (%s, %s, %s, %s, %s, %s, %s);
        """, (
            task_id,
            json.dumps(ai_data["micro_steps"]),
            ai_data["ai_estimated_minutes"],
            ai_data["priority_score"],
            ai_data["focus_tip"],
            ai_data["motivation"],
            json.dumps(ai_data["tips"])
        ))

        connection.commit()
        logger.info(f"AI recommendation saved successfully for task ID: {task_id}")

    except Exception as error:
        if connection:
            connection.rollback()

        logger.error(f"Failed to save AI recommendation for task {task_id}: {error}")
        raise

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

        logger.info("Database connection closed after save_ai_recommendation")
