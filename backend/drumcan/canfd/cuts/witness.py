"""切口观察的统一外形。未武装时武装标记恒为假，突变恒为空。"""

from __future__ import annotations

_MISSING = object()


def report(cut: int, title: str, watch: str, observation: dict,
           armed: bool = False, mutation: object = _MISSING) -> dict:
    return {
        "cut": cut,
        "title": title,
        "watch": watch,
        "armed": bool(armed),
        "observation": observation,
        # 调用方显式给出突变才采用，否则维持 None，避免普通切口误带改写。
        "mutation": None if mutation is _MISSING else mutation,
    }


def apply_armed(snapshot: dict, notes: list[dict]) -> dict:
    """只有武装且带突变的切口才会改写快照。未武装切口走不到改写。"""
    changed = dict(snapshot)
    for note in notes:
        if note.get("armed") and isinstance(note.get("mutation"), dict):
            changed.update(note["mutation"])
    return changed
