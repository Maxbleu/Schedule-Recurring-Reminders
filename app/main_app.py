from dotenv import load_dotenv

# Load environment variables BEFORE importing modules that read them
load_dotenv()

from app.api.routes import router
from app.auth.dependencies import verify_token
from fastapi import FastAPI, Depends
from fastapi.responses import RedirectResponse
from contextlib import asynccontextmanager
import uvicorn, os

from app.storage.reminder_storage import ReminderStorage
from app.scheduler.scheduler_manager import ReminderScheduler
from app.timezone_config import APP_TZ, TZ_NAME

# Global instances
storage = None
reminder_scheduler = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle manager for the FastAPI app"""
    global storage, reminder_scheduler
    
    try:
        # Initialize storage
        storage = ReminderStorage()
        
        # Initialize scheduler
        from apscheduler.schedulers.asyncio import AsyncIOScheduler
        loop = None
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        
        scheduler = AsyncIOScheduler(event_loop=loop, timezone=APP_TZ)
        scheduler.start()
        app.state.scheduler = scheduler

        # Initialize reminder scheduler
        reminder_scheduler = ReminderScheduler(scheduler, storage)

        # Reschedule all active reminders
        reminder_scheduler.reschedule_all()

        print(f"Schedule Recurring Reminders API started successfully (TZ={TZ_NAME})")
        
        yield
        
    except Exception as e:
        print(f"ERROR in lifespan: {e}")
        import traceback
        traceback.print_exc()
        raise e
    finally:
        if hasattr(app.state, 'scheduler'):
            app.state.scheduler.shutdown()

import asyncio

app = FastAPI(
    title="Schedule Recurring Reminders API",
    description="API para crear y gestionar recordatorios programados con soporte para fechas específicas y recurrencia",
    version="1.0.0",
    lifespan=lifespan
)

@app.get("/", include_in_schema=False)
def redirect_to_docs():
    """Redirect root to documentation"""
    return RedirectResponse(url="/docs")

# Include router with JWT authentication
app.include_router(router, dependencies=[Depends(verify_token)])

if __name__ == "__main__":
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run(app, host="0.0.0.0", port=port)