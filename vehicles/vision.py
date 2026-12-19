"""vehicles/vision.py — обзор техники: базовый радиус и множители по типам техники."""
from engine import PX_PER_M

VISION_BASE_M = 60.0                       # обзор Универсала и ОБТ игрока: ориентир на видимость при среднем зуме
VISION_BASE_PX = VISION_BASE_M * PX_PER_M

# множители по типу техники (для техники игрока и копии; у ботов их заменяет Archetype.vision_k)
VISION_K_MBT = 1.0
VISION_K_TD = 0.9          # у ПТ-САУ нет командирской башни
VISION_K_SPG = 0.9