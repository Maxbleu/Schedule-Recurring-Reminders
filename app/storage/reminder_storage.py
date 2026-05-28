import json
import os
from typing import Optional
from datetime import datetime
from app.models.reminder import Reminder, ExecutionLog

class ReminderStorage:
    """Manejo de persistencia de recordatorios usando JSON"""
    
    def __init__(self, storage_path: Optional[str] = None):
        if storage_path is None:
            storage_path = os.getenv("STORAGE_PATH", "./data/reminders.json")
        self.storage_path = storage_path
        self._ensure_storage_directory()
    
    def _ensure_storage_directory(self):
        """Crea el directorio de almacenamiento si no existe"""
        directory = os.path.dirname(self.storage_path)
        if directory and not os.path.exists(directory):
            os.makedirs(directory, exist_ok=True)
    
    def _load_data(self) -> dict:
        """Carga los datos desde el archivo JSON"""
        if not os.path.exists(self.storage_path):
            return {"reminders": [], "execution_logs": []}
        
        try:
            with open(self.storage_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return {"reminders": [], "execution_logs": []}
    
    def _save_data(self, data: dict):
        """Guarda los datos en el archivo JSON"""
        with open(self.storage_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False, default=str)
    
    def _serialize_datetime(self, obj):
        """Serializa objetos datetime para JSON"""
        if isinstance(obj, datetime):
            return obj.isoformat()
        return obj
    
    # ===== CRUD Reminders =====
    
    def get_all(self) -> list[Reminder]:
        """Obtiene todos los recordatorios"""
        data = self._load_data()
        return [Reminder(**r) for r in data.get("reminders", [])]
    
    def get_by_id(self, reminder_id: str) -> Optional[Reminder]:
        """Obtiene un recordatorio por su ID"""
        data = self._load_data()
        for r in data.get("reminders", []):
            if r["id"] == reminder_id:
                return Reminder(**r)
        return None
    
    def create(self, reminder: Reminder) -> Reminder:
        """Crea un nuevo recordatorio"""
        data = self._load_data()
        
        # Serialize reminder to dict
        reminder_dict = reminder.model_dump(mode='json')
        reminder_dict = self._serialize_reminder(reminder_dict)
        
        data["reminders"].append(reminder_dict)
        self._save_data(data)
        
        return reminder
    
    def update(self, reminder_id: str, reminder_update: dict) -> Optional[Reminder]:
        """Actualiza un recordatorio existente"""
        data = self._load_data()
        
        for i, r in enumerate(data.get("reminders", [])):
            if r["id"] == reminder_id:
                # Apply updates
                for key, value in reminder_update.items():
                    if value is not None:
                        r[key] = value
                
                r["updated_at"] = datetime.utcnow().isoformat()
                data["reminders"][i] = r
                self._save_data(data)
                
                return Reminder(**r)
        
        return None
    
    def delete(self, reminder_id: str) -> bool:
        """Elimina un recordatorio"""
        data = self._load_data()
        
        original_len = len(data["reminders"])
        data["reminders"] = [r for r in data["reminders"] if r["id"] != reminder_id]
        
        if len(data["reminders"]) < original_len:
            self._save_data(data)
            return True
        
        return False
    
    def _serialize_reminder(self, reminder_dict: dict) -> dict:
        """Serializa un recordatorio para almacenamiento"""
        for key, value in reminder_dict.items():
            if isinstance(value, datetime):
                reminder_dict[key] = value.isoformat()
            elif isinstance(value, dict):
                reminder_dict[key] = self._serialize_reminder(value)
        return reminder_dict
    
    # ===== Execution Logs =====
    
    def add_execution_log(self, log: ExecutionLog) -> ExecutionLog:
        """Añade un log de ejecución"""
        data = self._load_data()
        
        log_dict = log.model_dump(mode='json')
        log_dict["executed_at"] = log_dict["executed_at"].isoformat() if isinstance(log_dict["executed_at"], datetime) else log_dict["executed_at"]
        
        data["execution_logs"].append(log_dict)
        
        # Keep only last 1000 logs
        if len(data["execution_logs"]) > 1000:
            data["execution_logs"] = data["execution_logs"][-1000:]
        
        self._save_data(data)
        return log
    
    def get_execution_logs(self, reminder_id: Optional[str] = None, limit: int = 100) -> list[ExecutionLog]:
        """Obtiene logs de ejecución, opcionalmente filtrados por reminder_id"""
        data = self._load_data()
        logs = data.get("execution_logs", [])
        
        if reminder_id:
            logs = [log for log in logs if log["reminder_id"] == reminder_id]
        
        # Return last 'limit' logs
        return [ExecutionLog(**log) for log in logs[-limit:]]