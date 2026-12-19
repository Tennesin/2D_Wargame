"""ai/bot.py — связка «танк + мозг»."""
from dataclasses import dataclass

@dataclass
class Bot:
    tank: object
    brain: object
    round: int = 0
    target: object = None       # танк, с которым сейчас воюет бот
    retarget_in: float = 0.0    # через сколько секунд пересмотреть цель
    lost_s: float = 0.0         # сколько секунд бот без цели