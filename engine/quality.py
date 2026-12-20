"""engine/quality.py — профиль качества графики."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Quality:
    key: str
    # --- туман войны ---
    explored_cell_m: float     # размер ячейки памяти разведанного, м
    explored_smooth: bool      # рисовать разведанное со сглаживанием краёв (gfxdraw)
    fog_downscale: int         # во сколько раз карта освещённости меньше экрана
    fog_soften_div: int        # растушёвка границы обзора: 0 выключена, N — уменьшение в N раз и обратно

QUALITY_PERFORMANCE = Quality("performance", explored_cell_m=2.0, explored_smooth=False,
                              fog_downscale=4, fog_soften_div=0)
QUALITY_VISUAL = Quality("visual", explored_cell_m=1.0, explored_smooth=True,
                         fog_downscale=2, fog_soften_div=3)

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