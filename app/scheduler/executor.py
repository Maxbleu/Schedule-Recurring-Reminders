import logging
import requests
from datetime import datetime
from app.models.reminder import Reminder, ExecutionLog
from app.storage.reminder_storage import ReminderStorage
from app.timezone_config import APP_TZ

logger = logging.getLogger("reminder.executor")


class ReminderExecutor:
    """Ejecutor de recordatorios - hace POST a callback_url"""

    def __init__(self, storage: ReminderStorage):
        self.storage = storage

    async def execute_reminder(self, reminder: Reminder) -> ExecutionLog:
        """Ejecuta un recordatorio haciendo POST a callback_url"""
        log = ExecutionLog(
            reminder_id=reminder.id,
            executed_at=datetime.now(APP_TZ),
            success=False
        )

        if not reminder.callback_url:
            log.error_message = "No callback_url configured"
            logger.warning("Reminder %s skipped: no callback_url", reminder.id)
            self.storage.add_execution_log(log)
            return log

        logger.info("Firing reminder %s -> POST %s", reminder.id, reminder.callback_url)

        try:
            payload = {
                "reminder_id": reminder.id,
                "title": reminder.title,
                "description": reminder.description,
                "scheduled_datetime": reminder.scheduled_datetime.isoformat() if reminder.scheduled_datetime else None,
                "execution_time": datetime.now(APP_TZ).isoformat(),
                "metadata": reminder.metadata or {}
            }

            response = requests.post(
                reminder.callback_url,
                json=payload,
                timeout=30,
                headers={"Content-Type": "application/json"}
            )

            log.success = response.status_code in [200, 201, 202, 204]
            log.response_status = response.status_code
            log.response_body = response.text[:500] if response.text else None

            if log.success:
                logger.info("Reminder %s callback OK (%s)", reminder.id, response.status_code)
            else:
                log.error_message = f"HTTP {response.status_code}"
                logger.error("Reminder %s callback failed: HTTP %s - %s",
                             reminder.id, response.status_code, log.response_body)

        except requests.Timeout:
            log.error_message = "Request timeout"
            logger.error("Reminder %s callback timeout (%s)", reminder.id, reminder.callback_url)
        except requests.RequestException as e:
            log.error_message = str(e)
            logger.error("Reminder %s callback error: %s", reminder.id, e)
        except Exception as e:
            log.error_message = f"Unexpected error: {str(e)}"
            logger.exception("Reminder %s unexpected error", reminder.id)

        self.storage.add_execution_log(log)
        return log