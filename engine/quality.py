"""engine/quality.py — профиль качества графики."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Quality:
    key: str
    # --- туман войны ---
    explored_cell_m: float     # размер ячейки памяти разведанного, м
    explored_smooth: bool      # писать разведанное через суперсэмплинг
    explored_ss: int           # во сколько раз крупнее временный буфер при записи
    fog_downscale: int         # во сколько раз карта освещённости меньше экрана
    fog_soften_div: int        # растушёвка границы обзора: 0 выключена, N — уменьшение в N раз и обратно
    fog_glide: bool            # веера обзора скользят вместе с наблюдателем между пересчётами
    fog_aa_fans: bool          # края вееров рисуются со сглаживанием
    fog_partial_rocks: bool = False   # камни подсвечиваются только там, куда дотягивается веер
    # --- вода, грязь, камни, земля, тени ---
    water_px: tuple = (6,)            # ступени детализации: пикселей текстуры на клетку
    water_round: bool = False         # скруглять «лесенку» сетки ландшафта
    rock_aa: bool = False             # сглаженные края камней
    ground_smooth: bool = False       # сглаженное растяжение травы
    soft_shadows: bool = False        # размытый край у теней техники, стен и камней

QUALITY_PERFORMANCE = Quality("performance", explored_cell_m=2.0, explored_smooth=False, explored_ss=1,
                              fog_downscale=4, fog_soften_div=0, fog_glide=False, fog_aa_fans=False)
QUALITY_VISUAL = Quality("visual", explored_cell_m=0.5, explored_smooth=True, explored_ss=3,
                         fog_downscale=2, fog_soften_div=3, fog_glide=True, fog_aa_fans=True,
                         fog_partial_rocks=True, water_px=(6, 9, 12), water_round=True, rock_aa=True,
                         soft_shadows=True, ground_smooth=True)

QUALITY_PRESETS = {q.key: q for q in (QUALITY_PERFORMANCE, QUALITY_VISUAL)}
QUALITY_KEYS = tuple(QUALITY_PRESETS)
DEFAULT_QUALITY = QUALITY_PERFORMANCE.key

class QualityState:
    """Текущий профиль. Читается как обычный объект: QUALITY.fog_downscale."""

    def __init__(self):
        self._current = QUALITY_PRESETS[DEFAULT_QUALITY]

    @property
    def current(self):
        return self._current

    def apply(self, key):
        """Включить пресет по имени. Неизвестное имя даёт пресет по умолчанию."""
        self._current = QUALITY_PRESETS.get(key, QUALITY_PRESETS[DEFAULT_QUALITY])
        return self._current

    def __getattr__(self, name):
        if name.startswith("_"):                 # защита от рекурсии, пока _current ещё не создан
            raise AttributeError(name)
        return getattr(self._current, name)

QUALITY = QualityState()