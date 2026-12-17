"""ai/team/roles.py — роли в строю и их настройки."""
from dataclasses import dataclass
from enum import Enum, auto

class Role(Enum):
    ANCHOR = auto()      # таран фронта
    LINE = auto()        # линия
    FLANKER = auto()     # фланговый
    SUPPORT = auto()     # поддержка из тыла
    ARTILLERY = auto()

@dataclass(frozen=True)
class RoleProfile:
    keep_k: float            # ближе этой доли желаемой дистанции сам не подъезжает
    range_k: float = 0.0     # >0: останавливается, как только достаёт (доля дальности)

ROLE_PROFILES = {
    Role.ANCHOR: RoleProfile(0.8),
    Role.LINE: RoleProfile(0.9),
    Role.FLANKER: RoleProfile(0.8),
    Role.SUPPORT: RoleProfile(1.0, 0.8),
    Role.ARTILLERY: RoleProfile(1.0),
}