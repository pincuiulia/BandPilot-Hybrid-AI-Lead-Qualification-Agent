from fastapi.testclient import TestClient
from app.main import app
from app.config import settings

client = TestClient(app)

def test_webhook_verification_success():
    """
    Tests successful webhook verification.
    """
    params = {
        "hub.mode": "subscribe",
        "hub.verify_token": settings.VERIFY_TOKEN,
        "hub.challenge": "123456789"
    }
    response = client.get("/webhook/", params=params)
    assert response.status_code == 200
    assert response.text == "123456789"

def test_webhook_verification_failure():
    """
    Tests failed webhook verification with wrong token.
    """
    params = {
        "hub.mode": "subscribe",
        "hub.verify_token": "wrong_token",
        "hub.challenge": "123456789"
    }
    response = client.get("/webhook/", params=params)
    assert response.status_code == 403
