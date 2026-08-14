from __future__ import annotations

import asyncio
import json
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from typing import Any, Iterable


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


class Database:
    def __init__(self, path: str):
        self.path = path
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        self._init()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=5, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=5000")
        return conn

    def _init(self) -> None:
        with closing(self._connect()) as conn:
            with open(os.path.join(os.path.dirname(__file__), "schema.sql"), "r", encoding="utf-8") as f:
                conn.executescript(f.read())
            cols = {row[1] for row in conn.execute("PRAGMA table_info(chats)").fetchall()}
            if "session_id" not in cols:
                conn.execute("ALTER TABLE chats ADD COLUMN session_id TEXT")
            conn.commit()

    async def run(self, fn, *args, **kwargs):
        return await asyncio.to_thread(fn, *args, **kwargs)

    def upsert_user_sync(self, telegram_user_id: int) -> int:
        now = utcnow()
        with closing(self._connect()) as conn:
            conn.execute("""INSERT INTO users(telegram_user_id,created_at,updated_at)
                            VALUES(?,?,?) ON CONFLICT(telegram_user_id)
                            DO UPDATE SET updated_at=excluded.updated_at""", (telegram_user_id, now, now))
            row = conn.execute("SELECT id FROM users WHERE telegram_user_id=?", (telegram_user_id,)).fetchone()
            conn.execute("""INSERT OR IGNORE INTO user_settings(user_id) VALUES(?)""", (row[0],))
            conn.commit()
            return int(row[0])

    def get_or_create_chat_sync(self, user_id: int, telegram_chat_id: int) -> int:
        now = utcnow()
        with closing(self._connect()) as conn:
            conn.execute("""INSERT INTO chats(telegram_chat_id,user_id,created_at,updated_at)
                            VALUES(?,?,?,?) ON CONFLICT(telegram_chat_id,user_id)
                            DO UPDATE SET updated_at=excluded.updated_at""",
                         (telegram_chat_id, user_id, now, now))
            row = conn.execute("SELECT id, session_id FROM chats WHERE telegram_chat_id=? AND user_id=?",
                               (telegram_chat_id, user_id)).fetchone()
            if not row[1]:
                import secrets
                session_id = f"tg-{user_id}-{telegram_chat_id}-{secrets.token_hex(8)}"
                conn.execute("UPDATE chats SET session_id=? WHERE id=?", (session_id, row[0]))
                conn.commit()
            return int(row[0])

    def get_settings_sync(self, user_id: int) -> dict[str, Any]:
        with closing(self._connect()) as conn:
            row = conn.execute("SELECT * FROM user_settings WHERE user_id=?", (user_id,)).fetchone()
            return dict(row) if row else {}

    def update_setting_sync(self, user_id: int, key: str, value: Any) -> None:
        allowed = {
            "temperature", "max_tokens", "top_p", "top_k", "frequency_penalty",
            "presence_penalty", "repetition_penalty", "seed"
        }
        if key not in allowed:
            raise ValueError("unsupported setting")
        with closing(self._connect()) as conn:
            conn.execute(f"UPDATE user_settings SET {key}=? WHERE user_id=?", (value, user_id))
            conn.commit()

    def add_message_sync(self, chat_id: int, role: str, content: str, model=None,
                         input_tokens=None, output_tokens=None, cost_rub=None) -> int:
        with closing(self._connect()) as conn:
            cur = conn.execute("""INSERT INTO messages(chat_id,role,content,model,input_tokens,output_tokens,cost_rub,created_at)
                                 VALUES(?,?,?,?,?,?,?,?)""",
                              (chat_id, role, content, model, input_tokens, output_tokens, cost_rub, utcnow()))
            conn.commit()
            return int(cur.lastrowid)

    def recent_messages_sync(self, chat_id: int, limit: int | None = None) -> list[dict[str, Any]]:
        with closing(self._connect()) as conn:
            if limit is None:
                rows = conn.execute("SELECT role,content,model,created_at FROM messages WHERE chat_id=? ORDER BY id", (chat_id,)).fetchall()
            else:
                rows = conn.execute("SELECT role,content,model,created_at FROM messages WHERE chat_id=? ORDER BY id DESC LIMIT ?", (chat_id, limit)).fetchall()
                rows = list(reversed(rows))
            return [dict(r) for r in rows]

    def session_id_sync(self, chat_id: int) -> str:
        with closing(self._connect()) as conn:
            row = conn.execute("SELECT session_id FROM chats WHERE id=?", (chat_id,)).fetchone()
            return row[0] if row and row[0] else f"chat-{chat_id}"

    def clear_messages_sync(self, chat_id: int) -> None:
        with closing(self._connect()) as conn:
            conn.execute("DELETE FROM messages WHERE chat_id=?", (chat_id,))
            conn.commit()

    def presets_sync(self, user_id: int) -> list[dict[str, Any]]:
        with closing(self._connect()) as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM presets WHERE user_id=? ORDER BY name", (user_id,)).fetchall()]

    def create_preset_sync(self, user_id: int, name: str, description: str, system_prompt: str) -> int:
        with closing(self._connect()) as conn:
            cur = conn.execute("""INSERT INTO presets(user_id,name,description,system_prompt,created_at,updated_at)
                                  VALUES(?,?,?,?,?,?)""", (user_id,name,description,system_prompt,utcnow(),utcnow()))
            conn.commit()
            return int(cur.lastrowid)

    def update_preset_sync(self, user_id: int, preset_id: int, name: str, description: str, system_prompt: str) -> None:
        with closing(self._connect()) as conn:
            conn.execute("""UPDATE presets SET name=?,description=?,system_prompt=?,updated_at=?
                            WHERE id=? AND user_id=?""", (name,description,system_prompt,utcnow(),preset_id,user_id))
            conn.commit()

    def delete_preset_sync(self, user_id: int, preset_id: int) -> None:
        with closing(self._connect()) as conn:
            conn.execute("DELETE FROM presets WHERE id=? AND user_id=?", (preset_id,user_id))
            conn.execute("UPDATE chats SET active_preset_id=NULL WHERE user_id=? AND active_preset_id=?", (user_id,preset_id))
            conn.commit()

    def set_active_preset_sync(self, chat_id: int, preset_id: int | None) -> None:
        with closing(self._connect()) as conn:
            conn.execute("UPDATE chats SET active_preset_id=?,updated_at=? WHERE id=?", (preset_id,utcnow(),chat_id))
            conn.commit()

    def active_preset_sync(self, chat_id: int) -> dict[str, Any] | None:
        with closing(self._connect()) as conn:
            row = conn.execute("""SELECT p.* FROM presets p JOIN chats c ON c.active_preset_id=p.id
                                  WHERE c.id=?""", (chat_id,)).fetchone()
            return dict(row) if row else None

    def replace_models_sync(self, models: Iterable[dict[str, Any]]) -> int:
        count = 0
        with closing(self._connect()) as conn:
            for m in models:
                input_price = float(m.get("input_price_rub", 0) or 0)
                output_price = float(m.get("output_price_rub", 0) or 0)
                conn.execute("""INSERT INTO models(model_id,provider,input_price_rub,output_price_rub,context_length,enabled,supports_stream,raw_json,updated_at)
                                VALUES(?,?,?,?,?,?,?,?,?)
                                ON CONFLICT(model_id) DO UPDATE SET provider=excluded.provider,
                                input_price_rub=CASE WHEN excluded.input_price_rub > 0 THEN excluded.input_price_rub ELSE models.input_price_rub END,
                                output_price_rub=CASE WHEN excluded.output_price_rub > 0 THEN excluded.output_price_rub ELSE models.output_price_rub END,
                                context_length=COALESCE(excluded.context_length, models.context_length),
                                enabled=excluded.enabled, supports_stream=excluded.supports_stream,
                                raw_json=excluded.raw_json,updated_at=excluded.updated_at""",
                             (m["model_id"],m.get("provider"),input_price,output_price,
                              m.get("context_length"),1 if m.get("enabled",True) else 0,1 if m.get("supports_stream",True) else 0,
                              json.dumps(m.get("raw",{}), ensure_ascii=False), utcnow()))
                count += 1
            conn.commit()
        return count

    def models_sync(self) -> list[dict[str, Any]]:
        with closing(self._connect()) as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM models WHERE enabled=1 ORDER BY (input_price_rub+output_price_rub), model_id").fetchall()]

    def upsert_score_sync(self, model_id: str, category: str, score: float, source: str, benchmark_date: str | None = None) -> None:
        with closing(self._connect()) as conn:
            conn.execute("""INSERT INTO model_scores(model_id,category,score,source,benchmark_date)
                            VALUES(?,?,?,?,?) ON CONFLICT(model_id,category,source)
                            DO UPDATE SET score=excluded.score,benchmark_date=excluded.benchmark_date""",
                         (model_id,category,score,source,benchmark_date))
            conn.commit()

    def scores_sync(self, model_id: str) -> list[dict[str, Any]]:
        with closing(self._connect()) as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM model_scores WHERE model_id=?", (model_id,)).fetchall()]

    def add_request_sync(self, data: dict[str, Any]) -> int:
        fields = ["user_id","chat_id","model","category","predicted_input_tokens","predicted_output_tokens",
                  "actual_input_tokens","actual_output_tokens","estimated_cost_rub","actual_cost_rub","batch"]
        vals = [data.get(f, 0 if f == "batch" else None) for f in fields]
        with closing(self._connect()) as conn:
            cur = conn.execute("INSERT INTO requests("+",".join(fields)+",created_at) VALUES("+",".join(["?"]*len(fields)) + ",?)", vals + [utcnow()])
            conn.commit()
            return int(cur.lastrowid)


    def add_reminder_sync(self, user_id: int, telegram_chat_id: int, text: str, remind_at: str) -> int:
        with closing(self._connect()) as conn:
            cur = conn.execute("INSERT INTO reminders(user_id,telegram_chat_id,text,remind_at,sent,created_at) VALUES(?,?,?,?,0,?)",
                               (user_id, telegram_chat_id, text, remind_at, utcnow()))
            conn.commit()
            return int(cur.lastrowid)

    async def add_reminder(self, user_id: int, telegram_chat_id: int, text: str, remind_at: str) -> int:
        return await self.run(self.add_reminder_sync, user_id, telegram_chat_id, text, remind_at)

    def due_reminders_sync(self, now_iso: str) -> list[dict[str, Any]]:
        with closing(self._connect()) as conn:
            rows = conn.execute("SELECT * FROM reminders WHERE sent=0 AND remind_at<=? ORDER BY remind_at LIMIT 100", (now_iso,)).fetchall()
            return [dict(r) for r in rows]

    def mark_reminder_sent_sync(self, reminder_id: int) -> None:
        with closing(self._connect()) as conn:
            conn.execute("UPDATE reminders SET sent=1 WHERE id=?", (reminder_id,))
            conn.commit()

    def upcoming_reminders_sync(self, user_id: int, limit: int = 20) -> list[dict[str, Any]]:
        with closing(self._connect()) as conn:
            rows = conn.execute("SELECT * FROM reminders WHERE user_id=? AND sent=0 ORDER BY remind_at LIMIT ?", (user_id, limit)).fetchall()
            return [dict(r) for r in rows]

    def user_stats_sync(self, user_id: int) -> dict[str, Any]:
        with closing(self._connect()) as conn:
            total = conn.execute("""SELECT COALESCE(SUM(actual_cost_rub),0) cost,
                                    COALESCE(SUM(actual_input_tokens),0) input_tokens,
                                    COALESCE(SUM(actual_output_tokens),0) output_tokens,
                                    COUNT(*) requests FROM requests WHERE user_id=?""", (user_id,)).fetchone()
            models = conn.execute("""SELECT model,COUNT(*) count FROM requests WHERE user_id=? GROUP BY model ORDER BY count DESC LIMIT 5""", (user_id,)).fetchall()
            return {"total":dict(total),"models":[dict(r) for r in models]}
