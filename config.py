# config.py
# ============================================================
# CS-Python — глобальная конфигурация
# ============================================================

# ---------- Сеть ----------
HOST = "0.0.0.0"
PORT = 8888
BUFFER_SIZE = 4096
MAX_PLAYERS = 2

# ---------- Игрок ----------
PLAYER_SPEED = 5.0
PLAYER_HEIGHT = 1.8
PLAYER_RADIUS = 0.4
PLAYER_MAX_HEALTH = 100
RESPAWN_DELAY = 3.0

# ---------- Оружие ----------
WEAPON_KNIFE = "knife"
WEAPON_AK47 = "ak47"

WEAPON_STATS = {
    WEAPON_KNIFE: {
        "damage": 40,
        "fire_rate": 0.5,
        "magazine": 1,
        "reload_time": 0.0,
        "range": 3.0,
    },
    WEAPON_AK47: {
        "damage": 35,
        "fire_rate": 0.1,
        "magazine": 30,
        "reload_time": 2.5,
        "range": 100.0,
    },
}

# ---------- 3D-модели (реальные файлы) ----------
MODEL_MAP = "models/map/Labyrint-leicht.obj"
MODEL_SOLDIERS = "models/characters/china-vietnam_border_war_soldiers.glb"
MODEL_WEAPON_AK47 = "models/weapons/ak47.glb"
MODEL_WEAPON_KNIFE = "models/weapons/pistol.glb"  # файл называется pistol, но это нож

# ---------- Правила игры ----------
WIN_KILLS = 10
