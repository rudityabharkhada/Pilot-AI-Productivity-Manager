from database.db import get_db_connection
from datetime import date, datetime, time, timedelta
from logs.logger import logger


def generate_default_calendar():
    connection = None
    cursor = None

    try:
        logger.info("Generating default fixed calendar events")

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("DELETE FROM calendar_events WHERE event_type = 'fixed';")
        logger.info("Existing fixed calendar events deleted")

        start_date = date.today()
        end_date = date(2027, 12, 31)
        current_date = start_date
        inserted_count = 0

        while current_date <= end_date:
            weekday = current_date.weekday()

            fixed_events = [
                ("Sleep", "00:00", "06:30"),
                ("Lunch", "13:00", "14:00"),
                ("Dinner", "20:00", "21:00"),
                ("Sleep", "23:00", "23:59")
            ]

            if weekday < 5:
                fixed_events.extend([
                    ("Travel to Office", "08:00", "09:00"),
                    ("Job", "09:00", "18:00"),
                    ("Travel Back", "18:00", "19:00")
                ])

            for title, start, end in fixed_events:
                cursor.execute("""
                    INSERT INTO calendar_events
                    (event_title, event_date, start_time, end_time, event_type)
                    VALUES (%s, %s, %s, %s, %s);
                """, (title, current_date, start, end, "fixed"))
                inserted_count += 1

            current_date += timedelta(days=1)

        connection.commit()
        logger.info(f"Default calendar generated successfully with {inserted_count} fixed event(s)")

    except Exception as error:
        if connection:
            connection.rollback()

        logger.error(f"Failed to generate default calendar: {error}")
        raise

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

        logger.info("Database connection closed after generate_default_calendar")


