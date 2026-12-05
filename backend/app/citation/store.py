"""案例引用审批状态仓储。

与主仓储 app.store.Store 共用同一个 SQLite 数据库文件（默认
runtime/workbench.sqlite3，可用 WORKBENCH_DB 覆盖），但使用独立的
citation_state 单行表保存整份领域状态，保证“许可更正 + 范围复核 +
受影响稿件”等跨聚合动作在同一把锁和一次写入内完成。
"""
from __future__ import annotations

import json
import os
import sqlite3
import threading
from contextlib import closing, contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

from app.citation.seed_scenario import build_seed_state


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def today_compact() -> str:
    return datetime.now().strftime("%Y%m%d")


class CitationStore:
    def __init__(self) -> None:
        self.path = Path(os.environ.get("WORKBENCH_DB", "runtime/workbench.sqlite3"))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        with closing(self._connect()) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS citation_state ("
                "id INTEGER PRIMARY KEY CHECK (id = 1), payload TEXT NOT NULL)"
            )
            row = db.execute("SELECT payload FROM citation_state WHERE id = 1").fetchone()
            if row is None:
                state = build_seed_state()
                db.execute(
                    "INSERT INTO citation_state(id, payload) VALUES (1, ?)",
                    (json.dumps(state, ensure_ascii=False),),
                )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=10)

    def load(self) -> dict[str, Any]:
        with self._lock, closing(self._connect()) as db:
            row = db.execute("SELECT payload FROM citation_state WHERE id = 1").fetchone()
        if row is None:  # 理论上初始化后不会发生
            state = build_seed_state()
            self.save(state)
            return state
        return json.loads(row[0])

    def save(self, state: dict[str, Any]) -> None:
        with self._lock, closing(self._connect()) as db, db:
            db.execute(
                "UPDATE citation_state SET payload = ? WHERE id = 1",
                (json.dumps(state, ensure_ascii=False),),
            )

    @contextmanager
    def mutate(self) -> Iterator[dict[str, Any]]:
        """读取整份状态 → 业务就地修改 → 一次性落盘。"""
        with self._lock:
            state = self.load()
            yield state
            self.save(state)

    def reset(self) -> dict[str, Any]:
        state = build_seed_state()
        self.save(state)
        return state


citation_store = CitationStore()
