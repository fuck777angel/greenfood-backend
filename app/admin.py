from __future__ import annotations

from functools import wraps

from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from .extensions import db
from .models import (
    AdminUser,
    ChatConversation,
    ChatMessage,
    Client,
    NewsPost,
    Order,
    SmsSettings,
    TariffPlan,
)
from .services.sms import SmsGateway

admin_bp = Blueprint("admin", __name__)


def admin_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if session.get("admin_id") is None:
            return redirect(url_for("admin.login"))
        return view(*args, **kwargs)

    return wrapped_view


@admin_bp.app_context_processor
def inject_admin():
    admin = AdminUser.query.get(session.get("admin_id")) if session.get("admin_id") else None
    return {"current_admin": admin}


@admin_bp.route("/admin/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        admin = AdminUser.query.filter_by(username=request.form.get("username", "").strip()).first()
        if admin and admin.check_password(request.form.get("password", "")):
            session["admin_id"] = admin.id
            flash("Вход выполнен", "success")
            return redirect(url_for("admin.dashboard"))
        flash("Неверный логин или пароль", "danger")
    return render_template("admin/login.html")


@admin_bp.route("/admin/logout", methods=["POST"])
@admin_required
def logout():
    session.clear()
    flash("Сессия завершена", "success")
    return redirect(url_for("admin.login"))


@admin_bp.route("/admin/")
@admin_required
def dashboard():
    return render_template(
        "admin/dashboard.html",
        stats={
            "clients": Client.query.count(),
            "orders": Order.query.count(),
            "open_chats": ChatConversation.query.filter_by(status="open").count(),
            "published_news": NewsPost.query.filter_by(is_published=True).count(),
        },
        recent_orders=Order.query.order_by(Order.created_at.desc()).limit(8).all(),
        recent_clients=Client.query.order_by(Client.created_at.desc()).limit(8).all(),
    )


@admin_bp.route("/admin/clients")
@admin_required
def clients():
    query = request.args.get("q", "").strip()
    rows = Client.query.order_by(Client.created_at.desc())
    if query:
        like = f"%{query}%"
        rows = rows.filter((Client.name.ilike(like)) | (Client.phone.ilike(like)))
    return render_template("admin/clients.html", clients=rows.all(), query=query)


@admin_bp.route("/admin/clients/<int:client_id>", methods=["GET", "POST"])
@admin_required
def client_detail(client_id: int):
    client = Client.query.get_or_404(client_id)
    if request.method == "POST":
        client.name = request.form.get("name", "").strip()
        client.age = int(request.form.get("age") or 0)
        client.weight = float(request.form.get("weight") or 0)
        client.height = int(request.form.get("height") or 0)
        client.gender = request.form.get("gender", "").strip()
        client.activity_level = request.form.get("activity_level", "").strip()
        client.notes = request.form.get("notes", "").strip()
        client.cashback_balance = int(request.form.get("cashback_balance") or 0)
        client.language = request.form.get("language", "ru")
        client.theme_mode = request.form.get("theme_mode", "system")
        client.is_active = request.form.get("is_active") == "on"
        db.session.commit()
        flash("Клиент обновлён", "success")
        return redirect(url_for("admin.client_detail", client_id=client.id))
    return render_template(
        "admin/client_detail.html",
        client=client,
        orders=client.orders.order_by(Order.created_at.desc()).all(),
        conversations=client.conversations.order_by(ChatConversation.last_message_at.desc()).all(),
    )


@admin_bp.route("/admin/tariffs", methods=["GET", "POST"])
@admin_required
def tariffs():
    if request.method == "POST":
        tariff_id = request.form.get("tariff_id")
        tariff = TariffPlan.query.get(int(tariff_id)) if tariff_id else TariffPlan()
        tariff.slug = request.form.get("slug", "").strip()
        tariff.title = request.form.get("title", "").strip()
        tariff.kcal_min = int(request.form.get("kcal_min") or 0)
        tariff.kcal_max = int(request.form.get("kcal_max") or 0)
        tariff.price_per_day = int(request.form.get("price_per_day") or 0)
        tariff.meals_per_day = int(request.form.get("meals_per_day") or 0)
        tariff.sort_order = int(request.form.get("sort_order") or 0)
        tariff.features_json = [line.strip() for line in request.form.get("features", "").splitlines() if line.strip()]
        tariff.is_active = request.form.get("is_active") == "on"
        db.session.add(tariff)
        db.session.commit()
        flash("Тариф сохранён", "success")
        return redirect(url_for("admin.tariffs"))

    edit_id = request.args.get("edit")
    selected = TariffPlan.query.get(int(edit_id)) if edit_id else None
    rows = TariffPlan.query.order_by(TariffPlan.sort_order.asc(), TariffPlan.created_at.asc()).all()
    return render_template("admin/tariffs.html", tariffs=rows, selected=selected)


@admin_bp.route("/admin/tariffs/<int:tariff_id>/delete", methods=["POST"])
@admin_required
def delete_tariff(tariff_id: int):
    tariff = TariffPlan.query.get_or_404(tariff_id)
    db.session.delete(tariff)
    db.session.commit()
    flash("Тариф удалён", "success")
    return redirect(url_for("admin.tariffs"))


@admin_bp.route("/admin/news", methods=["GET", "POST"])
@admin_required
def news():
    if request.method == "POST":
        news_id = request.form.get("news_id")
        post = NewsPost.query.get(int(news_id)) if news_id else NewsPost()
        post.title = request.form.get("title", "").strip()
        post.summary = request.form.get("summary", "").strip()
        post.body = request.form.get("body", "").strip()
        post.language = request.form.get("language", "ru")
        post.image_url = request.form.get("image_url", "").strip()
        post.is_published = request.form.get("is_published") == "on"
        db.session.add(post)
        db.session.commit()
        flash("Новость сохранена", "success")
        return redirect(url_for("admin.news"))

    edit_id = request.args.get("edit")
    selected = NewsPost.query.get(int(edit_id)) if edit_id else None
    rows = NewsPost.query.order_by(NewsPost.created_at.desc()).all()
    return render_template("admin/news.html", posts=rows, selected=selected)


@admin_bp.route("/admin/news/<int:news_id>/delete", methods=["POST"])
@admin_required
def delete_news(news_id: int):
    post = NewsPost.query.get_or_404(news_id)
    db.session.delete(post)
    db.session.commit()
    flash("Новость удалена", "success")
    return redirect(url_for("admin.news"))


@admin_bp.route("/admin/orders")
@admin_required
def orders():
    status = request.args.get("status", "").strip()
    query = request.args.get("q", "").strip()
    rows = Order.query.join(Client).order_by(Order.created_at.desc())
    if status:
        rows = rows.filter(Order.status == status)
    if query:
        like = f"%{query}%"
        rows = rows.filter(
            (Client.name.ilike(like)) |
            (Client.phone.ilike(like)) |
            (Order.tariff_name.ilike(like)) |
            (Order.address.ilike(like))
        )
    return render_template(
        "admin/orders.html",
        orders=rows.all(),
        selected_status=status,
        query=query,
    )


@admin_bp.route("/admin/orders/<int:order_id>/update", methods=["POST"])
@admin_required
def update_order(order_id: int):
    order = Order.query.get_or_404(order_id)
    order.status = request.form.get("status", order.status)
    order.notes = request.form.get("notes", order.notes)
    db.session.commit()
    flash("Заказ обновлён", "success")
    return redirect(url_for("admin.orders"))


@admin_bp.route("/admin/chats")
@admin_required
def chats():
    rows = ChatConversation.query.order_by(ChatConversation.last_message_at.desc()).all()
    return render_template("admin/chats.html", conversations=rows)


@admin_bp.route("/admin/chats/<int:conversation_id>", methods=["GET", "POST"])
@admin_required
def chat_detail(conversation_id: int):
    conversation = ChatConversation.query.get_or_404(conversation_id)
    if request.method == "POST":
        text = request.form.get("text", "").strip()
        conversation.status = request.form.get("status", conversation.status).strip() or conversation.status
        if text:
            message = ChatMessage(
                conversation=conversation,
                sender_type="manager",
                text=text,
                is_read=False,
            )
            conversation.last_message_at = message.created_at
            conversation.unread_for_client = True
            conversation.unread_for_manager = False
            db.session.add(message)
            flash("Ответ отправлен", "success")
        else:
            flash("Статус чата обновлён", "success")
        db.session.commit()
        return redirect(url_for("admin.chat_detail", conversation_id=conversation.id))
    messages = conversation.messages.order_by(ChatMessage.created_at.asc()).all()
    return render_template("admin/chat_detail.html", conversation=conversation, messages=messages)


@admin_bp.route("/admin/settings/sms", methods=["GET", "POST"])
@admin_required
def sms_settings():
    settings = SmsSettings.singleton()
    if request.method == "POST":
        settings.provider_name = request.form.get("provider_name", "custom_json").strip()
        settings.api_url = request.form.get("api_url", "").strip()
        settings.api_login = request.form.get("api_login", "").strip()
        settings.api_key = request.form.get("api_key", "").strip()
        settings.sender = request.form.get("sender", "GreenFood").strip()
        settings.enabled = request.form.get("enabled") == "on"
        settings.test_mode = request.form.get("test_mode") == "on"
        settings.test_code = request.form.get("test_code", "123456").strip() or "123456"
        db.session.commit()
        flash("SMS-настройки применены", "success")
        return redirect(url_for("admin.sms_settings"))
    return render_template("admin/sms_settings.html", settings=settings)


@admin_bp.route("/admin/settings/sms/test", methods=["POST"])
@admin_required
def sms_settings_test():
    phone = request.form.get("phone", "").strip()
    if not phone:
        flash("Введите номер для теста", "danger")
        return redirect(url_for("admin.sms_settings"))
    result = SmsGateway.send_otp(phone)
    flash(
        f"Тестовый OTP отправлен для {phone}. provider={result.provider}, code={result.code}",
        "success",
    )
    return redirect(url_for("admin.sms_settings"))