def get_booked_slots(single_date):
    connection = None
    cursor = None

    try:
        logger.info(f"Fetching booked slots for date: {single_date}")

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT start_time, end_time
            FROM calendar_events
            WHERE event_date = %s

            UNION ALL

            SELECT start_time, end_time
            FROM planned_tasks
            WHERE planned_date = %s

            ORDER BY start_time;
        """, (single_date, single_date))

        rows = cursor.fetchall()
        logger.info(f"{len(rows)} booked slot(s) found for date: {single_date}")

        return rows

    except Exception as error:
        logger.error(f"Failed to fetch booked slots for {single_date}: {error}")
        raise

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

        logger.info("Database connection closed after get_booked_slots")


def get_all_free_slots_until(max_deadline):
    """
    Finds all free slots from today until the latest selected task deadline.
    It avoids fixed events and already planned tasks.
    """

    logger.info(f"Finding all free slots until deadline: {max_deadline}")

    today = date.today()
    max_deadline_date = datetime.strptime(max_deadline, "%Y-%m-%d").date()

    all_slots = []
    current_date = today

    while current_date <= max_deadline_date:
        booked = get_booked_slots(current_date)

        day_start = datetime.combine(current_date, time(6, 30))
        day_end = datetime.combine(current_date, time(23, 0))

        current_start = day_start

        for slot in booked:
            booked_start = datetime.combine(current_date, slot[0])
            booked_end = datetime.combine(current_date, slot[1])

            if current_start < booked_start:
                gap_minutes = int((booked_start - current_start).total_seconds() / 60)

                if gap_minutes >= 30:
                    all_slots.append({
                        "date": str(current_date),
                        "start_time": current_start.time().strftime("%H:%M"),
                        "end_time": booked_start.time().strftime("%H:%M"),
                        "available_minutes": gap_minutes
                    })

            if current_start < booked_end:
                current_start = booked_end

        if current_start < day_end:
            gap_minutes = int((day_end - current_start).total_seconds() / 60)

            if gap_minutes >= 30:
                all_slots.append({
                    "date": str(current_date),
                    "start_time": current_start.time().strftime("%H:%M"),
                    "end_time": day_end.time().strftime("%H:%M"),
                    "available_minutes": gap_minutes
                })

        current_date += timedelta(days=1)

    logger.info(f"{len(all_slots)} free slot(s) found until deadline: {max_deadline}")
    return all_slots


def split_slot(slot, session_minutes):
    """
    Converts a big free slot into smaller usable sessions.
    Example: 19:00 to 23:00 can become 4 one-hour slots.
    """

    logger.info(
        f"Splitting slot {slot['date']} {slot['start_time']}-{slot['end_time']} "
        f"into {session_minutes}-minute session(s)"
    )

    slot_date = datetime.strptime(slot["date"], "%Y-%m-%d").date()
    start = datetime.strptime(slot["start_time"], "%H:%M").time()
    end = datetime.strptime(slot["end_time"], "%H:%M").time()

    current_start = datetime.combine(slot_date, start)
    slot_end = datetime.combine(slot_date, end)

    sessions = []

    while current_start + timedelta(minutes=session_minutes) <= slot_end:
        current_end = current_start + timedelta(minutes=session_minutes)

        sessions.append({
            "date": str(slot_date),
            "start_time": current_start.time().strftime("%H:%M"),
            "end_time": current_end.time().strftime("%H:%M"),
            "minutes": session_minutes
        })

        current_start = current_end

    logger.info(f"Slot split into {len(sessions)} session(s)")
    return sessions


def session_minutes_by_focus(focus_level):
    if focus_level == "low":
        return 30
    elif focus_level == "medium":
        return 60
    return 90


def days_left(deadline):
    today = date.today()
    deadline_date = datetime.strptime(deadline, "%Y-%m-%d").date()
    return max((deadline_date - today).days, 0)


def calculate_daily_session_limit(task):
    """
    Prevents long-deadline tasks from consuming all slots immediately.
    Urgent tasks can take more daily sessions.
    Long-term tasks are spread uniformly.
    """

    d_left = days_left(task["deadline"])
    priority_score = task["priority_score"] or 50

    if d_left <= 3:
        limit = 3
    elif d_left <= 7:
        if priority_score >= 80:
            limit = 2
        else:
            limit = 1
    elif d_left <= 30:
        limit = 1
    else:
        # Long-term goals like fitness should not fill all slots immediately
        limit = 1

    logger.info(
        f"Daily session limit calculated for task {task.get('id')}: "
        f"days_left={d_left}, priority_score={priority_score}, limit={limit}"
    )

    return limit


def allocate_slots_fairly(task_plans):
    """
    Main fair scheduling engine.

    It:
    - Gives urgent tasks first preference
    - Spreads long-deadline tasks across days
    - Avoids filling all free slots with one task
    - Keeps slot distribution more balanced
    """

    logger.info(f"Starting fair slot allocation for {len(task_plans)} task plan(s)")

    if not task_plans:
        logger.warning("No task plans provided for fair slot allocation")
        return []

    max_deadline = max(task["task"]["deadline"] for task in task_plans)
    raw_free_slots = get_all_free_slots_until(max_deadline)

    # Convert free gaps into 30 min base sessions first
    base_sessions = []

    for slot in raw_free_slots:
        base_sessions.extend(split_slot(slot, 30))

    # Sort sessions by date and time
    base_sessions.sort(key=lambda s: (s["date"], s["start_time"]))

    logger.info(f"{len(base_sessions)} base 30-minute session(s) prepared")

    # Prepare task allocation state
    for item in task_plans:
        task = item["task"]
        ai_data = item["ai_data"]

        task["priority_score"] = ai_data["priority_score"]
        item["remaining_minutes"] = ai_data["ai_estimated_minutes"]
        item["allocated_slots"] = []
        item["daily_count"] = {}

        logger.info(
            f"Task prepared for allocation: id={task['id']}, "
            f"estimated_minutes={item['remaining_minutes']}, priority_score={ai_data['priority_score']}"
        )

    # Sort tasks by urgency and priority
    task_plans.sort(
        key=lambda item: (
            days_left(item["task"]["deadline"]),
            -item["ai_data"]["priority_score"]
        )
    )

    used_sessions = set()

    for session_index, session in enumerate(base_sessions):
        session_date = session["date"]

        eligible_tasks = []

        for item in task_plans:
            task = item["task"]

            if item["remaining_minutes"] <= 0:
                continue

            if session_date > task["deadline"]:
                continue

            daily_limit = calculate_daily_session_limit({
                **task,
                "priority_score": item["ai_data"]["priority_score"]
            })

            current_daily_count = item["daily_count"].get(session_date, 0)

            if current_daily_count >= daily_limit:
                continue

            eligible_tasks.append(item)

        if not eligible_tasks:
            continue

        # Choose best task for this slot
        # Urgent deadline first, then high score
        eligible_tasks.sort(
            key=lambda item: (
                days_left(item["task"]["deadline"]),
                -item["ai_data"]["priority_score"],
                item["remaining_minutes"]
            )
        )

        selected = eligible_tasks[0]
        task = selected["task"]

        # Build session based on task focus level
        focus_session_minutes = session_minutes_by_focus(task["focus_level"])

        actual_minutes = min(30, selected["remaining_minutes"])

        selected["allocated_slots"].append({
            "date": session["date"],
            "start_time": session["start_time"],
            "end_time": session["end_time"],
            "minutes": actual_minutes
        })

        selected["remaining_minutes"] -= actual_minutes
        selected["daily_count"][session_date] = selected["daily_count"].get(session_date, 0) + 1
        used_sessions.add(session_index)

    for item in task_plans:
        logger.info(
            f"Allocation summary for task ID {item['task']['id']}: "
            f"allocated_slots={len(item['allocated_slots'])}, "
            f"remaining_minutes={item['remaining_minutes']}"
        )

    logger.info("Fair slot allocation completed")
    return task_plans


def save_planned_slots(task_id, task_name, micro_steps, allocated_slots, ai_reason):
    connection = None
    cursor = None

    try:
        logger.info(f"Saving {len(allocated_slots)} planned slot(s) for task ID: {task_id}")

        connection = get_db_connection()
        cursor = connection.cursor()

        saved_slots = []

        for index, slot in enumerate(allocated_slots):
            if index < len(micro_steps):
                micro_step = micro_steps[index]
            else:
                micro_step = "Continuation / practice / review"

            planned_title = f"{task_name}: {micro_step}"

            cursor.execute("""
                INSERT INTO planned_tasks
                (task_id, planned_title, planned_date, start_time, end_time, micro_step, ai_reason)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING id;
            """, (
                task_id,
                planned_title,
                slot["date"],
                slot["start_time"],
                slot["end_time"],
                micro_step,
                ai_reason
            ))

            planned_id = cursor.fetchone()[0]

            saved_slots.append({
                "id": planned_id,
                "planned_title": planned_title,
                "planned_date": slot["date"],
                "start_time": slot["start_time"],
                "end_time": slot["end_time"],
                "micro_step": micro_step
            })

        connection.commit()
        logger.info(f"{len(saved_slots)} planned slot(s) saved for task ID: {task_id}")

        return saved_slots

    except Exception as error:
        if connection:
            connection.rollback()

        logger.error(f"Failed to save planned slots for task {task_id}: {error}")
        raise

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

        logger.info("Database connection closed after save_planned_slots")


def get_calendar_events_for_fullcalendar():
    connection = None
    cursor = None

    try:
        logger.info("Fetching calendar events for FullCalendar")

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT event_title, event_date, start_time, end_time, event_type
            FROM calendar_events
            WHERE event_date BETWEEN CURRENT_DATE AND CURRENT_DATE + INTERVAL '180 days'

            UNION ALL

            SELECT planned_title, planned_date, start_time, end_time, 'ai_planned'
            FROM planned_tasks
            WHERE planned_date BETWEEN CURRENT_DATE AND CURRENT_DATE + INTERVAL '180 days'

            ORDER BY event_date, start_time;
        """)

        rows = cursor.fetchall()

        events = []

        for row in rows:
            events.append({
                "title": row[0],
                "start": f"{row[1]}T{row[2]}",
                "end": f"{row[1]}T{row[3]}",
                "type": row[4]
            })

        logger.info(f"{len(events)} event(s) prepared for FullCalendar")
        return events

    except Exception as error:
        logger.error(f"Failed to fetch FullCalendar events: {error}")
        raise

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

        logger.info("Database connection closed after get_calendar_events_for_fullcalendar")
