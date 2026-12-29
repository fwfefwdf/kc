# client/network_client.py
# ============================================================
# CS-Python — WebSocket-клиент
# Автоматически выбирает ws:// (локально) или wss:// (Render)
# Автоматически переподключается при обрыве (Render рвёт через 5 мин)
# ============================================================

import json
import sys
import os
import time
import threading

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import websocket  # websocket-client
import config


class NetworkClient:
    """WebSocket-клиент: фоновый поток принимает сообщения, основной отправляет ввод"""

    def __init__(self, host: str, port: int, on_message):
        """
        host: адрес сервера.
              - локально: "127.0.0.1" или IP
              - Render: "xxx.onrender.com" или "https://xxx.onrender.com"
        port: порт (для Render игнорируется, используется 443)
        on_message: функция-обработчик сообщений
        """
        self.host = host
        self.port = port
        self.on_message = on_message
        self.ws = None
        self.running = False
        self.connected = False
        self.player_id = None
        self._recv_thread = None
        self._reconnect_delay = 2.0

    def _build_url(self) -> str:
        """Определить схему и URL"""
        host = self.host.strip()

        # Если передали полный URL (https://... или wss://...)
        if host.startswith("https://"):
            return "wss://" + host[len("https://"):]
        if host.startswith("http://"):
            return "ws://" + host[len("http://"):]
        if host.startswith("wss://") or host.startswith("ws://"):
            return host

        # Локальный адрес → ws://host:port
        if host in ("127.0.0.1", "localhost"):
            return f"ws://{host}:{self.port}"

        # Внешний хост (Render) → wss://host (порт 443)
        return f"wss://{host}"

    def connect(self) -> bool:
        """Подключиться к серверу. Возвращает True при успехе."""
        url = self._build_url()
        print(f"[CLIENT] Подключение к {url} ...")

        try:
            self.ws = websocket.create_connection(
                url,
                timeout=15,          # Render может просыпаться 30–60 сек, но 15 хватит для handshake
                enable_multithread=True,
            )
            self.running = True
            self.connected = True
            self._reconnect_delay = 2.0
            print(f"[CLIENT] Подключено к {url}")

            self._recv_thread = threading.Thread(
                target=self._recv_loop, daemon=True
            )
            self._recv_thread.start()
            return True

        except Exception as e:
            print(f"[CLIENT] Ошибка подключения: {e}")
            return False

    def _recv_loop(self):
        """Читает сообщения, при обрыве пытается переподключиться"""
        while self.running:
            try:
                while self.running and self.ws:
                    raw = self.ws.recv()
                    if not raw:
                        break
                    line = raw.strip()
                    if not line:
                        continue
                    try:
                        msg = json.loads(line)
                    except json.JSONDecodeError:
                        continue

                    if msg.get("type") == "welcome":
                        self.player_id = msg.get("id")
                        print(f"[CLIENT] Назначен player_id={self.player_id}")

                    self.on_message(msg)

            except Exception as e:
                print(f"[CLIENT] Соединение потеряно: {e}")

            self.connected = False

            if not self.running:
                break

            # Автоматическое переподключение
            print(f"[CLIENT] Переподключение через {self._reconnect_delay} сек...")
            time.sleep(self._reconnect_delay)
            self._reconnect_delay = min(self._reconnect_delay * 2, 30.0)

            url = self._build_url()
            try:
                self.ws = websocket.create_connection(
                    url, timeout=15, enable_multithread=True
                )
                self.connected = True
                self._reconnect_delay = 2.0
                print(f"[CLIENT] Переподключено к {url}")
            except Exception as e:
                print(f"[CLIENT] Переподключение не удалось: {e}")

    def send(self, msg: dict):
        """Отправить одно JSON-сообщение"""
        if not self.ws or not self.connected:
            return
        try:
            self.ws.send(json.dumps(msg))
        except Exception:
            self.connected = False

    def send_input(self, dx: float, dy: float, dt: float):
        self.send({"type": "input", "dx": dx, "dy": dy, "dt": dt})

    def send_shoot(self, target_id: int):
        self.send({"type": "shoot", "target_id": target_id})

    def send_switch_weapon(self, weapon: str):
        self.send({"type": "switch_weapon", "weapon": weapon})

    def disconnect(self):
        self.running = False
        self.connected = False
        if self.ws:
            try:
                self.ws.close()
            except Exception:
                pass
