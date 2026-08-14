from __future__ import annotations

import asyncio

SERVICE = "aitunnel-personal-agent"


def _username(telegram_user_id: int) -> str:
    return f"aitunnel:{telegram_user_id}"


def _set_sync(telegram_user_id: int, secret: str) -> None:
    import keyring
    keyring.set_password(SERVICE, _username(telegram_user_id), secret)


def _get_sync(telegram_user_id: int) -> str | None:
    import keyring
    return keyring.get_password(SERVICE, _username(telegram_user_id))


def _delete_sync(telegram_user_id: int) -> None:
    import keyring
    try:
        keyring.delete_password(SERVICE, _username(telegram_user_id))
    except Exception:
        pass


async def set_secret(telegram_user_id: int, secret: str) -> None:
    await asyncio.to_thread(_set_sync, telegram_user_id, secret)


async def get_secret(telegram_user_id: int) -> str | None:
    return await asyncio.to_thread(_get_sync, telegram_user_id)


async def delete_secret(telegram_user_id: int) -> None:
    await asyncio.to_thread(_delete_sync, telegram_user_id)
