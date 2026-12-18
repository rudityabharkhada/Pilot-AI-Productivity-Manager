from fastapi import APIRouter, HTTPException
from models.schemas import TaskCreate
from services.task_service import (
    add_task,
    get_all_tasks,
    delete_task,
    complete_task,
    get_task_plan_details
)
from logs.logger import logger

router = APIRouter()


@router.post("/add-task")
def create_task(task: TaskCreate):
    logger.info(f"Received request to add task: {task.task_name}")

    try:
        task_id = add_task(task)
        logger.info(f"Task added successfully with ID: {task_id}")

        return {
            "message": "Task added successfully",
            "task_id": task_id
        }

    except Exception as error:
        logger.error(f"Failed to add task: {error}")
        raise HTTPException(status_code=500, detail="Failed to add task")


@router.get("/tasks")
def read_tasks():
    logger.info("Received request to fetch all tasks")

    try:
        tasks = get_all_tasks()
        logger.info(f"Fetched {len(tasks)} tasks successfully")

        return {
            "message": "Tasks fetched successfully",
            "tasks": tasks
        }

    except Exception as error:
        logger.error(f"Failed to fetch tasks: {error}")
        raise HTTPException(status_code=500, detail="Failed to fetch tasks")


@router.delete("/tasks/{task_id}")
def remove_task(task_id: int):
    logger.info(f"Received request to delete task ID: {task_id}")

    try:
        delete_task(task_id)
        logger.info(f"Task deleted successfully: {task_id}")

        return {
            "message": "Task deleted successfully"
        }

    except Exception as error:
        logger.error(f"Failed to delete task {task_id}: {error}")
        raise HTTPException(status_code=500, detail="Failed to delete task")


@router.put("/complete-task/{task_id}")
def mark_completed(task_id: int):
    logger.info(f"Received request to complete task ID: {task_id}")

    try:
        complete_task(task_id)
        logger.info(f"Task marked as completed: {task_id}")

        return {
            "message": "Task marked as completed"
        }

    except Exception as error:
        logger.error(f"Failed to complete task {task_id}: {error}")
        raise HTTPException(status_code=500, detail="Failed to complete task")


@router.get("/task-plan/{task_id}")
def read_task_plan(task_id: int):
    logger.info(f"Received request to fetch task plan for task ID: {task_id}")

    try:
        plan = get_task_plan_details(task_id)

        if plan is None:
            logger.warning(f"Task plan not found for task ID: {task_id}")
            return {
                "message": "Task plan not found"
            }

        logger.info(f"Task plan fetched successfully for task ID: {task_id}")
        return {
            "message": "Task plan fetched successfully",
            "plan": plan
        }

    except Exception as error:
        logger.error(f"Failed to fetch task plan for task {task_id}: {error}")
        raise HTTPException(status_code=500, detail="Failed to fetch task plan")
