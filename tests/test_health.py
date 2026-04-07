from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_root():
    """
    Tests the root endpoint.
    """
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["status"] == "online"

def test_health():
    """
    Tests the health endpoint.
    """
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
