from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime
from app.db.session import API_SESSION

router = APIRouter()

async def get_db():
    db = API_SESSION()
    try:
        yield db
    finally:
        await db.close()

@router.get("/health")
async def health_check():
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}

@router.get("/ready")
async def readiness_check(db: AsyncSession = Depends(get_db)):
    checks = {"database": False, "queue": False, "cache": False, "search": False}
    try:
        # Check DB
        await db.execute("SELECT 1")
        checks["database"] = True
        
        # Check Queue
        from app.workers.queue import SQLiteQueue
        queue = SQLiteQueue()
        checks["queue"] = True
        
        # Check Cache
        from app.services.ai_orchestrator import cache
        cache.set("__health_check__", "ok", expire=10)
        checks["cache"] = True
        
        # Check Search
        from app.services.search_service import SearchService
        search = SearchService()
        checks["search"] = True
        
    except Exception as e:
        raise HTTPException(status_code=503, detail={"status": "not_ready", "checks": checks, "error": str(e)})

    return {"status": "ready", "checks": checks}
