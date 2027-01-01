from __future__ import annotations

import json
from urllib.parse import urlencode

from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.settings import SystemSetting

SETTING_KEY = "zerodha_oauth_session"


def _fernet() -> Fernet:
    key = get_settings().zerodha_token_encryption_key
    if not key:
        raise HTTPException(status_code=503, detail="ZERODHA_TOKEN_ENCRYPTION_KEY is not configured.")
    try:
        return Fernet(key.encode())
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Zerodha token encryption key is invalid.") from exc


def _state_signer() -> URLSafeTimedSerializer:
    secret = get_settings().zerodha_oauth_state_secret
    if not secret:
        raise HTTPException(status_code=503, detail="ZERODHA_OAUTH_STATE_SECRET is not configured.")
    return URLSafeTimedSerializer(secret, salt="zerodha-kite-oauth")


def create_login_url() -> str:
    settings = get_settings()
    if not settings.zerodha_api_key or not settings.zerodha_api_secret or not settings.zerodha_redirect_url:
        raise HTTPException(status_code=503, detail="Configure Zerodha API key, API secret and redirect URL.")
    state = _state_signer().dumps({"purpose": "zerodha-login"})
    params = {
        "v": "3",
        "api_key": settings.zerodha_api_key,
        "redirect_params": urlencode({"state": state}),
    }
    return "https://kite.zerodha.com/connect/login?" + urlencode(params)


def verify_oauth_state(state: str) -> None:
    try:
        payload = _state_signer().loads(state, max_age=600)
    except (BadSignature, SignatureExpired) as exc:
        raise HTTPException(status_code=400, detail="Zerodha login state is invalid or expired. Start login again.") from exc
    if payload.get("purpose") != "zerodha-login":
        raise HTTPException(status_code=400, detail="Invalid Zerodha login state.")


async def save_session(session: AsyncSession, token_data: dict) -> None:
    safe_data = {
        "access_token": token_data["access_token"],
        "refresh_token": token_data.get("refresh_token") or "",
        "user_id": token_data.get("user_id") or "",
        "login_time": str(token_data.get("login_time") or ""),
    }
    encrypted = _fernet().encrypt(json.dumps(safe_data).encode()).decode()
    row = await session.get(SystemSetting, SETTING_KEY)
    if row is None:
        row = SystemSetting(key=SETTING_KEY, value={"encrypted": encrypted}, description="Encrypted Zerodha Kite session")
        session.add(row)
    else:
        row.value = {"encrypted": encrypted}
    await session.commit()


async def load_session(session: AsyncSession) -> dict | None:
    row = await session.get(SystemSetting, SETTING_KEY)
    if row is None or not row.value.get("encrypted"):
        return None
    try:
        return json.loads(_fernet().decrypt(row.value["encrypted"].encode()))
    except (InvalidToken, ValueError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=503, detail="Stored Zerodha session cannot be decrypted. Check encryption key.") from exc


async def clear_session(session: AsyncSession) -> None:
    row = await session.get(SystemSetting, SETTING_KEY)
    if row is not None:
        await session.delete(row)
        await session.commit()
