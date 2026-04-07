from pydantic import BaseModel, ConfigDict, Field
from typing import List, Optional

class WhatsAppMessage(BaseModel):
    from_: str = Field("", alias="from")
    id: str
    timestamp: str
    text: Optional[dict] = None
    type: str

    model_config = ConfigDict(
        populate_by_name=True
    )

class WhatsAppContact(BaseModel):
    wa_id: str
    profile: dict

class WhatsAppValue(BaseModel):
    messaging_product: str
    metadata: dict
    contacts: Optional[List[WhatsAppContact]] = None
    messages: Optional[List[dict]] = None

class WhatsAppChange(BaseModel):
    value: WhatsAppValue
    field: str

class WhatsAppEntry(BaseModel):
    id: str
    changes: List[WhatsAppChange]

class WhatsAppWebhookPayload(BaseModel):
    object: str
    entry: List[WhatsAppEntry]

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "object": "whatsapp_business_account",
                "entry": [
                    {
                        "id": "WHATSAPP_BUSINESS_ACCOUNT_ID",
                        "changes": [
                            {
                                "value": {
                                    "messaging_product": "whatsapp",
                                    "metadata": {
                                        "display_phone_number": "PHONE_NUMBER",
                                        "phone_number_id": "PHONE_NUMBER_ID"
                                    },
                                    "contacts": [
                                        {
                                            "profile": {
                                                "name": "NAME"
                                            },
                                            "wa_id": "PHONE_NUMBER"
                                        }
                                    ],
                                    "messages": [
                                        {
                                            "from": "PHONE_NUMBER",
                                            "id": "MESSAGE_ID",
                                            "timestamp": "TIMESTAMP",
                                            "text": {
                                                "body": "Hi, I am interested in booking a band for my wedding."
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
        }
    )
