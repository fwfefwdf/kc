# main.py
# ============================================================
# CS-Python — единая точка входа
# Сервер:  python main.py server
# Клиент:  python main.py client [host]
#   локально:  python main.py client
#   Render:    python main.py client xxx.onrender.com
# ============================================================

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config


def run_server():
    """Запустить WebSocket-сервер (локально или на Render)"""
    from server.server import WebSocketGameServer
    import asyncio

    server = WebSocketGameServer()
    try:
        asyncio.run(server.run())
    except KeyboardInterrupt:
        print("\n[SERVER] Остановка...")


def run_client(host: str = "127.0.0.1"):
    """Запустить клиент Ursina"""
    from client.game import Game
    game = Game(host, config.PORT)
    game.start()


def main():
    if len(sys.argv) < 2:
        print("Использование:")
        print("  python main.py server              — запустить сервер")
        print("  python main.py client [host]       — запустить клиент")
        print("    локально:  python main.py client")
        print("    Render:    python main.py client xxx.onrender.com")
        sys.exit(1)

    mode = sys.argv[1].lower()

    if mode == "server":
        run_server()
    elif mode == "client":
        host = sys.argv[2] if len(sys.argv) > 2 else "127.0.0.1"
        run_client(host)
    else:
        print(f"Неизвестный режим: {mode}")
        print("Допустимо: server | client")
        sys.exit(1)


if __name__ == "__main__":
    main()
