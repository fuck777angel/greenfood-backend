from __future__ import annotations

from datetime import datetime
from functools import wraps

from flask import Blueprint, jsonify, g, request

from .extensions import db
from .models import ChatConversation, ChatMessage, Client, NewsPost, Order, SmsSettings, TariffPlan
from .services.sms import SmsGateway
from .services.tokens import issue_client_token, resolve_client_token

api_bp = Blueprint("api", __name__)


def json_error(message: str, status: int = 400):
    return jsonify({"ok": False, "message": message}), status


def api_auth_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        token = auth_header.removeprefix("Bearer ").strip()
        if not token:
            return json_error("Missing bearer token", 401)
        client_id = resolve_client_token(token)
        if client_id is None:
            return json_error("Invalid token", 401)
        client = Client.query.get(client_id)
        if client is None:
            return json_error("Client not found", 404)
        g.client = client
        return view(*args, **kwargs)

    return wrapped


@api_bp.get("/health")
def health():
    return jsonify({"ok": True, "service": "greenfood-backend"})


@api_bp.get("/config")
def config():
    settings = SmsSettings.singleton()
    return jsonify(
        {
            "ok": True,
            "sms": {
                "provider": settings.provider_name,
                "test_mode": settings.test_mode,
                "test_button_label": "Test 123456 OTP",
            },
        },
    )


@api_bp.post("/auth/send-otp")
def send_otp():
    payload = request.get_json(silent=True) or {}
    phone = str(payload.get("phone", "")).strip()
    if not phone:
        return json_error("Phone is required")
    result = SmsGateway.send_otp(phone)
    return jsonify(
        {
            "ok": True,
            "phone": phone,
            "provider": result.provider,
            "test_mode": result.test_mode,
            "test_code": result.code if result.test_mode else None,
            "expires_in": 300,
        },
    )


@api_bp.post("/auth/verify-otp")
def verify_otp():
    payload = request.get_json(silent=True) or {}
    phone = str(payload.get("phone", "")).strip()
    code = str(payload.get("code", "")).strip()
    if not phone or not code:
        return json_error("Phone and code are required")
    if not SmsGateway.verify_otp(phone, code):
        return json_error("Invalid OTP", 401)

    client = Client.query.filter_by(phone=phone).first()
    if client is None:
        referral_code = f"GF-{phone[-4:]}-{int(datetime.utcnow().timestamp())}"
        client = Client(phone=phone, referral_code=referral_code)
        db.session.add(client)
    client.last_login_at = datetime.utcnow()
    db.session.commit()
    token = issue_client_token(client.id)
    return jsonify({"ok": True, "token": token, "client": client.to_dict()})


@api_bp.get("/news")
def news():
    lang = request.args.get("lang", "ru")
    items = (
        NewsPost.query.filter_by(is_published=True)
        .filter((NewsPost.language == lang) | (NewsPost.language == "all"))
        .order_by(NewsPost.created_at.desc())
        .all()
    )
    return jsonify({"ok": True, "items": [item.to_dict() for item in items]})


@api_bp.get("/tariffs")
def tariffs():
    items = TariffPlan.query.filter_by(is_active=True).order_by(TariffPlan.sort_order.asc()).all()
    return jsonify({"ok": True, "items": [item.to_dict() for item in items]})


@api_bp.route("/profile", methods=["GET", "PUT"])
@api_auth_required
def profile():
    client = g.client
    if request.method == "PUT":
        payload = request.get_json(silent=True) or {}
        client.name = payload.get("name", client.name)
        client.age = int(payload.get("age", client.age or 0))
        client.weight = float(payload.get("weight", client.weight or 0))
        client.height = int(payload.get("height", client.height or 0))
        client.gender = payload.get("gender", client.gender)
        client.activity_level = payload.get("activity_level", client.activity_level)
        client.language = payload.get("language", client.language)
        client.theme_mode = payload.get("theme_mode", client.theme_mode)
        db.session.commit()
    return jsonify({"ok": True, "client": client.to_dict()})


@api_bp.route("/orders", methods=["GET", "POST"])
@api_auth_required
def orders():
    client = g.client
    if request.method == "POST":
        payload = request.get_json(silent=True) or {}
        tariff = TariffPlan.query.filter_by(slug=payload.get("tariff_slug")).first()
        order = Order(
            client_id=client.id,
            tariff_id=tariff.id if tariff else None,
            tariff_name=tariff.title if tariff else str(payload.get("tariff_name", "")),
            days_selected=int(payload.get("days_selected", 2)),
            days_delivered=int(payload.get("days_delivered", payload.get("days_selected", 2))),
            total=int(payload.get("total", 0)),
            address=str(payload.get("address", "")),
            status="confirmed",
            promo_code=str(payload.get("promo_code", "")),
            notes=str(payload.get("notes", "")),
        )
        db.session.add(order)
        db.session.commit()
        return jsonify({"ok": True, "order": order.to_dict()})

    items = client.orders.order_by(Order.created_at.desc()).all()
    return jsonify({"ok": True, "items": [item.to_dict() for item in items]})


@api_bp.route("/chat", methods=["GET"])
@api_auth_required
def chat():
    client = g.client
    conversation = client.conversations.order_by(ChatConversation.created_at.desc()).first()
    if conversation is None:
        conversation = ChatConversation(client_id=client.id, subject="Support chat")
        db.session.add(conversation)
        db.session.flush()
        welcome = ChatMessage(
            conversation_id=conversation.id,
            sender_type="manager",
            text="Здравствуйте! Чем могу помочь?",
            is_read=False,
        )
        db.session.add(welcome)
        db.session.commit()
    messages = conversation.messages.order_by(ChatMessage.created_at.asc()).all()
    return jsonify(
        {
            "ok": True,
            "conversation": conversation.to_dict(),
            "messages": [message.to_dict() for message in messages],
        },
    )


@api_bp.post("/chat/messages")
@api_auth_required
def send_chat_message():
    client = g.client
    conversation = client.conversations.order_by(ChatConversation.created_at.desc()).first()
    if conversation is None:
        conversation = ChatConversation(client_id=client.id, subject="Support chat")
        db.session.add(conversation)
        db.session.flush()

    payload = request.get_json(silent=True) or {}
    text = str(payload.get("text", "")).strip()
    image_url = str(payload.get("image_url", "")).strip()
    if not text and not image_url:
        return json_error("Message text or image_url is required")
    message = ChatMessage(
        conversation_id=conversation.id,
        sender_type="client",
        text=text,
        image_url=image_url,
        is_read=False,
    )
    conversation.last_message_at = datetime.utcnow()
    conversation.unread_for_manager = True
    conversation.unread_for_client = False
    db.session.add(message)
    db.session.commit()
    return jsonify({"ok": True, "message": message.to_dict()})

