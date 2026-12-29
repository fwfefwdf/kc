# server/server.py
# ============================================================
# CS-Python — TCP 服务器入口
# 职责：监听端口、接受连接、把玩家交给 Room 管理
# ============================================================

import socket
import threading
import sys
import os

# 允许从项目根目录导入 config
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config
from server.room import Room


class GameServer:
    """TCP 服务器：只负责接受连接，游戏逻辑全部委托给 Room"""

    def __init__(self, host: str, port: int):
        self.host = host
        self.port = port
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.room = Room()  # 唯一房间，2 人上限

    def start(self):
        self.sock.bind((self.host, self.port))
        self.sock.listen(config.MAX_PLAYERS)
        print(f"[SERVER] Listening on {self.host}:{self.port}")
        print(f"[SERVER] Max players: {config.MAX_PLAYERS}")

        while True:
            conn, addr = self.sock.accept()
            print(f"[SERVER] Connection from {addr}")

            if self.room.is_full():
                print(f"[SERVER] Room full, rejecting {addr}")
                conn.sendall(b'{"type":"error","msg":"room_full"}\n')
                conn.close()
                continue

            # 把新连接交给 Room，由 Room 分配玩家 ID 并启动收发线程
            self.room.add_player(conn, addr)

    def stop(self):
        self.sock.close()


if __name__ == "__main__":
    server = GameServer(config.HOST, config.PORT)
    try:
        server.start()
    except KeyboardInterrupt:
        print("\n[SERVER] Shutting down...")
        server.stop()
