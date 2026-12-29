# client/game.py
# ============================================================
# CS-Python — игровой цикл клиента
# ============================================================

import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ursina import *
from ursina.prefabs.first_person_controller import FirstPersonController

import config
from client.network_client import NetworkClient


class Game:
    """Клиентская игра: Ursina-сцена + сетевой клиент"""

    def __init__(self, server_host: str, server_port: int):
        self.server_host = server_host
        self.server_port = server_port

        self.net = NetworkClient(server_host, server_port, self.on_network_message)

        self.player = None
        self.player_id = None
        self.weapon_entity = None
        self.current_weapon = config.WEAPON_AK47

        self.remote_players = {}

        self.health = config.PLAYER_MAX_HEALTH
        self.kills = 0
        self.alive = True

        self._last_input_send = 0.0
        self._input_interval = 0.05

    def start(self):
        app = Ursina()
        window.title = "CS-Python"

        if not self.net.connect():
            print("[GAME] Не удалось подключиться к серверу")
            sys.exit(1)

        self._create_player()
        self._load_map()
        self._register_update()

        app.run()

    def _create_player(self):
        """Создать игрока и оружие в руке"""
        self.player = FirstPersonController(
            speed=config.PLAYER_SPEED,
            collider="capsule",
        )
        self.player.position = (0, 2, 0)

        # Оружие от первого лица: крепим к камере
        self.weapon_entity = Entity(
            parent=camera,
            model=config.MODEL_WEAPON_AK47,
            position=(0.5, -0.3, 0.8),
            scale=(0.3, 0.3, 0.3),
            color=color.white,
        )

    def _load_map(self):
        """Загрузить карту, иначе поставить заглушку"""
        map_path = config.MODEL_MAP
        if os.path.exists(map_path):
            Entity(model=map_path, collider="mesh", color=color.gray)
            print(f"[GAME] Карта загружена: {map_path}")
        else:
            Entity(model="plane", scale=(100, 1, 100), color=color.gray, collider="box")
            print(f"[GAME] Карта не найдена ({map_path}), используется заглушка")

    def _register_update(self):
        global update
        update = self.update
        global input
        input = self.input

    def update(self):
        """Каждый кадр: отправка ввода"""
        if not self.alive:
            return

        now = time.time()
        if now - self._last_input_send >= self._input_interval:
            dt = now - self._last_input_send if self._last_input_send else 0.016
            dx = held_keys["d"] - held_keys["a"]
            dy = held_keys["w"] - held_keys["s"]
            if dx or dy:
                self.net.send_input(dx, dy, dt)
            self._last_input_send = now

    def input(self, key):
        """Обработка нажатий"""
        if not self.alive:
            return

        if key == "left mouse down":
            self._try_shoot()

        if key == "1":
            self._switch_weapon(config.WEAPON_KNIFE, config.MODEL_WEAPON_KNIFE)
        if key == "2":
            self._switch_weapon(config.WEAPON_AK47, config.MODEL_WEAPON_AK47)

    def _switch_weapon(self, weapon_id: str, model_path: str):
        """Сменить оружие: логика + визуал"""
        self.current_weapon = weapon_id
        self.net.send_switch_weapon(weapon_id)
        if self.weapon_entity and os.path.exists(model_path):
            self.weapon_entity.model = model_path

    def _try_shoot(self):
        """Рейкаст: найти удалённого игрока под прицелом"""
        if not self.player:
            return
        origin = camera.world_position
        direction = camera.forward
        hit = raycast(origin, direction, distance=100, ignore=(self.player,))
        if hit.hit and hit.entity:
            for pid, entity in self.remote_players.items():
                if hit.entity == entity or entity in hit.entity.children:
                    self.net.send_shoot(pid)
                    return

    def on_network_message(self, msg: dict):
        """Обработка сообщений от сервера"""
        mtype = msg.get("type")

        if mtype == "welcome":
            self.player_id = msg.get("id")
            print(f"[GAME] Мой player_id={self.player_id}")

        elif mtype == "player_joined":
            pid = msg.get("id")
            if pid != self.player_id:
                self._spawn_remote_player(pid)

        elif mtype == "player_left":
            self._remove_remote_player(msg.get("id"))

        elif mtype == "state":
            self._apply_state(msg.get("players", []))

        elif mtype == "player_died":
            if msg.get("victim") == self.player_id:
                self.alive = False
                print("[GAME] Вы убиты")
                invoke(self._respawn, delay=config.RESPAWN_DELAY)

        elif mtype == "game_over":
            print(f"[GAME] Игра окончена, победитель: {msg.get('winner')}")

    def _spawn_remote_player(self, pid: int):
        """Создать удалённого игрока (та же модель, что и у нас)"""
        if pid in self.remote_players:
            return
        entity = Entity(
            model=config.MODEL_SOLDIER,
            scale=(1, 1, 1),
            collider="box",
        )
        self.remote_players[pid] = entity
        print(f"[GAME] Удалённый игрок {pid} создан")

    def _remove_remote_player(self, pid: int):
        entity = self.remote_players.pop(pid, None)
        if entity:
            destroy(entity)
            print(f"[GAME] Удалённый игрок {pid} удалён")

    def _apply_state(self, players: list):
        """Применить состояние от сервера"""
        for p in players:
            pid = p.get("id")
            if pid == self.player_id:
                self.health = p.get("health", self.health)
                self.kills = p.get("kills", self.kills)
                self.alive = p.get("alive", True)
            else:
                entity = self.remote_players.get(pid)
                if entity:
                    entity.position = (p.get("x", 0), p.get("y", 0) + 1, p.get("z", 0))

    def _respawn(self):
        """Респавн"""
        self.alive = True
        self.health = config.PLAYER_MAX_HEALTH
        if self.player:
            self.player.position = (0, 2, 0)
        print("[GAME] Респавн")


if __name__ == "__main__":
    host = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
    game = Game(host, config.PORT)
    game.start()
