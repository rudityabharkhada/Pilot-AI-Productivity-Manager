from fastapi import APIRouter, HTTPException
from services.calendar_service import (
    generate_default_calendar,
    get_calendar_events_for_fullcalendar
)
from logs.logger import logger

router = APIRouter()


@router.post("/generate-default-calendar")
def create_default_calendar():
    logger.info("Received request to generate default calendar")

    try:
        generate_default_calendar()
        logger.info("Default calendar generated successfully")

        return {
            "message": "Default calendar generated till Dec 2027"
        }

    except Exception as error:
        logger.error(f"Failed to generate default calendar: {error}")
        raise HTTPException(status_code=500, detail="Failed to generate default calendar")


@router.get("/calendar-view")
def calendar_view():
    logger.info("Received request to fetch calendar events")

    try:
        events = get_calendar_events_for_fullcalendar()
        logger.info(f"Fetched {len(events)} calendar events successfully")

        return {
            "message": "Calendar fetched successfully",
            "events": events
        }

    except Exception as error:
        logger.error(f"Failed to fetch calendar events: {error}")
        raise HTTPException(status_code=500, detail="Failed to fetch calendar events")
