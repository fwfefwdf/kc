# client/game.py
# ============================================================
# CS-Python — 客户端游戏循环
# 职责：初始化 Ursina、加载地图、创建玩家、连接网络、更新每帧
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
    """客户端游戏主类：管理 Ursina 场景和网络状态"""

    def __init__(self, server_host: str, server_port: int):
        self.server_host = server_host
        self.server_port = server_port

        # 网络客户端（回调指向自己处理消息的方法）
        self.net = NetworkClient(server_host, server_port, self.on_network_message)

        # 本地玩家
        self.player = None
        self.player_id = None

        # 远程玩家：id -> Entity
        self.remote_players = {}

        # 本地状态（由网络消息更新）
        self.health = config.PLAYER_MAX_HEALTH
        self.kills = 0
        self.alive = True

        # 上次发送输入的时间（限流）
        self._last_input_send = 0.0
        self._input_interval = 0.05  # 20Hz 发送输入

    def start(self):
        """启动 Ursina 窗口并连接服务器"""
        app = Ursina()
        window.title = "CS-Python"

        # 先连接网络，失败则退出
        if not self.net.connect():
            print("[GAME] 无法连接服务器，退出")
            sys.exit(1)

        # 创建本地玩家（第一人称控制器）
        self._create_player()

        # 加载地图（暂时空文件夹，模型后续放入）
        self._load_map()

        # 注册每帧更新
        self._register_update()

        app.run()

    def _create_player(self):
        """创建第一人称玩家控制器"""
        # FirstPersonController 自带鼠标视角、WASD 移动、跳跃[citation:1]
        self.player = FirstPersonController(
            speed=config.PLAYER_SPEED,
            collider="capsule",  # capsule 碰撞体减少穿模[citation:13]
        )
        self.player.position = (0, 2, 0)

    def _load_map(self):
        """加载地图模型（models/map/ 目前为空，使用占位地板）"""
        # 占位地板：防止玩家掉出世界
        Entity(
            model="plane",
            scale=(100, 1, 100),
            color=color.gray,
            collider="box",
        )

        # 如果地图模型文件存在，加载它
        map_path = config.MODEL_MAP
        if os.path.exists(map_path):
            Entity(model=map_path, collider="mesh")
            print(f"[GAME] 已加载地图: {map_path}")
        else:
            print(f"[GAME] 地图模型未找到 ({map_path})，使用占位地板")

    def _register_update(self):
        """把 update 注册到 Ursina 的全局 update 函数"""
        # Ursina 每帧调用全局 update()，我们把逻辑挂上去
        global update
        update = self.update

        # 注册输入处理
        global input
        input = self.input

    def update(self):
        """每帧调用：发送本地输入、刷新远程玩家位置"""
        if not self.alive:
            return

        # 限流发送移动输入（20Hz，避免网络过载）
        now = time.time()
        if now - self._last_input_send >= self._input_interval:
            dt = now - self._last_input_send if self._last_input_send else 0.016
            # 从 Ursina 的 held_keys 读取移动方向
            dx = held_keys["d"] - held_keys["a"]
            dy = held_keys["w"] - held_keys["s"]
            if dx or dy:
                self.net.send_input(dx, dy, dt)
            self._last_input_send = now

    def input(self, key):
        """处理本地输入：射击、切换武器"""
        if not self.alive:
            return

        # 左键射击：向服务器报告目标（服务端计算伤害）
        if key == "left mouse down":
            self._try_shoot()

        # 数字键切换武器
        if key == "1":
            self.net.send_switch_weapon(config.WEAPON_PISTOL)
        if key == "2":
            self.net.send_switch_weapon(config.WEAPON_AK47)

    def _try_shoot(self):
        """射线检测：找到准星指向的远程玩家，发送射击意图"""
        if not self.player:
            return

        # 从相机位置沿视线方向发射射线
        origin = camera.world_position
        direction = camera.forward
        hit = raycast(origin, direction, distance=100, ignore=(self.player,))

        if hit.hit and hit.entity:
            # 检查命中的实体是否属于某个远程玩家
            for pid, entity in self.remote_players.items():
                if hit.entity == entity or entity in hit.entity.children:
                    self.net.send_shoot(pid)
                    return

    def on_network_message(self, msg: dict):
        """网络消息回调：更新本地状态、远程玩家"""
        mtype = msg.get("type")

        if mtype == "welcome":
            self.player_id = msg.get("id")
            print(f"[GAME] 我的玩家 ID: {self.player_id}")

        elif mtype == "player_joined":
            pid = msg.get("id")
            if pid != self.player_id:
                self._spawn_remote_player(pid)

        elif mtype == "player_left":
            pid = msg.get("id")
            self._remove_remote_player(pid)

        elif mtype == "state":
            self._apply_state(msg.get("players", []))

        elif mtype == "player_died":
            victim = msg.get("victim")
            if victim == self.player_id:
                self.alive = False
                print("[GAME] 你已阵亡")
                # 3 秒后重生
                invoke(self._respawn, delay=config.RESPAWN_DELAY)

        elif mtype == "game_over":
            winner = msg.get("winner")
            print(f"[GAME] 游戏结束，胜者: {winner}")

    def _spawn_remote_player(self, pid: int):
        """为远程玩家创建可见实体（占位方块，模型后续替换）"""
        if pid in self.remote_players:
            return
        entity = Entity(
            model="cube",
            color=color.red,
            scale=(1, 2, 1),
            collider="box",
        )
        self.remote_players[pid] = entity
        print(f"[GAME] 远程玩家 {pid} 加入")

    def _remove_remote_player(self, pid: int):
        entity = self.remote_players.pop(pid, None)
        if entity:
            destroy(entity)
            print(f"[GAME] 远程玩家 {pid} 离开")

    def _apply_state(self, players: list):
        """应用服务器发来的状态快照"""
        for p in players:
            pid = p.get("id")
            if pid == self.player_id:
                # 更新本地状态
                self.health = p.get("health", self.health)
                self.kills = p.get("kills", self.kills)
                self.alive = p.get("alive", True)
            else:
                # 更新远程玩家位置
                entity = self.remote_players.get(pid)
                if entity:
                    entity.position = (p.get("x", 0), p.get("y", 0) + 1, p.get("z", 0))

    def _respawn(self):
        """重生：重置本地状态"""
        self.alive = True
        self.health = config.PLAYER_MAX_HEALTH
        if self.player:
            self.player.position = (0, 2, 0)
        print("[GAME] 已重生")


# 模块级入口：直接运行 game.py 时启动
if __name__ == "__main__":
    host = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
    game = Game(host, config.PORT)
    game.start()
