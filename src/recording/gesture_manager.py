import json
import os
import zlib
from typing import Optional

from PyQt6.QtCore import QObject, pyqtSignal


DEFAULT_GESTURES = [
    {"id": 4245955024, "name": "rest", "label": "放松"},
    {"id": 729094268, "name": "fist", "label": "握拳"},
    {"id": 2758837156, "name": "open", "label": "张开"},
    {"id": 909023359, "name": "pinch", "label": "捏合"},
    {"id": 3081106212, "name": "point", "label": "食指指向"},
    {"id": 1891303514, "name": "victory", "label": "剪刀手"},
    {"id": 1001310085, "name": "thumb_up", "label": "点赞"},
]


class GestureManager(QObject):
    """Manage gesture definitions with JSON persistence.

    Emits ``gestures_changed`` whenever the gesture list is modified, so
    UI components can stay in sync without polling.
    """

    gestures_changed = pyqtSignal(list)

    def __init__(self, config_path: str = "config/gestures.json") -> None:
        super().__init__()
        self._config_path = config_path
        self._gestures: list[dict] = []
        self._load()

    @staticmethod
    def _hash_name(name: str) -> int:
        return zlib.crc32(name.encode()) & 0xFFFFFFFF

    @property
    def gestures(self) -> list[dict]:
        """Return a copy of the internal gesture list."""
        return [dict(g) for g in self._gestures]

    @property
    def count(self) -> int:
        return len(self._gestures)

    def get_by_id(self, gesture_id: int) -> Optional[dict]:
        for g in self._gestures:
            if g["id"] == gesture_id:
                return dict(g)
        return None

    def get_by_name(self, name: str) -> Optional[dict]:
        for g in self._gestures:
            if g["name"] == name:
                return dict(g)
        return None

    def add(self, name: str, label: str) -> dict:
        if self.get_by_name(name) is not None:
            raise ValueError(f"Gesture '{name}' already exists")
        gid = self._hash_name(name)
        if self.get_by_id(gid) is not None:
            raise RuntimeError(f"Hash collision: '{name}' produces id={gid} which already exists")
        gesture = {"id": gid, "name": name, "label": label}
        self._gestures.append(gesture)
        self._save()
        self.gestures_changed.emit(self.gestures)
        return dict(gesture)

    def remove(self, gesture_id: int) -> None:
        for i, g in enumerate(self._gestures):
            if g["id"] == gesture_id:
                del self._gestures[i]
                self._save()
                self.gestures_changed.emit(self.gestures)
                return
        raise KeyError(f"Gesture id={gesture_id} not found")

    def update(self, gesture_id: int, name: str, label: str) -> dict:
        existing = self.get_by_name(name)
        if existing is not None and existing["id"] != gesture_id:
            raise ValueError(f"Gesture '{name}' already exists")
        new_id = self._hash_name(name)
        conflict = self.get_by_id(new_id)
        if conflict is not None and conflict["id"] != gesture_id:
            raise RuntimeError(f"Hash collision: '{name}' produces id={new_id} which already exists")
        for g in self._gestures:
            if g["id"] == gesture_id:
                g["name"] = name
                g["label"] = label
                g["id"] = new_id
                self._save()
                self.gestures_changed.emit(self.gestures)
                return dict(g)
        raise KeyError(f"Gesture id={gesture_id} not found")

    def reload(self) -> None:
        self._load()

    # ---- internals ----

    def _load(self) -> None:
        if os.path.exists(self._config_path):
            try:
                with open(self._config_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self._gestures = data.get("gestures", [])
                if self._gestures:
                    self.gestures_changed.emit(self.gestures)
                return
            except (json.JSONDecodeError, KeyError):
                pass
        # First run or corrupted file: create defaults
        self._gestures = [dict(g) for g in DEFAULT_GESTURES]
        self._save()

    def _save(self) -> None:
        os.makedirs(os.path.dirname(self._config_path), exist_ok=True)
        with open(self._config_path, "w", encoding="utf-8") as f:
            json.dump(
                {"gestures": self._gestures},
                f, ensure_ascii=False, indent=2,
            )
