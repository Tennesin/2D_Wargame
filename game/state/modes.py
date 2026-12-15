"""game/state/modes.py — режимы игры: ключи и параметры, общие для меню, сессии и партии."""
from engine import Param

MODE_SURVIVAL = "survival"
MODE_TEAM = "team"
MODE_KEYS = (MODE_SURVIVAL, MODE_TEAM)

# Танков в каждой команде командного боя (в команде игрока считается и сам игрок)
TEAM_SIZE = Param("Танков в команде", "", 2, 7, 4, 1)