# server/room.py
# ============================================================
# CS-Python — комната на 2 игроков (async WebSocket)
# ============================================================

import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config


class PlayerState:
    """Состояние одного игрока на сервере"""

    def __init__(self, player_id: int, websocket, addr):
        self.id = player_id
        self.websocket = websocket
        self.addr = addr
        self.x = 0.0
        self.y = 0.0
        self.z = 0.0
        self.health = config.PLAYER_MAX_HEALTH
        self.weapon = config.WEAPON_AK47
        self.kills = 0
        self.alive = True

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "x": self.x,
            "y": self.y,
            "z": self.z,
            "health": self.health,
            "weapon": self.weapon,
            "kills": self.kills,
            "alive": self.alive,
        }


class Room:
    """Единственная комната (2 игрока), сервер авторитетен"""

    def __init__(self):
        self.players: dict[int, PlayerState] = {}
        self.next_id = 1

    def is_full(self) -> bool:
        return len(self.players) >= config.MAX_PLAYERS

    async def add_player_ws(self, websocket, addr):
        pid = self.next_id
        self.next_id += 1
        player = PlayerState(pid, websocket, addr)
        self.players[pid] = player

        print(f"[ROOM] Игрок {pid} подключился ({addr})", flush=True)

        await self._send_to(pid, {"type": "welcome", "id": pid})
        await self._broadcast({"type": "player_joined", "id": pid}, exclude=pid)

        await self._recv_loop(pid)

    async def _recv_loop(self, pid: int):
        player = self.players.get(pid)
        if not player:
            return

        try:
            async for message in player.websocket:
                message = message.strip()
                if not message:
                    continue
                try:
                    msg = json.loads(message)
                except json.JSONDecodeError:
                    continue
                await self._handle_message(pid, msg)
        except Exception as e:
            print(f"[ROOM] Ошибка чтения у игрока {pid}: {e}", flush=True)
        finally:
            await self._remove_player(pid)

    async def _handle_message(self, pid: int, msg: dict):
        mtype = msg.get("type")
        if mtype == "input":
            await self._handle_input(pid, msg)
        elif mtype == "shoot":
            await self._handle_shoot(pid, msg)
        elif mtype == "switch_weapon":
            await self._handle_switch_weapon(pid, msg)

    async def _handle_input(self, pid: int, msg: dict):
        player = self.players.get(pid)
        if not player or not player.alive:
            return

        dx = msg.get("dx", 0)
        dy = msg.get("dy", 0)
        speed = config.PLAYER_SPEED * msg.get("dt", 0.016)

        player.x = max(-50, min(50, player.x + dx * speed))
        player.y = max(-50, min(50, player.y + dy * speed))

        # Рассылаем состояние всем, чтобы второй игрок видел движение
        await self._broadcast_state()

    async def _handle_shoot(self, pid: int, msg: dict):
        shooter = self.players.get(pid)
        if not shooter or not shooter.alive:
            return

        target_id = msg.get("target_id")
        target = self.players.get(target_id)
        if not target or not target.alive:
            return

        stats = config.WEAPON_STATS.get(shooter.weapon)
        if not stats:
            return

        target.health -= stats["damage"]
        if target.health <= 0:
            target.health = 0
            target.alive = False
            shooter.kills += 1
            await self._broadcast({
                "type": "player_died",
                "killer": pid,
                "victim": target_id,
            })
            if shooter.kills >= config.WIN_KILLS:
                await self._broadcast({"type": "game_over", "winner": pid})

        await self._broadcast_state()

    async def _handle_switch_weapon(self, pid: int, msg: dict):
        player = self.players.get(pid)
        if not player:
            return
        weapon = msg.get("weapon")
        if weapon in config.WEAPON_STATS:
            player.weapon = weapon
            await self._broadcast_state()

    async def _broadcast_state(self):
        state = {
            "type": "state",
            "players": [p.to_dict() for p in self.players.values()],
        }
        await self._broadcast(state)

    async def _remove_player(self, pid: int):
        if pid in self.players:
            del self.players[pid]
            print(f"[ROOM] Игрок {pid} отключился", flush=True)
            await self._broadcast({"type": "player_left", "id": pid})

    async def _send_to(self, pid: int, msg: dict):
        player = self.players.get(pid)
        if not player:
            return
        try:
            await player.websocket.send(json.dumps(msg))
        except Exception:
            pass

    async def _broadcast(self, msg: dict, exclude: int = None):
        data = json.dumps(msg)
        for pid, player in list(self.players.items()):
            if pid == exclude:
                continue
            try:
                await player.websocket.send(data)
            except Exception:
                pass
