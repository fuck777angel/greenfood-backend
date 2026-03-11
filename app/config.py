from __future__ import annotations

import os
from pathlib import Path


class Config:
    SECRET_KEY = os.environ.get("GREENFOOD_SECRET_KEY", "greenfood-dev-secret")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "GREENFOOD_DATABASE_URI",
        f"sqlite:///{Path(__file__).resolve().parents[1] / 'instance' / 'greenfood.sqlite3'}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    JSON_AS_ASCII = False
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

