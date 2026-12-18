from database.db import get_db_connection
from logs.logger import logger


def get_dashboard_data():
    connection = None
    cursor = None

    try:
        logger.info("Generating dashboard analytics data")

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("SELECT COUNT(*) FROM tasks;")
        total_tasks = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM tasks WHERE status = 'completed';")
        completed_tasks = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM tasks WHERE status = 'pending';")
        pending_tasks = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM planned_tasks;")
        planned_slots = cursor.fetchone()[0]

        cursor.execute("""
            SELECT COUNT(*) FROM tasks
            WHERE deadline <= CURRENT_DATE + INTERVAL '3 days'
            AND status = 'pending';
        """)
        deadline_risk = cursor.fetchone()[0]

        cursor.execute("""
            SELECT goal_type, COUNT(*)
            FROM tasks
            GROUP BY goal_type;
        """)
        goal_rows = cursor.fetchall()

        goal_labels = []
        goal_values = []

        for row in goal_rows:
            goal_labels.append(row[0])
            goal_values.append(row[1])

        cursor.execute("""
            SELECT priority, COUNT(*)
            FROM tasks
            GROUP BY priority;
        """)
        priority_rows = cursor.fetchall()

        priority_labels = []
        priority_values = []

        for row in priority_rows:
            priority_labels.append(row[0])
            priority_values.append(row[1])

        cursor.execute("""
            SELECT TO_CHAR(planned_date, 'Dy') AS day_name, COUNT(*)
            FROM planned_tasks
            WHERE planned_date BETWEEN CURRENT_DATE AND CURRENT_DATE + INTERVAL '7 days'
            GROUP BY day_name
            ORDER BY MIN(planned_date);
        """)
        workload_rows = cursor.fetchall()

        workload_labels = []
        workload_values = []

        for row in workload_rows:
            workload_labels.append(row[0])
            workload_values.append(row[1])

        completion_rate = 0
        if total_tasks > 0:
            completion_rate = round((completed_tasks / total_tasks) * 100, 2)

        logger.info(
            f"Dashboard analytics generated: total={total_tasks}, completed={completed_tasks}, "
            f"pending={pending_tasks}, planned_slots={planned_slots}, deadline_risk={deadline_risk}"
        )

        return {
            "total_tasks": total_tasks,
            "completed_tasks": completed_tasks,
            "pending_tasks": pending_tasks,
            "planned_slots": planned_slots,
            "deadline_risk": deadline_risk,
            "completion_rate": completion_rate,
            "goal_labels": goal_labels,
            "goal_values": goal_values,
            "priority_labels": priority_labels,
            "priority_values": priority_values,
            "workload_labels": workload_labels,
            "workload_values": workload_values,
            "improvement_tips": [
                "Short-term high-priority tasks should be completed before long-term flexible goals.",
                "Fitness goals should be planned as small recurring sessions.",
                "Study and project tasks should be broken into topic-wise or phase-wise sessions.",
                "Avoid reducing job, sleep, lunch, dinner and travel time.",
                "Use free evening and weekend slots for deep work."
            ]
        }

    except Exception as error:
        logger.error(f"Failed to generate dashboard analytics: {error}")
        raise

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

        logger.info("Database connection closed after get_dashboard_data")
