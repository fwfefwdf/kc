# server/server.py
# ============================================================
# CS-Python — WebSocket-сервер для Render
# Слушает $PORT, отвечает на /healthz, запускает keep_alive
# ============================================================

import asyncio
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from websockets.asyncio.server import serve
from websockets.http11 import Response

import config
from server.room import Room


# Render задаёт PORT через переменную окружения; локально — config.PORT
PORT = int(os.environ.get("PORT", config.PORT))


class WebSocketGameServer:
    """WebSocket-обёртка вокруг Room: транспорт заменён, логика та же"""

    def __init__(self):
        self.room = Room()

    def process_request(self, connection, request):
        """HTTP health check для Render: GET /healthz → 200 OK"""
        if request.path == "/healthz":
            return Response(
                status_code=200,
                reason_phrase="OK",
                headers=[("Content-Type", "text/plain")],
                body=b"ok",
            )
        # всё остальное — WebSocket upgrade
        return None

    async def handler(self, websocket):
        """Одно WebSocket-соединение = один игрок"""
        addr = websocket.remote_address

        if self.room.is_full():
            await websocket.send(json.dumps({"type": "error", "msg": "room_full"}))
            await websocket.close()
            return

        await self.room.add_player_ws(websocket, addr)

    async def run(self):
        print(f"[SERVER] WebSocket listening on 0.0.0.0:{PORT}")

        # Запуск keep_alive (если задан RENDER_EXTERNAL_URL)
        try:
            from server.keep_alive import ping
            asyncio.create_task(ping())
        except ImportError:
            print("[SERVER] keep_alive не найден, пропускаем")

        async with serve(
            self.handler,
            "0.0.0.0",
            PORT,
            process_request=self.process_request,
        ):
            await asyncio.Future()  # работать вечно


if __name__ == "__main__":
    server = WebSocketGameServer()
    try:
        asyncio.run(server.run())
    except KeyboardInterrupt:
        print("\n[SERVER] Остановка...")
