from pydantic import BaseModel, Field
from typing import Optional, Literal, Dict, Any
from datetime import datetime
from enum import Enum
import uuid

class RecurrenceType(str, Enum):
    """Tipos de recurrencia disponibles"""
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    YEARLY = "yearly"
    CUSTOM = "custom"
    CRON = "cron"  # Nueva: expresión cron
    NONE = "none"

class ReminderType(str, Enum):
    """Tipos de recordatorio"""
    SPECIFIC_DATE = "specific_date"
    RECURRING = "recurring"

class RecurrenceConfig(BaseModel):
    """Configuración de recurrencia"""
    type: RecurrenceType = RecurrenceType.NONE
    
    # Para recurrencias simples
    interval_value: Optional[int] = Field(default=None, description="Valor del intervalo (ej: 2 para cada 2 horas)")
    interval_unit: Optional[str] = Field(default=None, description="Unidad: minutes, hours, days, weeks, months")
    days_of_week: Optional[list[int]] = Field(default=None, description="Días de la semana (0=Lunes, 6=Domingo)")
    day_of_month: Optional[int] = Field(default=None, description="Día del mes (1-31)")
    hour: Optional[int] = Field(default=None, description="Hora del día (0-23)")
    minute: Optional[int] = Field(default=None, description="Minuto (0-59)")
    
    # Para expresión cron (6 campos): [Second] [Minute] [Hour] [Day of Month] [Month] [Day of Week]
    # Ejemplo: "0 0 14-20/2 25 * *" → Cada 2 horas (14,16,18,20) solo el día 25 de cada mes
    cron_expression: Optional[str] = Field(default=None, description="Expresión cron de 6 campos: [Second] [Minute] [Hour] [Day of Month] [Month] [Day of Week]")

class ReminderBase(BaseModel):
    """Base reminder schema"""
    title: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = Field(default=None, max_length=1000)
    reminder_type: ReminderType = ReminderType.SPECIFIC_DATE
    scheduled_datetime: Optional[datetime] = Field(default=None, description="Para recordatorios de fecha específica")
    recurrence: Optional[RecurrenceConfig] = Field(default=None, description="Configuración de recurrencia")
    callback_url: Optional[str] = Field(default=None, description="URL para hacer POST cuando se active")
    metadata: Optional[Dict[str, Any]] = Field(default=None, description="Datos adicionales")
    is_active: bool = True

class ReminderCreate(ReminderBase):
    """Schema para crear un recordatorio"""
    pass

class ReminderUpdate(BaseModel):
    """Schema para actualizar un recordatorio"""
    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    description: Optional[str] = Field(default=None, max_length=1000)
    scheduled_datetime: Optional[datetime] = None
    recurrence: Optional[RecurrenceConfig] = None
    callback_url: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    is_active: Optional[bool] = None

class Reminder(ReminderBase):
    """Schema completo de un recordatorio"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    last_executed: Optional[datetime] = None
    next_execution: Optional[datetime] = None
    execution_count: int = 0

    class Config:
        from_attributes = True

class ReminderInDB(Reminder):
    """Recordatorio tal como se almacena en base de datos"""
    pass

class ReminderListResponse(BaseModel):
    """Respuesta paginada de recordatorios"""
    items: list[Reminder]
    total: int
    page: int
    page_size: int

class ExecutionLog(BaseModel):
    """Log de ejecución de un recordatorio"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    reminder_id: str
    executed_at: datetime = Field(default_factory=datetime.utcnow)
    success: bool
    response_status: Optional[int] = None
    response_body: Optional[str] = None
    error_message: Optional[str] = None