from fastapi import APIRouter, HTTPException, Query, Depends, Response
from typing import Optional
from datetime import datetime

from app.timezone_config import APP_TZ

from app.models.reminder import (
    Reminder, 
    ReminderCreate, 
    ReminderUpdate, 
    ReminderListResponse,
    ExecutionLog
)
from app.storage.reminder_storage import ReminderStorage
from app.scheduler.scheduler_manager import ReminderScheduler

router = APIRouter()

# Storage instance will be injected via app state
def get_storage() -> ReminderStorage:
    from app.main_app import storage
    return storage

def get_scheduler() -> ReminderScheduler:
    from app.main_app import reminder_scheduler
    return reminder_scheduler

# ===== Health & Info =====

@router.get("/health")
async def health_check() -> dict:
    """Endpoint de salud del servicio"""
    return {"status": "ok", "service": "Schedule Recurring Reminders"}

@router.get("/")
async def root() -> dict:
    """Endpoint raíz"""
    return {
        "service": "Schedule Recurring Reminders API",
        "version": "1.0.0",
        "docs": "/docs"
    }

# ===== CRUD Reminders =====

@router.post("/reminders", response_model=Reminder, status_code=201)
async def create_reminder(
    reminder_data: ReminderCreate,
    response: Response,
    storage: ReminderStorage = Depends(get_storage),
    scheduler: ReminderScheduler = Depends(get_scheduler)
) -> Reminder:
    """
    Crea un nuevo recordatorio.
    
    - **title**: Título del recordatorio (obligatorio)
    - **description**: Descripción opcional
    - **reminder_type**: 'specific_date' o 'recurring'
    - **scheduled_datetime**: Fecha y hora para recordatorios de fecha específica
    - **recurrence**: Configuración de recurrencia (para recordatorios recurrentes)
    - **callback_url**: URL que se llamará cuando se active el recordatorio
    - **metadata**: Datos adicionales opcionales
    """
    # Create reminder with ID
    reminder = Reminder(
        **reminder_data.model_dump(),
        created_at=datetime.now(APP_TZ),
        updated_at=datetime.now(APP_TZ)
    )
    
    # Calculate next execution
    if reminder.reminder_type.value == "recurring" and reminder.recurrence:
        next_run = scheduler._calculate_next_run(reminder.recurrence)
        if next_run:
            reminder.next_execution = next_run
    
    # Save to storage
    created = storage.create(reminder)
    
    # Schedule in APScheduler
    scheduler.schedule_reminder(created)
    
    response.headers["Location"] = f"/reminders/{created.id}"
    return created


@router.get("/reminders", response_model=ReminderListResponse)
async def list_reminders(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    is_active: Optional[bool] = Query(default=None),
    storage: ReminderStorage = Depends(get_storage)
) -> ReminderListResponse:
    """
    Lista todos los recordatorios con paginación.
    
    - **page**: Número de página (default: 1)
    - **page_size**: Elementos por página (default: 20, max: 100)
    - **is_active**: Filtrar por estado activo/inactivo
    """
    all_reminders = storage.get_all()
    
    # Filter by active status if specified
    if is_active is not None:
        all_reminders = [r for r in all_reminders if r.is_active == is_active]
    
    total = len(all_reminders)
    
    # Paginate
    start = (page - 1) * page_size
    end = start + page_size
    items = all_reminders[start:end]
    
    return ReminderListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size
    )


@router.get("/reminders/{reminder_id}", response_model=Reminder)
async def get_reminder(
    reminder_id: str,
    storage: ReminderStorage = Depends(get_storage)
) -> Reminder:
    """Obtiene un recordatorio específico por su ID"""
    reminder = storage.get_by_id(reminder_id)
    
    if not reminder:
        raise HTTPException(status_code=404, detail="Reminder not found")
    
    return reminder


@router.put("/reminders/{reminder_id}", response_model=Reminder)
async def update_reminder(
    reminder_id: str,
    reminder_update: ReminderUpdate,
    storage: ReminderStorage = Depends(get_storage),
    scheduler: ReminderScheduler = Depends(get_scheduler)
) -> Reminder:
    """Actualiza un recordatorio existente"""
    # Get existing reminder
    existing = storage.get_by_id(reminder_id)
    
    if not existing:
        raise HTTPException(status_code=404, detail="Reminder not found")
    
    # Build update dict (exclude None values)
    update_data = reminder_update.model_dump(exclude_none=True)
    
    if not update_data:
        return existing
    
    # Update in storage
    updated = storage.update(reminder_id, update_data)
    
    if not updated:
        raise HTTPException(status_code=500, detail="Failed to update reminder")
    
    # Reschedule if reminder is active
    if updated.is_active:
        scheduler.schedule_reminder(updated)
    else:
        scheduler.remove_reminder(reminder_id)
    
    return updated


@router.delete("/reminders/{reminder_id}", status_code=204)
async def delete_reminder(
    reminder_id: str,
    storage: ReminderStorage = Depends(get_storage),
    scheduler: ReminderScheduler = Depends(get_scheduler)
):
    """Elimina un recordatorio"""
    # Remove from scheduler
    scheduler.remove_reminder(reminder_id)
    
    # Delete from storage
    deleted = storage.delete(reminder_id)
    
    if not deleted:
        raise HTTPException(status_code=404, detail="Reminder not found")
    
    return None


# ===== Execution Logs =====

@router.get("/reminders/{reminder_id}/logs", response_model=list[ExecutionLog])
async def get_reminder_logs(
    reminder_id: str,
    limit: int = Query(default=50, ge=1, le=500),
    storage: ReminderStorage = Depends(get_storage)
) -> list[ExecutionLog]:
    """Obtiene los logs de ejecución de un recordatorio"""
    # Verify reminder exists
    reminder = storage.get_by_id(reminder_id)
    
    if not reminder:
        raise HTTPException(status_code=404, detail="Reminder not found")
    
    return storage.get_execution_logs(reminder_id=reminder_id, limit=limit)


@router.get("/logs", response_model=list[ExecutionLog])
async def list_all_logs(
    limit: int = Query(default=100, ge=1, le=1000),
    storage: ReminderStorage = Depends(get_storage)
) -> list[ExecutionLog]:
    """Obtiene todos los logs de ejecución"""
    return storage.get_execution_logs(limit=limit)


# ===== Manual Trigger =====

@router.post("/reminders/{reminder_id}/trigger")
async def trigger_reminder(
    reminder_id: str,
    storage: ReminderStorage = Depends(get_storage),
    scheduler: ReminderScheduler = Depends(get_scheduler)
) -> dict:
    """Dispara manualmente un recordatorio"""
    reminder = storage.get_by_id(reminder_id)
    
    if not reminder:
        raise HTTPException(status_code=404, detail="Reminder not found")
    
    if not reminder.is_active:
        raise HTTPException(status_code=400, detail="Reminder is not active")
    
    # Execute directly
    log = await scheduler.executor.execute_reminder(reminder)
    
    # Update execution count
    execution_count = reminder.execution_count + 1
    storage.update(reminder_id, {
        "last_executed": datetime.now(APP_TZ).isoformat(),
        "execution_count": execution_count
    })
    
    return {
        "success": log.success,
        "executed_at": log.executed_at.isoformat(),
        "response_status": log.response_status,
        "error_message": log.error_message
    }