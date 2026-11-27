"""Canales de aviso. Cada uno se activa solo si sus variables de entorno existen."""
import asyncio
import os
import smtplib

import httpx


async def por_telegram(texto):
    token, chat = os.getenv("TELEGRAM_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not (token and chat):
        return False
    async with httpx.AsyncClient(timeout=10) as http:
        r = await http.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat, "text": texto},
        )
        r.raise_for_status()
    return True


async def notificar(texto):
    print(f"[ALERTA] {texto}")
    # Los canales corren a la vez; si uno falla, no frena a los otros.
    resultados = await asyncio.gather(
        por_telegram(texto), return_exceptions=True
    )
    for canal, r in zip(("telegram"), resultados):
        if isinstance(r, Exception):
            print(f"[error en {canal}] {r}")
