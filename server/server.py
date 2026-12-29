# server/server.py
# ============================================================
# CS-Python — WebSocket-сервер для Render
# ============================================================

import asyncio
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from websockets.asyncio.server import serve
from websockets.http11 import Response
from websockets.datastructures import Headers

import config
from server.room import Room


# Render задаёт PORT через переменную окружения (обычно 10000)
PORT = int(os.environ.get("PORT", config.PORT))


class WebSocketGameServer:
    """WebSocket-сервер: слушает $PORT, отвечает на /healthz, передаёт игроков в Room"""

    def __init__(self):
        self.room = Room()

    def process_request(self, connection, request):
        """HTTP health check для Render: GET /healthz → 200 OK"""
        if request.path == "/healthz":
            return Response(
                status_code=200,
                reason_phrase="OK",
                headers=Headers([("Content-Type", "text/plain")]),
                body=b"ok",
            )
        # Для всех остальных путей — обычный WebSocket upgrade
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
        print(f"[SERVER] WebSocket listening on 0.0.0.0:{PORT}", flush=True)

        try:
            from server.keep_alive import ping
            asyncio.create_task(ping())
        except ImportError:
            print("[SERVER] keep_alive не найден, пропускаем", flush=True)

        async with serve(
            self.handler,
            "0.0.0.0",
            PORT,
            process_request=self.process_request,
        ):
            await asyncio.Future()


if __name__ == "__main__":
    server = WebSocketGameServer()
    try:
        asyncio.run(server.run())
    except KeyboardInterrupt:
        print("\n[SERVER] Остановка...", flush=True)
