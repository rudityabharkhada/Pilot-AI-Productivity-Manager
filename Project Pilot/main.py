from fastapi import FastAPI
from routes import task_routes, calendar_routes, ai_routes, dashboard_routes
from logs.logger import logger

app = FastAPI(
    title="Project Pilot - AI Calendar Productivity Manager",
    description="Calendar-based AI productivity planner",
    version="1.0"
)

logger.info("Starting Project Pilot FastAPI server")

app.include_router(task_routes.router)
logger.info("Task routes registered successfully")

app.include_router(calendar_routes.router)
logger.info("Calendar routes registered successfully")

app.include_router(ai_routes.router)
logger.info("AI routes registered successfully")

app.include_router(dashboard_routes.router)
logger.info("Dashboard routes registered successfully")


@app.get("/")
def home():
    logger.info("Home endpoint accessed")
    return {
        "message": "Welcome to Project Pilot AI Calendar Productivity Manager"
    }
