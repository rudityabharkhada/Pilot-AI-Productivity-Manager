import json
import asyncio
from datetime import datetime

from fastapi import APIRouter, Query, HTTPException
from fastapi.responses import StreamingResponse

from services.task_service import get_task_by_id, update_ai_task_values
from services.calendar_service import allocate_slots_fairly, save_planned_slots
from services.ai_service import generate_ai_breakdown_and_estimate, save_ai_recommendation
from logs.logger import logger

router = APIRouter()


def calculate_booked_minutes(slots):
    logger.info(f"Calculating booked minutes for {len(slots)} slots")
    total = 0

    for slot in slots:
        start = datetime.strptime(slot["start_time"], "%H:%M")
        end = datetime.strptime(slot["end_time"], "%H:%M")
        total += int((end - start).total_seconds() / 60)

    logger.info(f"Total booked minutes calculated: {total}")
    return total


def build_flexible_suggestions(task, ai_data, available_minutes, remaining_minutes):
    logger.info(f"Building flexible suggestions for task ID: {task['id']}")

    if remaining_minutes <= 0:
        return [
            "All required time was booked before the deadline.",
            "Continue with the planned calendar slots.",
            "Use the last booked slot for review if you finish early."
        ]

    return [
        f"Only {available_minutes} minutes could be booked before the deadline.",
        f"{remaining_minutes} minutes are still remaining.",
        "Urgent tasks with closer deadlines should get more slots first.",
        "Tasks with later deadlines should be shifted to later days instead of consuming all early slots.",
        "For example, if Task 1 is due in 3 days and Task 2 is due in 6 days, schedule Task 1 first and spread Task 2 across days 4 to 6.",
        "Use weekend morning or evening slots for remaining work.",
        "Split remaining work into 20 to 30 minute mini-sessions.",
        "Do not reduce job, sleep, lunch, dinner or travel time."
    ]


async def generate_ai_only(task):
    logger.info(f"Generating AI-only plan for task ID: {task['id']}")
    ai_data = await generate_ai_breakdown_and_estimate(task)
    logger.info(f"AI-only plan generated for task ID: {task['id']}")

    return {
        "task": task,
        "ai_data": ai_data
    }


def save_ai_and_task_values(task, ai_data):
    task_id = task["id"]

    logger.info(f"Saving AI values and recommendation for task ID: {task_id}")

    update_ai_task_values(
        task_id,
        ai_data["ai_estimated_minutes"],
        ai_data["priority_score"]
    )

    save_ai_recommendation(task_id, ai_data)

    logger.info(f"AI values and recommendation saved for task ID: {task_id}")


def finalise_fair_batch_plans(ai_results):
    """
    This function does fair slot allocation for all selected tasks together.
    This is the key fix.
    """

    logger.info(f"Finalising fair batch plans for {len(ai_results)} AI result(s)")

    for item in ai_results:
        save_ai_and_task_values(item["task"], item["ai_data"])

    allocated_results = allocate_slots_fairly(ai_results)

    final_results = []

    for item in allocated_results:
        task = item["task"]
        ai_data = item["ai_data"]
        allocated_slots = item["allocated_slots"]
        remaining_minutes = item["remaining_minutes"]

        logger.info(f"Saving planned slots for task ID: {task['id']}")

        booked_slots = save_planned_slots(
            task_id=task["id"],
            task_name=task["task_name"],
            micro_steps=ai_data["micro_steps"],
            allocated_slots=allocated_slots,
            ai_reason=ai_data["ai_reason"]
        )

        available_minutes = calculate_booked_minutes(booked_slots)

        if remaining_minutes > 0:
            scheduling_warning = (
                f"Partial booking completed. {available_minutes} minutes were booked, "
                f"but {remaining_minutes} minutes are still remaining."
            )
            logger.warning(f"Partial booking for task ID {task['id']}: {remaining_minutes} minutes remaining")
        else:
            scheduling_warning = "Full booking completed. Required slots were booked before the deadline."
            logger.info(f"Full booking completed for task ID: {task['id']}")

        final_results.append({
            "message": "AI plan generated and calendar updated",
            "task": task,
            "ai_data": ai_data,
            "booked_slots": booked_slots,
            "available_minutes": available_minutes,
            "remaining_minutes": remaining_minutes,
            "scheduling_warning": scheduling_warning,
            "flexible_suggestions": build_flexible_suggestions(
                task,
                ai_data,
                available_minutes,
                remaining_minutes
            )
        })

    logger.info("Fair batch planning completed")
    return final_results


