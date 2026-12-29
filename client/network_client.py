# client/network_client.py
# ============================================================
# CS-Python — TCP 客户端
# 职责：连接服务器、发送 JSON 行、接收状态并回调
# ============================================================

import socket
import threading
import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config


class NetworkClient:
    """TCP 客户端：后台线程收消息，主线程发送输入"""

    def __init__(self, host: str, port: int, on_message):
        """
        host: 服务器地址（局域网用服务器 IP，本机用 127.0.0.1）
        port: 端口，来自 config.PORT
        on_message: 收到消息时的回调函数，签名为 (msg: dict) -> None
        """
        self.host = host
        self.port = port
        self.on_message = on_message
        self.sock = None
        self.running = False
        self.player_id = None
        self._recv_thread = None

    def connect(self) -> bool:
        """连接服务器，成功返回 True"""
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.connect((self.host, self.port))
            self.running = True

            # 启动接收线程
            self._recv_thread = threading.Thread(
                target=self._recv_loop, daemon=True
            )
            self._recv_thread.start()
            print(f"[CLIENT] Connected to {self.host}:{self.port}")
            return True

        except (ConnectionRefusedError, socket.timeout, OSError) as e:
            print(f"[CLIENT] Connection failed: {e}")
            return False

    def _recv_loop(self):
        """按行读取 JSON，调用回调"""
        try:
            with self.sock.makefile("r", encoding="utf-8") as reader:
                for line in reader:
                    if not self.running:
                        break
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        msg = json.loads(line)
                    except json.JSONDecodeError:
                        continue

                    # 记录服务器分配的 player_id
                    if msg.get("type") == "welcome":
                        self.player_id = msg.get("id")
                        print(f"[CLIENT] Assigned player_id={self.player_id}")

                    # 交给外部回调处理（game.py 会更新场景）
                    self.on_message(msg)

        except (ConnectionResetError, OSError):
            pass
        finally:
            self.running = False
            print("[CLIENT] Disconnected")

    def send(self, msg: dict):
        """发送一条 JSON 消息（带换行符）"""
        if not self.sock or not self.running:
            return
        try:
            data = (json.dumps(msg) + "\n").encode("utf-8")
            self.sock.sendall(data)
        except OSError:
            self.running = False

    def send_input(self, dx: float, dy: float, dt: float):
        """发送移动输入"""
        self.send({"type": "input", "dx": dx, "dy": dy, "dt": dt})

    def send_shoot(self, target_id: int):
        """发送射击意图（只报告目标，伤害由服务端计算）"""
        self.send({"type": "shoot", "target_id": target_id})

    def send_switch_weapon(self, weapon: str):
        """发送切换武器"""
        self.send({"type": "switch_weapon", "weapon": weapon})

    def disconnect(self):
        """主动断开连接"""
        self.running = False
        if self.sock:
            try:
                self.sock.close()
            except OSError:
                pass
