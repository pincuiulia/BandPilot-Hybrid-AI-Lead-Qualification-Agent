from fastapi.testclient import TestClient
from app.main import app
import pytest

client = TestClient(app)

@pytest.fixture
def sample_whatsapp_payload():
    """
    Returns a sample WhatsApp webhook payload.
    """
    return {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "WHATSAPP_BUSINESS_ACCOUNT_ID",
                "changes": [
                    {
                        "value": {
                            "messaging_product": "whatsapp",
                            "metadata": {
                                "display_phone_number": "1234567890",
                                "phone_number_id": "1234567890"
                            },
                            "contacts": [
                                {
                                    "profile": {
                                        "name": "John Doe"
                                    },
                                    "wa_id": "1234567890"
                                }
                            ],
                            "messages": [
                                {
                                    "from": "1234567890",
                                    "id": "wamid.HBgLMTIzNDU2Nzg5MBQDAAIBABhGQzEwMkQzNEMzREVBNEI4OEU1RUFBAA==",
                                    "timestamp": "1614854400",
                                    "text": {
                                        "body": "Hi, I'm interested in booking a band for my wedding."
                                    },
                                    "type": "text"
                                }
                            ]
                        },
                        "field": "messages"
                    }
                ]
            }
        ]
    }

def test_webhook_receive_success(sample_whatsapp_payload):
    """
    Tests that the webhook endpoint accepts a valid payload.
    """
    response = client.post("/webhook/", json=sample_whatsapp_payload)
    assert response.status_code == 200
    assert response.json()["status"] == "success"
