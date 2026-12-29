# server/keep_alive.py
# ============================================================
# Пингует сам себя, чтобы Render не усыплял сервис (бесплатный тариф)
# ============================================================

import asyncio
import aiohttp
import os

async def ping():
    url = os.environ.get("RENDER_EXTERNAL_URL")
    if not url:
        print("[KEEP-ALIVE] RENDER_EXTERNAL_URL не задан, пинг отключён")
        return
    ping_url = url.rstrip("/") + "/healthz"
    print(f"[KEEP-ALIVE] Старт пинга {ping_url} каждые 10 минут")
    while True:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(ping_url, timeout=30) as resp:
                    print(f"[KEEP-ALIVE] Ping {ping_url} -> {resp.status}")
        except Exception as e:
            print(f"[KEEP-ALIVE] Ошибка пинга: {e}")
        await asyncio.sleep(600)  # 10 минут
