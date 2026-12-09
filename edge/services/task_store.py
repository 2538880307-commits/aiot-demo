"""任务识别记录本地存储（作业前/作业后），落盘到 edge/data/task_records.json。"""
import json
import threading
from datetime import datetime
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / 'data'
DATA_FILE = DATA_DIR / 'task_records.json'


class TaskRecordStore:
    def __init__(self, path: Path = None):
        self.path = path or DATA_FILE
        self._lock = threading.Lock()

    def _load(self) -> dict:
        if not self.path.exists():
            return {}
        try:
            with self.path.open('r', encoding='utf-8') as fp:
                data = json.load(fp)
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def _save(self, data: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open('w', encoding='utf-8') as fp:
            json.dump(data, fp, ensure_ascii=False, indent=2)

    def get(self, task_id) -> dict:
        with self._lock:
            return self._load().get(str(task_id), {})

    def save_stage(self, task_id, stage: str, record: dict) -> None:
        with self._lock:
            data = self._load()
            task = data.setdefault(str(task_id), {})
            task[stage] = record
            task['updated_at'] = datetime.now().astimezone().isoformat(timespec='seconds')
            self._save(data)

    def clear(self, task_id) -> None:
        with self._lock:
            data = self._load()
            data.pop(str(task_id), None)
            self._save(data)
