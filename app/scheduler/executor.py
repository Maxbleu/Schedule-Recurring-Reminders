import requests
from typing import Optional
from datetime import datetime
from app.models.reminder import Reminder, ExecutionLog, RecurrenceType
from app.storage.reminder_storage import ReminderStorage

class ReminderExecutor:
    """Ejecutor de recordatorios - hace POST a callback_url"""
    
    def __init__(self, storage: ReminderStorage):
        self.storage = storage
    
    async def execute_reminder(self, reminder: Reminder) -> ExecutionLog:
        """Ejecuta un recordatorio haciendo POST a callback_url"""
        log = ExecutionLog(
            reminder_id=reminder.id,
            executed_at=datetime.utcnow(),
            success=False
        )
        
        if not reminder.callback_url:
            log.error_message = "No callback_url configured"
            self.storage.add_execution_log(log)
            return log
        
        try:
            payload = {
                "reminder_id": reminder.id,
                "title": reminder.title,
                "description": reminder.description,
                "scheduled_datetime": reminder.scheduled_datetime.isoformat() if reminder.scheduled_datetime else None,
                "execution_time": datetime.utcnow().isoformat(),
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
            
            if not log.success:
                log.error_message = f"HTTP {response.status_code}"
                
        except requests.Timeout:
            log.error_message = "Request timeout"
        except requests.RequestException as e:
            log.error_message = str(e)
        except Exception as e:
            log.error_message = f"Unexpected error: {str(e)}"
        
        self.storage.add_execution_log(log)
        return log