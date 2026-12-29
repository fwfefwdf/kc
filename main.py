# main.py
# ============================================================
# CS-Python — единая точка входа
# Запуск сервера:  python main.py server
# Запуск клиента:  python main.py client [host]
# ============================================================

import sys
import os

# Корень проекта в sys.path, чтобы работали импорты config, server, client
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config


def run_server():
    """Запустить TCP-сервер"""
    from server.server import GameServer
    server = GameServer(config.HOST, config.PORT)
    try:
        server.start()
    except KeyboardInterrupt:
        print("\n[SERVER] Остановка...")
        server.stop()


def run_client(host: str = "127.0.0.1"):
    """Запустить клиент с Ursina"""
    from client.game import Game
    game = Game(host, config.PORT)
    game.start()


def main():
    if len(sys.argv) < 2:
        print("Использование:")
        print("  python main.py server          — запустить сервер")
        print("  python main.py client [host]   — запустить клиент")
        print("    host по умолчанию: 127.0.0.1")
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
