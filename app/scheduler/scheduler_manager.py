from typing import Optional
from datetime import datetime, timedelta
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger
from app.models.reminder import Reminder, RecurrenceType, RecurrenceConfig
from app.scheduler.executor import ReminderExecutor
from app.storage.reminder_storage import ReminderStorage
from app.timezone_config import APP_TZ

class ReminderScheduler:
    """Manejo del scheduler de recordatorios"""
    
    def __init__(self, scheduler: AsyncIOScheduler, storage: ReminderStorage):
        self.scheduler = scheduler
        self.storage = storage
        self.executor = ReminderExecutor(storage)
    
    def schedule_reminder(self, reminder: Reminder) -> Optional[str]:
        """Programa un recordatorio en el scheduler"""
        job_id = f"reminder_{reminder.id}"
        
        # Remove existing job if any
        self.remove_reminder(reminder.id)
        
        if not reminder.is_active:
            return None
        
        if reminder.reminder_type.value == "specific_date":
            return self._schedule_specific_date(reminder, job_id)
        elif reminder.reminder_type.value == "recurring":
            return self._schedule_recurring(reminder, job_id)
        
        return None
    
    def _schedule_specific_date(self, reminder: Reminder, job_id: str) -> Optional[str]:
        """Programa un recordatorio para fecha específica"""
        if not reminder.scheduled_datetime:
            return None

        scheduled = reminder.scheduled_datetime
        if scheduled.tzinfo is None:
            scheduled = scheduled.replace(tzinfo=APP_TZ)

        # Only schedule if in the future
        if scheduled > datetime.now(APP_TZ):
            trigger = DateTrigger(run_date=scheduled, timezone=APP_TZ)
            self.scheduler.add_job(
                self._execute_job,
                trigger,
                id=job_id,
                args=[reminder.id],
                replace_existing=True
            )
            # Update next_execution
            self._update_next_execution(reminder.id, scheduled)
            return job_id

        return None
    
    def _schedule_recurring(self, reminder: Reminder, job_id: str) -> Optional[str]:
        """Programa un recordatorio recurrente"""
        recurrence = reminder.recurrence
        
        if not recurrence:
            return None
        
        trigger = self._build_recurrence_trigger(recurrence)
        
        if trigger:
            # Calculate next run from recurrence
            next_run = self._calculate_next_run(recurrence)
            
            self.scheduler.add_job(
                self._execute_job,
                trigger,
                id=job_id,
                args=[reminder.id],
                replace_existing=True,
                next_run_time=next_run
            )
            
            if next_run:
                self._update_next_execution(reminder.id, next_run)
            
            return job_id
        
        return None
    
    def _build_recurrence_trigger(self, recurrence: RecurrenceConfig):
        """Construye el trigger de APScheduler basado en la configuración"""
        
        # Handle CRON expression (6 campos: second, minute, hour, day, month, day_of_week)
        if recurrence.type == RecurrenceType.CRON and recurrence.cron_expression:
            return self._build_cron_trigger(recurrence.cron_expression)

        if recurrence.type == RecurrenceType.DAILY:
            hour = recurrence.hour or 0
            minute = recurrence.minute or 0
            return CronTrigger(hour=hour, minute=minute, timezone=APP_TZ)

        elif recurrence.type == RecurrenceType.WEEKLY:
            day_of_week = ",".join(str(d) for d in (recurrence.days_of_week or [0]))
            hour = recurrence.hour or 0
            minute = recurrence.minute or 0
            return CronTrigger(day_of_week=day_of_week, hour=hour, minute=minute, timezone=APP_TZ)

        elif recurrence.type == RecurrenceType.MONTHLY:
            day_of_month = recurrence.day_of_month or 1
            hour = recurrence.hour or 0
            minute = recurrence.minute or 0
            return CronTrigger(day=day_of_month, hour=hour, minute=minute, timezone=APP_TZ)
        
        elif recurrence.type == RecurrenceType.CUSTOM:
            interval_unit = recurrence.interval_unit or "days"
            interval_value = recurrence.interval_value or 1
            
            kwargs = {}
            
            if interval_unit == "minutes":
                kwargs["minutes"] = interval_value
            elif interval_unit == "hours":
                kwargs["hours"] = interval_value
            elif interval_unit == "days":
                kwargs["days"] = interval_value
            elif interval_unit == "weeks":
                kwargs["weeks"] = interval_value
            
            return IntervalTrigger(**kwargs)
        
        return None
    
    def _build_cron_trigger(self, cron_expression: str):
        """Construye un CronTrigger desde una expresión cron de 6 campos"""
        parts = cron_expression.strip().split()
        
        if len(parts) != 6:
            raise ValueError(
                f"La expresión cron debe tener 6 campos: [Second] [Minute] [Hour] [Day of Month] [Month] [Day of Week]\n"
                f"Ejemplo: '0 0 14-20/2 25 * *' → Cada 2 horas (14,16,18,20) solo el día 25"
            )
        
        second, minute, hour, day, month, day_of_week = parts
        
        return CronTrigger(
            second=second,
            minute=minute,
            hour=hour,
            day=day,
            month=month,
            day_of_week=day_of_week,
            timezone=APP_TZ
        )
    
    def _calculate_next_run(self, recurrence: RecurrenceConfig) -> Optional[datetime]:
        """Calcula la próxima ejecución basado en la recurrencia"""
        now = datetime.now(APP_TZ)

        if recurrence.type == RecurrenceType.DAILY:
            hour = recurrence.hour or 0
            minute = recurrence.minute or 0
            next_run = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if next_run <= now:
                next_run += timedelta(days=1)
            return next_run
        
        elif recurrence.type == RecurrenceType.CUSTOM:
            interval_value = recurrence.interval_value or 1
            interval_unit = recurrence.interval_unit or "days"
            
            if interval_unit == "minutes":
                return now + timedelta(minutes=interval_value)
            elif interval_unit == "hours":
                return now + timedelta(hours=interval_value)
            elif interval_unit == "days":
                return now + timedelta(days=interval_value)
            elif interval_unit == "weeks":
                return now + timedelta(weeks=interval_value)
        
        elif recurrence.type == RecurrenceType.CRON:
            # For cron expressions, let APScheduler calculate next run
            # Return current time so scheduler picks the next valid time
            return now
        
        return now + timedelta(days=1)
    
    def _update_next_execution(self, reminder_id: str, next_execution: datetime):
        """Actualiza la próxima ejecución en el storage"""
        self.storage.update(reminder_id, {"next_execution": next_execution.isoformat()})
    
    async def _execute_job(self, reminder_id: str):
        """Ejecuta un job programado"""
        reminder = self.storage.get_by_id(reminder_id)

        if not reminder:
            return

        # Execute the reminder
        log = await self.executor.execute_reminder(reminder)

        # Update execution count
        execution_count = reminder.execution_count + 1
        self.storage.update(reminder_id, {
            "last_executed": datetime.now(APP_TZ).isoformat(),
            "execution_count": execution_count
        })
        
        # Reschedule if recurring
        if reminder.reminder_type.value == "recurring" and reminder.is_active:
            reminder.execution_count = execution_count
            self.schedule_reminder(reminder)
    
    def remove_reminder(self, reminder_id: str) -> bool:
        """Elimina un job del scheduler"""
        job_id = f"reminder_{reminder_id}"
        try:
            self.scheduler.remove_job(job_id)
            return True
        except Exception:
            return False
    
    def reschedule_all(self):
        """Reschedula todos los recordatorios activos"""
        reminders = self.storage.get_all()
        
        for reminder in reminders:
            if reminder.is_active:
                try:
                    self.schedule_reminder(reminder)
                except Exception as e:
                    print(f"Error scheduling reminder {reminder.id}: {e}")