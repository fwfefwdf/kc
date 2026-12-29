# server/server.py
# ============================================================
# CS-Python — WebSocket-сервер для Render
# Слушает $PORT (Render подставляет автоматически), отвечает на /healthz
# ============================================================

import asyncio
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import websockets
import config
from server.room import Room


# Render задаёт PORT через переменную окружения; локально — config.PORT
PORT = int(os.environ.get("PORT", config.PORT))


class WebSocketGameServer:
    """WebSocket-обёртка вокруг Room: транспорт заменён, логика та же"""

    def __init__(self):
        self.room = Room()

    async def handle_healthz(self, path, request_headers):
        """HTTP health check для Render: GET /healthz → 200 OK"""
        if path == "/healthz":
            return (
                200,
                [("Content-Type", "text/plain")],
                b"ok",
            )
        # всё остальное — WebSocket upgrade
        return None

    async def handler(self, websocket):
        """Одно WebSocket-соединение = один игрок"""
        addr = websocket.remote_address

        if self.room.is_full():
            await websocket.send(json.dumps({"type": "error", "msg": "room_full"}) + "\n")
            await websocket.close()
            return

        # Room.add_player 之前接受 socket，现在接受 WebSocket 对象
        # 但 room.py 用的是 conn.makefile / conn.sendall — нужно адаптировать
        # 简单做法：在 room 里用 websocket.send / async for 代替
        # 这里先交给 Room 的异步方法（见下面 room.py 的改动）
        await self.room.add_player_ws(websocket, addr)

    async def run(self):
        print(f"[SERVER] WebSocket listening on 0.0.0.0:{PORT}")
        async with websockets.serve(
            self.handler,
            "0.0.0.0",
            PORT,
            process_request=self.handle_healthz,
        ):
            await asyncio.Future()  # 永远运行


if __name__ == "__main__":
    server = WebSocketGameServer()
    try:
        asyncio.run(server.run())
    except KeyboardInterrupt:
        print("\n[SERVER] Остановка...")
