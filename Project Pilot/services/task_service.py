import json
from database.db import get_db_connection
from logs.logger import logger


# Save new productivity task
def add_task(task):
    connection = None
    cursor = None

    try:
        logger.info(f"Adding new task to database: {task.task_name}")

        connection = get_db_connection()
        cursor = connection.cursor()

        query = """
        INSERT INTO tasks
        (task_name, deadline, priority, energy_level, focus_level, goal_type, importance)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        RETURNING id;
        """

        cursor.execute(query, (
            task.task_name,
            task.deadline,
            task.priority,
            task.energy_level,
            task.focus_level,
            task.goal_type,
            task.importance
        ))

        task_id = cursor.fetchone()[0]

        connection.commit()
        logger.info(f"Task saved successfully with ID: {task_id}")

        return task_id

    except Exception as error:
        if connection:
            connection.rollback()

        logger.error(f"Failed to add task: {error}")
        raise

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

        logger.info("Database connection closed after add_task")


# Fetch all saved tasks
def get_all_tasks():
    connection = None
    cursor = None

    try:
        logger.info("Fetching all saved tasks from database")

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT id, task_name, deadline, priority, energy_level, focus_level,
                   goal_type, importance, ai_estimated_minutes, priority_score, status
            FROM tasks
            ORDER BY deadline ASC;
        """)

        rows = cursor.fetchall()

        tasks = []

        for row in rows:
            tasks.append({
                "id": row[0],
                "task_name": row[1],
                "deadline": str(row[2]),
                "priority": row[3],
                "energy_level": row[4],
                "focus_level": row[5],
                "goal_type": row[6],
                "importance": row[7],
                "ai_estimated_minutes": row[8],
                "priority_score": row[9],
                "status": row[10]
            })

        logger.info(f"{len(tasks)} task(s) fetched from database")
        return tasks

    except Exception as error:
        logger.error(f"Failed to fetch all tasks: {error}")
        raise

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

        logger.info("Database connection closed after get_all_tasks")


# Fetch one task by task ID
def get_task_by_id(task_id):
    connection = None
    cursor = None

    try:
        logger.info(f"Fetching task by ID: {task_id}")

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT id, task_name, deadline, priority, energy_level, focus_level,
                   goal_type, importance, ai_estimated_minutes, priority_score, status
            FROM tasks
            WHERE id = %s;
        """, (task_id,))

        row = cursor.fetchone()

        if row is None:
            logger.warning(f"No task found with ID: {task_id}")
            return None

        task = {
            "id": row[0],
            "task_name": row[1],
            "deadline": str(row[2]),
            "priority": row[3],
            "energy_level": row[4],
            "focus_level": row[5],
            "goal_type": row[6],
            "importance": row[7],
            "ai_estimated_minutes": row[8],
            "priority_score": row[9],
            "status": row[10]
        }

        logger.info(f"Task fetched successfully: {task_id}")
        return task

    except Exception as error:
        logger.error(f"Failed to fetch task {task_id}: {error}")
        raise

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

        logger.info("Database connection closed after get_task_by_id")


