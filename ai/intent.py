"""ai/intent.py — намерения бота."""
from enum import Enum, auto

class Intent(Enum):
    ADVANCE = auto()
    ENGAGE = auto()
    FLANK = auto()
    BREACH = auto()      # ломать стену, которая мешает
    COVER = auto()       # спрятаться и ждать