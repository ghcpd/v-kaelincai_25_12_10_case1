import sys
sys.path.insert(0, '.')
import pytest
from httpx import AsyncClient
import respx

# Load the app
exec(open('src/main.py').read())

@pytest.mark.asyncio
async def test_book_appointment():
    # Create tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    with respx.mock as respx_mock:
        respx_mock.get("http://127.0.0.1:8001/check_availability").respond(json={"available": True})
        
        async with AsyncClient(app=app, base_url="http://test") as client:
            response = await client.post("/appointments", json={
                "user_id": "test",
                "datetime": "2025-12-15T10:00:00",
                "service": "test",
                "idempotency_key": "test_key"
            })
            assert response.status_code == 200
            data = response.json()
            assert "appointment_id" in data
            assert data["status"] == "confirmed"

@pytest.mark.asyncio
async def test_idempotency():
    # Create tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    with respx.mock as respx_mock:
        respx_mock.get("http://127.0.0.1:8001/check_availability").respond(json={"available": True})
        
        async with AsyncClient(app=app, base_url="http://test") as client:
            # First request
            response1 = await client.post("/appointments", json={
                "user_id": "test",
                "datetime": "2025-12-15T10:00:00",
                "service": "test",
                "idempotency_key": "idem_key"
            })
            assert response1.status_code == 200
            data1 = response1.json()

            # Duplicate request
            response2 = await client.post("/appointments", json={
                "user_id": "test",
                "datetime": "2025-12-15T10:00:00",
                "service": "test",
                "idempotency_key": "idem_key"
            })
            assert response2.status_code == 200
            data2 = response2.json()

            assert data1["appointment_id"] == data2["appointment_id"]