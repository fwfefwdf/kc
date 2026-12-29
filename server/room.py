# server/room.py
# ============================================================
# CS-Python — 房间逻辑（2 人上限）
# 职责：分配玩家 ID、收发 JSON、广播状态、处理伤害/胜利
# ============================================================

import socket
import threading
import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config


class PlayerState:
    """单个玩家的服务端状态"""
    def __init__(self, player_id: int, conn: socket.socket, addr):
        self.id = player_id
        self.conn = conn
        self.addr = addr
        self.x = 0.0
        self.y = 0.0
        self.z = 0.0
        self.health = config.PLAYER_MAX_HEALTH
        self.weapon = config.WEAPON_PISTOL
        self.kills = 0
        self.alive = True

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "x": self.x, "y": self.y, "z": self.z,
            "health": self.health,
            "weapon": self.weapon,
            "kills": self.kills,
            "alive": self.alive,
        }


class Room:
    """唯一房间：最多 2 个玩家，服务端权威"""

    def __init__(self):
        self.players: dict[int, PlayerState] = {}  # 用 dict 而非 list，避免索引越界[citation:20]
        self.lock = threading.Lock()
        self.next_id = 1
        self.running = True

    def is_full(self) -> bool:
        with self.lock:
            return len(self.players) >= config.MAX_PLAYERS

    def add_player(self, conn: socket.socket, addr):
        with self.lock:
            pid = self.next_id
            self.next_id += 1
            player = PlayerState(pid, conn, addr)
            self.players[pid] = player

        print(f"[ROOM] Player {pid} joined from {addr}")

        # 通知该玩家其 ID
        self._send_to(pid, {"type": "welcome", "id": pid})

        # 通知已有玩家有新玩家加入
        self._broadcast({"type": "player_joined", "id": pid}, exclude=pid)

        # 启动该玩家的接收线程
        t = threading.Thread(target=self._recv_loop, args=(pid,), daemon=True)
        t.start()

    def _recv_loop(self, pid: int):
        """按行读取 JSON 消息，处理粘包/拆包[citation:25]"""
        player = self.players.get(pid)
        if not player:
            return

        # makefile 包装 socket，按行读取自动处理消息边界
        with player.conn.makefile("r", encoding="utf-8") as reader:
            try:
                for line in reader:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        msg = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    self._handle_message(pid, msg)
            except (ConnectionResetError, OSError):
                pass
            finally:
                self._remove_player(pid)

    def _handle_message(self, pid: int, msg: dict):
        """处理客户端发来的消息"""
        mtype = msg.get("type")

        if mtype == "input":
            # 客户端只发输入意图，服务端计算位置
            self._handle_input(pid, msg)
        elif mtype == "shoot":
            self._handle_shoot(pid, msg)
        elif mtype == "switch_weapon":
            self._handle_switch_weapon(pid, msg)

    def _handle_input(self, pid: int, msg: dict):
        """移动：服务端验证边界，更新位置"""
        player = self.players.get(pid)
        if not player or not player.alive:
            return

        dx = msg.get("dx", 0)
        dy = msg.get("dy", 0)
        speed = config.PLAYER_SPEED * msg.get("dt", 0.016)

        # 服务端限制移动范围（简单边界，后续可替换为地图碰撞）
        new_x = max(-50, min(50, player.x + dx * speed))
        new_y = max(-50, min(50, player.y + dy * speed))

        with self.lock:
            player.x = new_x
            player.y = new_y

    def _handle_shoot(self, pid: int, msg: dict):
        """射击：服务端计算伤害，不信任客户端报告的命中"""
        shooter = self.players.get(pid)
        if not shooter or not shooter.alive:
            return

        target_id = msg.get("target_id")
        if target_id is None:
            return

        target = self.players.get(target_id)
        if not target or not target.alive:
            return

        weapon_stats = config.WEAPON_STATS.get(shooter.weapon)
        if not weapon_stats:
            return

        damage = weapon_stats["damage"]

        with self.lock:
            target.health -= damage
            if target.health <= 0:
                target.health = 0
                target.alive = False
                shooter.kills += 1
                self._broadcast({
                    "type": "player_died",
                    "killer": pid,
                    "victim": target_id,
                })
                if shooter.kills >= config.WIN_KILLS:
                    self._broadcast({"type": "game_over", "winner": pid})

    def _handle_switch_weapon(self, pid: int, msg: dict):
        player = self.players.get(pid)
        if not player:
            return
        weapon = msg.get("weapon")
        if weapon in config.WEAPON_STATS:
            with self.lock:
                player.weapon = weapon

    def _remove_player(self, pid: int):
        """玩家断开：字典安全删除，广播离开"""
        with self.lock:
            if pid in self.players:
                del self.players[pid]
        print(f"[ROOM] Player {pid} left")
        self._broadcast({"type": "player_left", "id": pid})

    def _send_to(self, pid: int, msg: dict):
        """向单个玩家发送 JSON 行"""
        player = self.players.get(pid)
        if not player:
            return
        try:
            data = json.dumps(msg) + "\n"
            player.conn.sendall(data.encode("utf-8"))
        except OSError:
            pass

    def _broadcast(self, msg: dict, exclude: int = None):
        """向所有玩家广播（可排除某个 ID）"""
        data = (json.dumps(msg) + "\n").encode("utf-8")
        with self.lock:
            targets = list(self.players.items())
        for pid, player in targets:
            if pid == exclude:
                continue
            try:
                player.conn.sendall(data)
            except OSError:
                pass

    def broadcast_state(self):
        """定期广播完整状态快照（供主循环调用）"""
        with self.lock:
            state = {
                "type": "state",
                "players": [p.to_dict() for p in self.players.values()],
            }
        self._broadcast(state)
