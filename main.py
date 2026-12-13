import os
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
import httpx

BOT_TOKEN = os.getenv("BOT_TOKEN", "ВСТАВЬ_СЮДА_ТОКЕН_ОТ_BOTFATHER")
TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}"

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

PAID_PURCHASES: set[str] = set()


async def tg_request(method: str, payload: dict) -> dict:
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(f"{TELEGRAM_API}/{method}", json=payload)
        resp.raise_for_status()
        return resp.json()


@app.post("/api/create-star-invoice")
async def create_star_invoice(request: Request):
    body = await request.json()
    skin_id = body.get("skinId", "star_gazyava")
    stars_amount = int(body.get("starsAmount", 50))
    tg_user_id = body.get("tgUserId")

    if skin_id != "star_gazyava":
        return {"error": "Unknown skin"}

    payload_str = f"skin:{skin_id}:user:{tg_user_id or 'anon'}"

    data = await tg_request(
        "createInvoiceLink",
        {
            "title": "Скин «Звёздный Газява»",
            "description": "Эксклюзивный фиолетово-золотой скин для питбайка Кирики",
            "payload": payload_str,
            "provider_token": "",
            "currency": "XTR",
            "prices": [
                {"label": "Звёздный Газява", "amount": stars_amount}
            ],
        },
    )

    if not data.get("ok"):
        return {"error": data.get("description", "Failed to create invoice")}

    return {"invoiceLink": data["result"]}


@app.post("/webhook/telegram")
async def telegram_webhook(request: Request):
    update = await request.json()

    if "pre_checkout_query" in update:
        query = update["pre_checkout_query"]
        await tg_request(
            "answerPreCheckoutQuery",
            {
                "pre_checkout_query_id": query["id"],
                "ok": True,
            },
        )
        return {"ok": True}

    message = update.get("message") or {}
    payment = message.get("successful_payment")
    if payment:
        payload_str = payment.get("invoice_payload", "")
        PAID_PURCHASES.add(payload_str)
        user_id = (message.get("from") or {}).get("id")
        if user_id:
            await tg_request(
                "sendMessage",
                {
                    "chat_id": user_id,
                    "text": "★ Оплата прошла! Скин «Звёздный Газява» разблокирован в игре.",
                },
            )

    return {"ok": True}