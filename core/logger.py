import json
from datetime import datetime
from pathlib import Path

from .caminhos import RAIZ
LOG_DIR = RAIZ / "logs"
LOG_FILE = LOG_DIR / "endre.jsonl"


def log_interaction(data: dict):
    LOG_DIR.mkdir(exist_ok=True)
    registro = {"timestamp": datetime.now().isoformat(timespec="seconds"), **data}
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(registro, ensure_ascii=False) + "\n")