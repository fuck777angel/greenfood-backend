from __future__ import annotations

from datetime import datetime
from typing import Any

from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db


class TimestampMixin:
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False,
    )


class AdminUser(TimestampMixin, db.Model):
    __tablename__ = "admin_users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    display_name = db.Column(db.String(128), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)

    def set_password(self, raw_password: str) -> None:
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)


class Client(TimestampMixin, db.Model):
    __tablename__ = "clients"

    id = db.Column(db.Integer, primary_key=True)
    phone = db.Column(db.String(32), unique=True, nullable=False, index=True)
    name = db.Column(db.String(128), default="", nullable=False)
    age = db.Column(db.Integer, default=0, nullable=False)
    weight = db.Column(db.Float, default=0.0, nullable=False)
    height = db.Column(db.Integer, default=0, nullable=False)
    gender = db.Column(db.String(16), default="", nullable=False)
    activity_level = db.Column(db.String(32), default="", nullable=False)
    cashback_balance = db.Column(db.Integer, default=0, nullable=False)
    language = db.Column(db.String(8), default="ru", nullable=False)
    theme_mode = db.Column(db.String(16), default="system", nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    referral_code = db.Column(db.String(32), unique=True, nullable=False, index=True)
    notes = db.Column(db.Text, default="", nullable=False)
    last_login_at = db.Column(db.DateTime)

    orders = db.relationship("Order", back_populates="client", lazy="dynamic")
    conversations = db.relationship("ChatConversation", back_populates="client", lazy="dynamic")

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "phone": self.phone,
            "name": self.name,
            "age": self.age,
            "weight": self.weight,
            "height": self.height,
            "gender": self.gender,
            "activity_level": self.activity_level,
            "cashback_balance": self.cashback_balance,
            "language": self.language,
            "theme_mode": self.theme_mode,
            "is_active": self.is_active,
            "referral_code": self.referral_code,
            "notes": self.notes,
            "last_login_at": self.last_login_at.isoformat() if self.last_login_at else None,
        }


class OtpCode(TimestampMixin, db.Model):
    __tablename__ = "otp_codes"

    id = db.Column(db.Integer, primary_key=True)
    phone = db.Column(db.String(32), nullable=False, index=True)
    code = db.Column(db.String(8), nullable=False)
    provider = db.Column(db.String(64), nullable=False, default="test")
    is_test = db.Column(db.Boolean, default=False, nullable=False)
    is_verified = db.Column(db.Boolean, default=False, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)

    def is_expired(self) -> bool:
        return self.expires_at < datetime.utcnow()


class SmsSettings(TimestampMixin, db.Model):
    __tablename__ = "sms_settings"

    id = db.Column(db.Integer, primary_key=True, default=1)
    provider_name = db.Column(db.String(64), default="custom_json", nullable=False)
    api_url = db.Column(db.String(255), default="", nullable=False)
    api_login = db.Column(db.String(128), default="", nullable=False)
    api_key = db.Column(db.String(255), default="", nullable=False)
    sender = db.Column(db.String(64), default="GreenFood", nullable=False)
    enabled = db.Column(db.Boolean, default=False, nullable=False)
    test_mode = db.Column(db.Boolean, default=True, nullable=False)
    test_code = db.Column(db.String(8), default="123456", nullable=False)

    @classmethod
    def singleton(cls) -> "SmsSettings":
        instance = cls.query.get(1)
        if instance is None:
            instance = cls(id=1)
            db.session.add(instance)
            db.session.commit()
        return instance


class TariffPlan(TimestampMixin, db.Model):
    __tablename__ = "tariff_plans"

    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(64), unique=True, nullable=False, index=True)
    title = db.Column(db.String(128), nullable=False)
    kcal_min = db.Column(db.Integer, nullable=False)
    kcal_max = db.Column(db.Integer, nullable=False)
    price_per_day = db.Column(db.Integer, nullable=False)
    meals_per_day = db.Column(db.Integer, nullable=False)
    features_json = db.Column(db.JSON, default=list, nullable=False)
    sort_order = db.Column(db.Integer, default=0, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "slug": self.slug,
            "title": self.title,
            "kcal_min": self.kcal_min,
            "kcal_max": self.kcal_max,
            "price_per_day": self.price_per_day,
            "meals_per_day": self.meals_per_day,
            "features": self.features_json or [],
            "is_active": self.is_active,
        }


