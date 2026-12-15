"""engine/kinds.py — перечисления: команда техники и тип цели для снарядов."""
from enum import Enum, auto

class Team(Enum):
    RED = 1
    BLUE = 2
    # Прежние имена: псевдонимы тех же значений (Team.PLAYER is Team.BLUE).
    # Удалить на этапе 8, когда в проекте не останется их использований.
    PLAYER = 1
    BOTS = 2

PLAYER_TEAM = Team.RED       # сторона игрока и его союзников
ENEMY_TEAM = Team.BLUE

class VehicleKind(Enum):
    MBT = auto()
    TD = auto()
    SPG = auto()

class AmmoKind(Enum):
    AP = auto()      # бронебойный (ББ)
    HEAT = auto()    # кумулятивный (КС)
    HESH = auto()  # фугас с пластичным ВВ (оглушение)
    HE = auto()      # фугасный (ФГ)

class TargetType(Enum):
    """Что именно задел снаряд. Нужен уведомлениям и сводке, чтобы не проверять isinstance."""
    VEHICLE = auto()
    WALL = auto()
    TERRAIN = auto()