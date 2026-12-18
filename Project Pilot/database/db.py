import os
import psycopg2
from dotenv import load_dotenv
from logs.logger import logger

load_dotenv()


# Create PostgreSQL connection
def get_db_connection():
    try:
        logger.info("Opening PostgreSQL database connection")
        return psycopg2.connect(
            host=os.getenv("DB_HOST"),
            database=os.getenv("DB_NAME"),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
            port=os.getenv("DB_PORT")
        )
    except Exception as error:
        logger.error(f"PostgreSQL database connection failed: {error}")
        raise
