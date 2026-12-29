# config.py
# ============================================================
# CS-Python — 全局配置
# 所有模块都从这里导入常量，禁止硬编码
# ============================================================

# ---------- 网络 ----------
HOST = "0.0.0.0"          # 服务器监听地址
PORT = 8888               # TCP 端口（参考 Ursina-TCP-Deathmatch 的默认端口）[citation:5]
BUFFER_SIZE = 4096        # socket 接收缓冲区
MAX_PLAYERS = 2           # 你的需求：仅 2 人

# ---------- 玩家 ----------
PLAYER_SPEED = 5.0        # 移动速度
PLAYER_HEIGHT = 1.8       # 碰撞体高度
PLAYER_RADIUS = 0.4       # 碰撞体半径
PLAYER_MAX_HEALTH = 100   # 最大生命值
RESPAWN_DELAY = 3.0       # 死亡后重生延迟（秒）

# ---------- 武器 ----------
WEAPON_PISTOL = "pistol"
WEAPON_AK47 = "ak47"

WEAPON_STATS = {
    WEAPON_PISTOL: {
        "damage": 25,
        "fire_rate": 0.3,      # 射击间隔（秒）
        "magazine": 12,
        "reload_time": 1.5,
        "range": 50.0,
    },
    WEAPON_AK47: {
        "damage": 35,
        "fire_rate": 0.1,
        "magazine": 30,
        "reload_time": 2.5,
        "range": 100.0,
    },
}

# ---------- 3D 模型路径（占位，模型文件后续你手动放入）----------
MODEL_MAP = "models/map/dust2.glb"
MODEL_CHARACTER_UKRAINIAN = "models/characters/ukrainian.glb"
MODEL_CHARACTER_RUSSIAN = "models/characters/russian.glb"
MODEL_WEAPON_PISTOL = "models/weapons/pistol.glb"
MODEL_WEAPON_AK47 = "models/weapons/ak47.glb"

# ---------- 游戏规则 ----------
WIN_KILLS = 10            # 先达到 10 杀获胜（可调）
