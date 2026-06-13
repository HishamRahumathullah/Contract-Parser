import hashlib
import uuid
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.db.session import API_SESSION
from app.models.contract import Contract, User, Organization
from app.services.storage_service import StorageService
from app.workers.queue import SQLiteQueue
from app.core.security import verify_clerk_token

router = APIRouter()
storage = StorageService()

async def get_db():
    db = API_SESSION()
    try:
        yield db
    finally:
        await db.close()

# Temporary mock for user retrieval
async def get_current_user(db: AsyncSession, token_data: dict = Depends(verify_clerk_token)):
    # Create mock org and user for MVP if empty
    result = await db.execute(select(User).limit(1))
    user = result.scalars().first()
    if not user:
        org = Organization(name="Test Org")
        db.add(org)
        await db.commit()
        await db.refresh(org)
        user = User(org_id=org.id, clerk_id="test_clerk", email="test@example.com")
        db.add(user)
        await db.commit()
        await db.refresh(user)
    return user

@router.post("/contracts")
async def create_contract(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    if file.size > 100 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File too large")
        
    content = await file.read()
    file_hash = hashlib.sha256(content).hexdigest()
    
    # Check if duplicate
    existing = await db.execute(select(Contract).where(Contract.file_hash_sha256 == file_hash))
    if existing.scalars().first():
        raise HTTPException(status_code=409, detail="Document already exists")
        
    # Upload to R2
    key = f"contracts/{user.org_id}/{uuid.uuid4()}_{file.filename}"
    
    # In a real async flow, we might want to use aiobotocore or run this in a threadpool
    import io
    file_obj = io.BytesIO(content)
    storage.upload_file(key, file_obj)
    
    # Create DB record
    contract = Contract(
        org_id=user.org_id,
        uploaded_by=user.id,
        r2_key=key,
        file_hash_sha256=file_hash,
        file_size_bytes=len(content),
        status="uploaded"
    )
    db.add(contract)
    await db.commit()
    await db.refresh(contract)
    
    # Enqueue extraction job
    queue = SQLiteQueue()
    queue.enqueue("process_document", {
        "contract_id": str(contract.id),
        "r2_key": key,
        "is_scanned": file.content_type in ["image/jpeg", "image/png", "application/pdf"]
    })
    
    return {"id": contract.id, "status": "uploaded"}

@router.get("/contracts/{id}")
async def get_contract(id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Contract).where(Contract.id == id))
    contract = result.scalars().first()
    if not contract:
        raise HTTPException(status_code=404, detail="Contract not found")
    return contract

@router.get("/contracts/{id}/download")
async def download_contract(id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Contract).where(Contract.id == id))
    contract = result.scalars().first()
    if not contract:
        raise HTTPException(status_code=404, detail="Contract not found")
        
    url = storage.get_presigned_url(contract.r2_key)
    return {"download_url": url}

@router.get("/contracts/{id}/status")
async def get_contract_status(id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Contract).where(Contract.id == id))
    contract = result.scalars().first()
    if not contract:
        raise HTTPException(status_code=404, detail="Contract not found")
    return {"status": contract.status}
