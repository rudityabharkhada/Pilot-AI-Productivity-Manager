from fastapi import APIRouter, HTTPException
from services.dashboard_service import get_dashboard_data
from logs.logger import logger

router = APIRouter()


@router.get("/dashboard")
def dashboard():
    logger.info("Received request to generate dashboard")

    try:
        dashboard_data = get_dashboard_data()
        logger.info("Dashboard generated successfully")

        return {
            "message": "Dashboard generated successfully",
            "dashboard": dashboard_data
        }

    except Exception as error:
        logger.error(f"Failed to generate dashboard: {error}")
        raise HTTPException(status_code=500, detail="Failed to generate dashboard")