@router.post("/generate-calendar-plan/{task_id}")
async def generate_calendar_plan(task_id: int):
    logger.info(f"Received single task AI calendar planning request for task ID: {task_id}")

    try:
        task = get_task_by_id(task_id)

        if task is None:
            logger.warning(f"Task not found for AI planning: {task_id}")
            return {
                "message": "Task not found"
            }

        ai_result = await generate_ai_only(task)

        final_results = finalise_fair_batch_plans([ai_result])

        logger.info(f"Single task AI calendar planning completed for task ID: {task_id}")
        return final_results[0]

    except Exception as error:
        logger.error(f"AI calendar planning failed for task ID {task_id}: {error}")
        raise HTTPException(status_code=500, detail="AI calendar planning failed")


@router.get("/generate-calendar-plan-batch-stream")
async def generate_calendar_plan_batch_stream(task_ids: list[int] = Query(...)):
    task_ids = task_ids[:3]
    logger.info(f"Received batch AI calendar planning request for task IDs: {task_ids}")

    async def event_generator():
        try:
            yield f"data: {json.dumps({'status': 'started', 'message': 'AI thinking started'})}\n\n"

            selected_tasks = []

            for task_id in task_ids:
                task = get_task_by_id(task_id)

                if task:
                    selected_tasks.append(task)
                    logger.info(f"Task selected for batch planning: {task_id}")

                    yield f"data: {json.dumps({'status': 'thinking', 'message': f'AI is analysing {task['task_name']}'})}\n\n"
                else:
                    logger.warning(f"Invalid task skipped during batch planning: {task_id}")

            if not selected_tasks:
                logger.warning("No valid tasks selected for batch AI planning")
                yield f"data: {json.dumps({'status': 'completed', 'message': 'No valid tasks selected'})}\n\n"
                return

            ai_jobs = [
                asyncio.create_task(generate_ai_only(task))
                for task in selected_tasks
            ]

            ai_results = []

            for completed_ai_job in asyncio.as_completed(ai_jobs):
                ai_result = await completed_ai_job
                ai_results.append(ai_result)

                task_name = ai_result["task"]["task_name"]

                logger.info(f"AI response generated for task: {task_name}")
                yield f"data: {json.dumps({'status': 'ai_ready', 'message': f'AI response generated for {task_name}', 'result': ai_result})}\n\n"

            yield f"data: {json.dumps({'status': 'thinking', 'message': 'Applying fair scheduling logic across selected tasks'})}\n\n"

            final_results = finalise_fair_batch_plans(ai_results)

            for final_result in final_results:
                task_name = final_result["task"]["task_name"]

                logger.info(f"Calendar updated for task: {task_name}")
                yield f"data: {json.dumps({'status': 'task_completed', 'message': f'Calendar updated for {task_name}', 'result': final_result})}\n\n"

            logger.info("Batch AI planning completed with fair slot distribution")
            yield f"data: {json.dumps({'status': 'completed', 'message': 'AI planning completed with fair slot distribution'})}\n\n"

        except Exception as error:
            logger.error(f"Batch AI planning stream failed: {error}")
            error_data = {
                "status": "error",
                "message": str(error)
            }
            yield f"data: {json.dumps(error_data)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream"
    )
