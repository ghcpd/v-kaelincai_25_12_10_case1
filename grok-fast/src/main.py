from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy import Column, Integer, String, DateTime, select
from sqlalchemy.ext.declarative import declarative_base
import asyncio
import httpx
import datetime
from typing import Optional

app = FastAPI()

DATABASE_URL = "sqlite+aiosqlite:///appointments.db"
engine = create_async_engine(DATABASE_URL, echo=False)
async_session = async_sessionmaker(engine, expire_on_commit=False)
Base = declarative_base()

class Appointment(Base):
    __tablename__ = 'appointments'
    id = Column(Integer, primary_key=True)
    user_id = Column(String)
    datetime = Column(DateTime)
    service = Column(String)
    status = Column(String, default='requested')
    idempotency_key = Column(String, unique=True)

class AppointmentRequest(BaseModel):
    user_id: str
    datetime: str
    service: str
    idempotency_key: str

async def get_db():
    async with async_session() as session:
        yield session

@app.on_event("startup")
async def startup():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

@app.post("/appointments")
async def book_appointment(request: AppointmentRequest, db: AsyncSession = Depends(get_db)):
    # Check idempotency
    result = await db.execute(select(Appointment).where(Appointment.idempotency_key == request.idempotency_key))
    existing = result.scalars().first()
    if existing:
        return {"appointment_id": existing.id, "status": existing.status}

    # Validate datetime
    try:
        dt = datetime.datetime.fromisoformat(request.datetime)
        if dt <= datetime.datetime.now():
            raise HTTPException(status_code=400, detail="Datetime must be in future")
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid datetime format")

    # Async call to calendar with timeout
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            response = await client.get('http://127.0.0.1:8001/check_availability', params={'datetime': request.datetime})
            if response.status_code != 200:
                raise HTTPException(status_code=503, detail="Calendar unavailable")
        except httpx.TimeoutException:
            raise HTTPException(status_code=504, detail="Calendar timeout")

    # Save with transaction
    appt = Appointment(user_id=request.user_id, datetime=dt, service=request.service, idempotency_key=request.idempotency_key)
    db.add(appt)
    await db.commit()
    await db.refresh(appt)
    return {"appointment_id": appt.id, "status": "confirmed"}

print("main.py loaded")