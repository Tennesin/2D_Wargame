"""ai/team/roles.py — роли в строю и их настройки."""
from dataclasses import dataclass
from enum import Enum, auto

class Role(Enum):
    ANCHOR = auto()      # таран фронта
    LINE = auto()        # линия
    FLANKER = auto()     # фланговый
    SUPPORT = auto()     # поддержка из тыла
    ARTILLERY = auto()

FRONT_ROLES = (Role.ANCHOR, Role.LINE)        # держат передовую
BACK_ROLES = (Role.SUPPORT, Role.ARTILLERY)   # не выезжают вперёд строя (они же «тыловые» цели)

@dataclass(frozen=True)
class RoleProfile:
    keep_k: float                  # ближе этой доли желаемой дистанции сам не подъезжает
    range_k: float = 0.0           # >0: останавливается, как только достаёт (доля дальности)
    dist_k: float = 1.0            # вес дистанции при выборе цели (меньше: дальние цели не так страшны)
    finish_m: float = 8.0          # бонус за раненую цель, условные метры
    threat_m: float = 8.0          # бонус за опасную цель
    rear_bonus_m: float = 0.0      # бонус за цели из тыла (поддержка, САУ)
    pierce_best: bool = False      # пробитие оценивать по лучшей грани, а не по текущему ракурсу

ROLE_PROFILES = {
    Role.ANCHOR: RoleProfile(0.8, threat_m=10.0),
    Role.LINE: RoleProfile(0.9),
    Role.FLANKER: RoleProfile(0.8, dist_k=0.5, finish_m=10.0, threat_m=4.0,
                              rear_bonus_m=30.0, pierce_best=True),
    Role.SUPPORT: RoleProfile(1.0, 0.45, dist_k=0.7, finish_m=12.0, threat_m=12.0, rear_bonus_m=6.0),
    Role.ARTILLERY: RoleProfile(1.0, dist_k=0.5, finish_m=8.0, threat_m=6.0),
}

def role_of(tank):
    """Роль техники по её архетипу. Копия игрока и сам игрок (arch_key = None) считаются линией."""
    from ..roster.archetypes import ARCHETYPES      # внутри функции: archetypes импортирует этот модуль
    arch = ARCHETYPES.get(getattr(tank, "arch_key", None))
    return arch.role if arch is not None else Role.LINE