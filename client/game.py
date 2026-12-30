# client/game.py
# ============================================================
# CS-Python — клиентская часть (Ursina)
# ============================================================

import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ursina import *
from ursina.prefabs.first_person_controller import FirstPersonController
from ursina.shaders import lit_with_shadows_shader

import config
from client.network_client import NetworkClient


class Game:
    """Клиентская игра: сцена Ursina + сеть"""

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
        self._last_shoot_time = 0.0

    def start(self):
        app = Ursina()
        window.title = "CS-Python"

        if not self.net.connect():
            print("[GAME] Не удалось подключиться к серверу")
            sys.exit(1)

        self._create_player()
        self._load_map()
        self._setup_lighting()
        self._register_update()

        app.run()

    # ------------------------------------------------------------
    # Создание игрока и оружия
    # ------------------------------------------------------------
    def _create_player(self):
        self.player = FirstPersonController(
            speed=config.PLAYER_SPEED,
            collider="capsule",
        )
        self.player.position = (0, 2, 0)

        # Оружие от первого лица (AK-47 по умолчанию)
        self.weapon_entity = Entity(
            parent=camera,
            model=config.MODEL_WEAPON_AK47,
            position=(0.5, -0.3, 0.8),
            scale=(0.3, 0.3, 0.3),
            color=color.rgb(80, 60, 40),
        )

    # ------------------------------------------------------------
    # Загрузка карты с тенями
    # ------------------------------------------------------------
    def _load_map(self):
        map_path = config.MODEL_MAP
        if os.path.exists(map_path):
            Entity(
                model=map_path,
                collider="mesh",
                color=color.gray,
                shader=lit_with_shadows_shader,
            )
            print(f"[GAME] Карта загружена: {map_path}")
        else:
            Entity(
                model="plane",
                scale=(100, 1, 100),
                color=color.gray,
                collider="box",
                shader=lit_with_shadows_shader,
            )
            print(f"[GAME] Карта не найдена ({map_path}), используется заглушка")

    def _setup_lighting(self):
        # Направленный свет с тенями
        light = DirectionalLight(shadows=True)
        light.look_at(Vec3(1, -1, 1))
        # Немного окружающего света, чтобы тени не были полностью чёрными
        AmbientLight(color=color.rgba(120, 120, 120, 255))

    # ------------------------------------------------------------
    # Регистрация update/input
    # ------------------------------------------------------------
    def _register_update(self):
        global update
        update = self.update
        global input
        input = self.input

    # ------------------------------------------------------------
    # Каждый кадр
    # ------------------------------------------------------------
    def update(self):
        if not self.alive:
            return

        # Ограничение падения (не проваливаемся)
        if self.player and not self.player.grounded:
            # Просто страховка, чтобы вертикальная скорость не была бесконечной
            if self.player.velocity_y < -20:
                self.player.velocity_y = -20

        # Спринт по Shift
        if held_keys["left shift"]:
            self.player.speed = config.PLAYER_SPEED * 1.6
        else:
            self.player.speed = config.PLAYER_SPEED

        # Отправка ввода (20 Hz)
        now = time.time()
        if now - self._last_input_send >= self._input_interval:
            dt = now - self._last_input_send if self._last_input_send else 0.016
            dx = held_keys["d"] - held_keys["a"]
            dy = held_keys["w"] - held_keys["s"]
            if dx or dy:
                self.net.send_input(dx, dy, dt)
            self._last_input_send = now

    # ------------------------------------------------------------
    # Ввод
    # ------------------------------------------------------------
    def input(self, key):
        if not self.alive:
            return

        if key == "left mouse down":
            # Ограничение по скорострельности
            now = time.time()
            stats = config.WEAPON_STATS.get(self.current_weapon)
            fire_rate = stats["fire_rate"] if stats else 0.1
            if now - self._last_shoot_time < fire_rate:
                return
            self._last_shoot_time = now

            if self.current_weapon == config.WEAPON_KNIFE:
                self._knife_attack()
            else:
                self._try_shoot()

        if key == "1":
            self._switch_weapon(config.WEAPON_KNIFE, config.MODEL_WEAPON_KNIFE, color.rgb(160, 160, 160))
        if key == "2":
            self._switch_weapon(config.WEAPON_AK47, config.MODEL_WEAPON_AK47, color.rgb(80, 60, 40))

    def _switch_weapon(self, weapon_id: str, model_path: str, weapon_color):
        self.current_weapon = weapon_id
        self.net.send_switch_weapon(weapon_id)
        if self.weapon_entity and os.path.exists(model_path):
            self.weapon_entity.model = model_path
            self.weapon_entity.color = weapon_color

    # ------------------------------------------------------------
    # Стрельба и удар ножом
    # ------------------------------------------------------------
    def _try_shoot(self):
        if not self.player:
            return

        origin = camera.world_position
        direction = camera.forward
        hit = raycast(origin, direction, distance=100, ignore=(self.player,))

        # Анимация выстрела (отдача)
        base_pos = (0.5, -0.3, 0.8)
        self.weapon_entity.animate_position(
            (0.5, -0.22, 0.72), duration=0.04
        )
        self.weapon_entity.animate_position(
            base_pos, duration=0.04, delay=0.04
        )

        if hit.hit and hit.entity:
            for pid, entity in self.remote_players.items():
                if hit.entity == entity or entity in hit.entity.children:
                    self.net.send_shoot(pid)
                    return

    def _knife_attack(self):
        if not self.weapon_entity:
            return

        # Анимация удара ножом: выпад вперёд
        base_pos = (0.5, -0.3, 0.8)
        self.weapon_entity.animate_position(
            (0.5, -0.3, 1.1), duration=0.08
        )
        self.weapon_entity.animate_position(
            base_pos, duration=0.08, delay=0.08
        )

        # Реикаст вблизи (нож)
        origin = camera.world_position
        direction = camera.forward
        hit = raycast(origin, direction, distance=3, ignore=(self.player,))
        if hit.hit and hit.entity:
            for pid, entity in self.remote_players.items():
                if hit.entity == entity or entity in hit.entity.children:
                    self.net.send_shoot(pid)
                    return

    # ------------------------------------------------------------
    # Сетевые сообщения
    # ------------------------------------------------------------
    def on_network_message(self, msg: dict):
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
        if pid in self.remote_players:
            return
        entity = Entity(
            model=config.MODEL_SOLDIER,
            scale=(1, 1, 1),
            collider="box",
            shader=lit_with_shadows_shader,
        )
        self.remote_players[pid] = entity
        print(f"[GAME] Удалённый игрок {pid} создан")

    def _remove_remote_player(self, pid: int):
        entity = self.remote_players.pop(pid, None)
        if entity:
            destroy(entity)
            print(f"[GAME] Удалённый игрок {pid} удалён")

    def _apply_state(self, players: list):
        for p in players:
            pid = p.get("id")
            if pid == self.player_id:
                self.health = p.get("health", self.health)
                self.kills = p.get("kills", self.kills)
                self.alive = p.get("alive", True)
            else:
                entity = self.remote_players.get(pid)
                if entity:
                    entity.position = (
                        p.get("x", 0),
                        p.get("y", 0) + 1,
                        p.get("z", 0),
                    )

    def _respawn(self):
        self.alive = True
        self.health = config.PLAYER_MAX_HEALTH
        if self.player:
            self.player.position = (0, 2, 0)
        print("[GAME] Респавн")


if __name__ == "__main__":
    host = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
    game = Game(host, config.PORT)
    game.start()
