from __future__ import annotations

import os
from pathlib import Path

from datetime import datetime

from flask import Flask, redirect, url_for

from .admin import admin_bp
from .api import api_bp
from .config import Config
from .extensions import db
from .models import AdminUser, ChatConversation, ChatMessage, Client, NewsPost, SmsSettings, TariffPlan


def create_app() -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config())
    os.makedirs(app.instance_path, exist_ok=True)

    db.init_app(app)
    app.register_blueprint(admin_bp)
    app.register_blueprint(api_bp, url_prefix="/api")

    @app.route("/")
    def index():
        return redirect(url_for("admin.dashboard"))

    @app.after_request
    def add_cors_headers(response):
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, OPTIONS"
        return response

    @app.template_filter("money")
    def money_filter(value):
        try:
            amount = int(value or 0)
        except (TypeError, ValueError):
            amount = 0
        return f"{amount:,}".replace(",", " ") + " UZS"

    @app.template_filter("dt")
    def datetime_filter(value):
        if value is None:
            return "—"
        if isinstance(value, str):
            try:
                value = datetime.fromisoformat(value)
            except ValueError:
                return value
        return value.strftime("%d.%m.%Y %H:%M")

    with app.app_context():
        db.create_all()
        seed_defaults()

    return app


def seed_defaults() -> None:
    if AdminUser.query.count() == 0:
        admin = AdminUser(username="admin", display_name="GreenFood Admin")
        admin.set_password("admin123")
        db.session.add(admin)

    SmsSettings.singleton()

    if TariffPlan.query.count() == 0:
        tariffs = [
            TariffPlan(slug="power_4xl", title="Power 4XL", kcal_min=5000, kcal_max=6000, price_per_day=400000, meals_per_day=8, sort_order=1, features_json=["Cottage cheese", "Premium products", "Delivery included", "Personal approach"]),
            TariffPlan(slug="power_3xl", title="Power 3XL", kcal_min=4000, kcal_max=5000, price_per_day=350000, meals_per_day=8, sort_order=2, features_json=["Cottage cheese", "Premium products", "Delivery included", "Personal approach"]),
            TariffPlan(slug="power_2xl", title="Power 2XL", kcal_min=3500, kcal_max=4000, price_per_day=300000, meals_per_day=8, sort_order=3, features_json=["Cottage cheese", "Premium products", "Delivery included"]),
            TariffPlan(slug="power_xl", title="Power XL", kcal_min=3000, kcal_max=3500, price_per_day=250000, meals_per_day=7, sort_order=4, features_json=["Premium products", "Delivery included"]),
            TariffPlan(slug="power_sport", title="Power Sport", kcal_min=2200, kcal_max=3000, price_per_day=210000, meals_per_day=6, sort_order=5, features_json=["Balanced menu", "Delivery included"]),
            TariffPlan(slug="energy_sport", title="Energy Sport", kcal_min=1800, kcal_max=2200, price_per_day=150000, meals_per_day=6, sort_order=6, features_json=["Energy balance", "Delivery included"]),
            TariffPlan(slug="balance_lite", title="Balance Lite", kcal_min=1400, kcal_max=1800, price_per_day=120000, meals_per_day=4, sort_order=7, features_json=["Macronutrient balance", "Delivery included"]),
            TariffPlan(slug="standart", title="Standart", kcal_min=900, kcal_max=1400, price_per_day=100000, meals_per_day=4, sort_order=8, features_json=["Basic menu", "Delivery included"]),
        ]
        db.session.add_all(tariffs)

    if NewsPost.query.count() == 0:
        db.session.add_all(
            [
                NewsPost(
                    title="Trial 2-day order is live",
                    summary="New clients get 10% off the first two days.",
                    body="Use the trial program to explore the GreenFood menu and delivery quality.",
                    language="en",
                    is_published=True,
                ),
                NewsPost(
                    title="Пробный заказ на 2 дня",
                    summary="Первый заказ на 2 дня идёт со скидкой 10%",
                    body="Новый клиент может быстро протестировать сервис и подобрать тариф под свою калорийность.",
                    language="ru",
                    is_published=True,
                ),
            ],
        )

    if Client.query.count() == 0:
        client = Client(
            phone="998901234567",
            name="Demo Client",
            cashback_balance=140,
            language="ru",
            theme_mode="system",
            referral_code="GF-DEMO-CLIENT",
        )
        db.session.add(client)
        db.session.flush()
        conversation = ChatConversation(client_id=client.id, subject="Manager chat")
        db.session.add(conversation)
        db.session.flush()
        db.session.add(
            ChatMessage(
                conversation_id=conversation.id,
                sender_type="manager",
                text="Здравствуйте! Здесь менеджер GreenFood. Могу помочь по заказу, адресу или тарифу.",
            ),
        )

    db.session.commit()