class NewsPost(TimestampMixin, db.Model):
    __tablename__ = "news_posts"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False)
    summary = db.Column(db.Text, default="", nullable=False)
    body = db.Column(db.Text, default="", nullable=False)
    language = db.Column(db.String(8), default="ru", nullable=False)
    image_url = db.Column(db.String(255), default="", nullable=False)
    is_published = db.Column(db.Boolean, default=True, nullable=False)
    published_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "summary": self.summary,
            "body": self.body,
            "language": self.language,
            "image_url": self.image_url,
            "is_published": self.is_published,
            "published_at": self.published_at.isoformat() if self.published_at else None,
        }


class Order(TimestampMixin, db.Model):
    __tablename__ = "orders"

    id = db.Column(db.Integer, primary_key=True)
    client_id = db.Column(db.Integer, db.ForeignKey("clients.id"), nullable=False)
    tariff_id = db.Column(db.Integer, db.ForeignKey("tariff_plans.id"))
    tariff_name = db.Column(db.String(128), nullable=False)
    days_selected = db.Column(db.Integer, nullable=False)
    days_delivered = db.Column(db.Integer, nullable=False)
    total = db.Column(db.Integer, nullable=False)
    address = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(32), default="confirmed", nullable=False)
    promo_code = db.Column(db.String(64), default="", nullable=False)
    notes = db.Column(db.Text, default="", nullable=False)

    client = db.relationship("Client", back_populates="orders")
    tariff = db.relationship("TariffPlan")

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "client_id": self.client_id,
            "tariff_id": self.tariff_id,
            "tariff_name": self.tariff_name,
            "days_selected": self.days_selected,
            "days_delivered": self.days_delivered,
            "total": self.total,
            "address": self.address,
            "status": self.status,
            "promo_code": self.promo_code,
            "created_at": self.created_at.isoformat(),
        }


class ChatConversation(TimestampMixin, db.Model):
    __tablename__ = "chat_conversations"

    id = db.Column(db.Integer, primary_key=True)
    client_id = db.Column(db.Integer, db.ForeignKey("clients.id"), nullable=False)
    subject = db.Column(db.String(255), default="Support chat", nullable=False)
    status = db.Column(db.String(32), default="open", nullable=False)
    unread_for_manager = db.Column(db.Boolean, default=True, nullable=False)
    unread_for_client = db.Column(db.Boolean, default=False, nullable=False)
    last_message_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    client = db.relationship("Client", back_populates="conversations")
    messages = db.relationship(
        "ChatMessage",
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="ChatMessage.created_at.asc()",
        lazy="dynamic",
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "client_id": self.client_id,
            "client_name": self.client.name,
            "client_phone": self.client.phone,
            "subject": self.subject,
            "status": self.status,
            "unread_for_manager": self.unread_for_manager,
            "unread_for_client": self.unread_for_client,
            "last_message_at": self.last_message_at.isoformat() if self.last_message_at else None,
        }


class ChatMessage(TimestampMixin, db.Model):
    __tablename__ = "chat_messages"

    id = db.Column(db.Integer, primary_key=True)
    conversation_id = db.Column(db.Integer, db.ForeignKey("chat_conversations.id"), nullable=False)
    sender_type = db.Column(db.String(16), nullable=False)
    text = db.Column(db.Text, default="", nullable=False)
    image_url = db.Column(db.String(255), default="", nullable=False)
    is_read = db.Column(db.Boolean, default=False, nullable=False)

    conversation = db.relationship("ChatConversation", back_populates="messages")

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "conversation_id": self.conversation_id,
            "sender_type": self.sender_type,
            "text": self.text,
            "image_url": self.image_url,
            "is_read": self.is_read,
            "created_at": self.created_at.isoformat(),
        }

