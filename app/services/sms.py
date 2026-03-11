from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import datetime, timedelta

import requests
from flask import current_app

from ..extensions import db
from ..models import OtpCode, SmsSettings


@dataclass
class SmsDispatchResult:
    code: str
    provider: str
    test_mode: bool
    external_status: int | None = None


class SmsGateway:
    @staticmethod
    def send_otp(phone: str) -> SmsDispatchResult:
        settings = SmsSettings.singleton()
        code = settings.test_code if settings.test_mode else f"{random.randint(0, 999999):06d}"

        otp = OtpCode(
            phone=phone,
            code=code,
            provider=settings.provider_name,
            is_test=settings.test_mode,
            is_verified=False,
            expires_at=datetime.utcnow() + timedelta(minutes=5),
        )
        db.session.add(otp)
        db.session.commit()

        if not settings.enabled or settings.test_mode or not settings.api_url:
            return SmsDispatchResult(
                code=code,
                provider=settings.provider_name or "test",
                test_mode=True,
            )

        payload = {
            "phone": phone,
            "message": f"GreenFood OTP: {code}",
            "sender": settings.sender,
            "login": settings.api_login,
            "api_key": settings.api_key,
        }
        try:
            response = requests.post(settings.api_url, json=payload, timeout=15)
            response.raise_for_status()
            return SmsDispatchResult(
                code=code,
                provider=settings.provider_name,
                test_mode=False,
                external_status=response.status_code,
            )
        except requests.RequestException as exc:
            current_app.logger.warning("SMS provider request failed: %s", exc)
            return SmsDispatchResult(
                code=code,
                provider=settings.provider_name,
                test_mode=True,
            )

    @staticmethod
    def verify_otp(phone: str, code: str) -> bool:
        otp = (
            OtpCode.query.filter_by(phone=phone, is_verified=False)
            .order_by(OtpCode.created_at.desc())
            .first()
        )
        if otp is None or otp.is_expired() or otp.code != code:
            return False
        otp.is_verified = True
        db.session.commit()
        return True