# Update AI estimated time and priority score after AI response
def update_ai_task_values(task_id, ai_estimated_minutes, priority_score):
    connection = None
    cursor = None

    try:
        logger.info(f"Updating AI values for task ID: {task_id}")

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            UPDATE tasks
            SET ai_estimated_minutes = %s,
                priority_score = %s
            WHERE id = %s;
        """, (
            ai_estimated_minutes,
            priority_score,
            task_id
        ))

        connection.commit()
        logger.info(f"AI values updated for task ID: {task_id}")

        return True

    except Exception as error:
        if connection:
            connection.rollback()

        logger.error(f"Failed to update AI values for task {task_id}: {error}")
        raise

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

        logger.info("Database connection closed after update_ai_task_values")


# Delete task
# Because planned_tasks and ai_recommendations use ON DELETE CASCADE,
# related AI plan and booked slots will also be deleted automatically.
def delete_task(task_id):
    connection = None
    cursor = None

    try:
        logger.info(f"Deleting task ID: {task_id}")

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            "DELETE FROM tasks WHERE id = %s;",
            (task_id,)
        )

        connection.commit()
        logger.info(f"Task deleted successfully: {task_id}")

        return True

    except Exception as error:
        if connection:
            connection.rollback()

        logger.error(f"Failed to delete task {task_id}: {error}")
        raise

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

        logger.info("Database connection closed after delete_task")


# Mark task as completed
def complete_task(task_id):
    connection = None
    cursor = None

    try:
        logger.info(f"Marking task as completed: {task_id}")

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            UPDATE tasks
            SET status = 'completed'
            WHERE id = %s;
        """, (task_id,))

        connection.commit()
        logger.info(f"Task marked as completed successfully: {task_id}")

        return True

    except Exception as error:
        if connection:
            connection.rollback()

        logger.error(f"Failed to complete task {task_id}: {error}")
        raise

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

        logger.info("Database connection closed after complete_task")


# Fetch complete saved AI plan for one task
# This is used for "View AI Plan" page.
def get_task_plan_details(task_id):
    connection = None
    cursor = None

    try:
        logger.info(f"Fetching complete task plan details for task ID: {task_id}")

        connection = get_db_connection()
        cursor = connection.cursor()

        # Fetch task details
        cursor.execute("""
            SELECT id, task_name, deadline, priority, energy_level, focus_level,
                   goal_type, importance, ai_estimated_minutes, priority_score, status
            FROM tasks
            WHERE id = %s;
        """, (task_id,))

        task_row = cursor.fetchone()

        if task_row is None:
            logger.warning(f"No task plan found because task does not exist: {task_id}")
            return None

        task = {
            "id": task_row[0],
            "task_name": task_row[1],
            "deadline": str(task_row[2]),
            "priority": task_row[3],
            "energy_level": task_row[4],
            "focus_level": task_row[5],
            "goal_type": task_row[6],
            "importance": task_row[7],
            "ai_estimated_minutes": task_row[8],
            "priority_score": task_row[9],
            "status": task_row[10]
        }

        # Fetch latest AI recommendation for this task
        cursor.execute("""
            SELECT ai_plan, ai_estimated_minutes, priority_score,
                   focus_tip, motivation, tips
            FROM ai_recommendations
            WHERE task_id = %s
            ORDER BY created_at DESC
            LIMIT 1;
        """, (task_id,))

        ai_row = cursor.fetchone()

        ai_data = None

        if ai_row:
            ai_data = {
                "micro_steps": json.loads(ai_row[0]) if ai_row[0] else [],
                "ai_estimated_minutes": ai_row[1],
                "priority_score": ai_row[2],
                "focus_tip": ai_row[3],
                "motivation": ai_row[4],
                "tips": json.loads(ai_row[5]) if ai_row[5] else []
            }

        # Fetch booked calendar slots for this task
        cursor.execute("""
            SELECT id, planned_title, planned_date, start_time, end_time,
                   micro_step, ai_reason, status
            FROM planned_tasks
            WHERE task_id = %s
            ORDER BY planned_date, start_time;
        """, (task_id,))

        slot_rows = cursor.fetchall()

        booked_slots = []

        for row in slot_rows:
            booked_slots.append({
                "id": row[0],
                "planned_title": row[1],
                "planned_date": str(row[2]),
                "start_time": str(row[3]),
                "end_time": str(row[4]),
                "micro_step": row[5],
                "ai_reason": row[6],
                "status": row[7]
            })

        logger.info(
            f"Task plan details fetched for task ID {task_id}: "
            f"AI data found={ai_data is not None}, booked slots={len(booked_slots)}"
        )

        return {
            "task": task,
            "ai_data": ai_data,
            "booked_slots": booked_slots
        }

    except Exception as error:
        logger.error(f"Failed to fetch task plan details for task {task_id}: {error}")
        raise

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

        logger.info("Database connection closed after get_task_plan_details")
