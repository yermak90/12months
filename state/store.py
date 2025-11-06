import sqlite3
import json
import time
from typing import Optional, Dict, List, Any

class Store:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._init_db()
    
    def _init_db(self):
        conn = sqlite3.connect(self.db_path)
        
        # Users table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                chat_id INTEGER PRIMARY KEY,
                known_name TEXT,
                lang TEXT DEFAULT 'ru',
                has_greeted INTEGER DEFAULT 0,
                last_seen INTEGER,
                created_at INTEGER
            )
        """)
        
        # Sessions table - объединенная схема
        conn.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                chat_id INTEGER PRIMARY KEY,
                memory_json TEXT,
                cart_json TEXT,
                state_json TEXT,
                last_intent TEXT,
                updated_at INTEGER
            )
        """)
        
        conn.commit()
        conn.close()
    
    def _conn(self):
        return sqlite3.connect(self.db_path)
    
    def get_user(self, chat_id: int) -> Optional[Dict]:
        conn = self._conn()
        cur = conn.execute(
            "SELECT known_name, lang, has_greeted, last_seen FROM users WHERE chat_id=?",
            (chat_id,)
        )
        row = cur.fetchone()
        conn.close()
        
        if not row:
            return None
        
        return {
            "name": row[0],
            "lang": row[1],
            "greeted": bool(row[2]),
            "last_seen": row[3]
        }
    
    def upsert_user(self, chat_id: int, **kwargs):
        user = self.get_user(chat_id) or {}
        user.update(kwargs)
        
        conn = self._conn()
        conn.execute("""
            INSERT INTO users(chat_id, known_name, lang, has_greeted, last_seen, created_at)
            VALUES(?, ?, ?, ?, ?, ?)
            ON CONFLICT(chat_id) DO UPDATE SET
                known_name=?, lang=?, has_greeted=?, last_seen=?
        """, (
            chat_id,
            user.get("name"),
            user.get("lang", "ru"),
            int(user.get("greeted", 0)),
            int(user.get("last_seen", 0)),
            int(time.time()),
            user.get("name"),
            user.get("lang", "ru"),
            int(user.get("greeted", 0)),
            int(user.get("last_seen", 0))
        ))
        conn.commit()
        conn.close()
    
    def get_session(self, chat_id: int) -> Dict:
        """Получить сессию с поддержкой как старого, так и нового формата"""
        conn = self._conn()
        cur = conn.execute(
            "SELECT memory_json, cart_json, state_json, last_intent FROM sessions WHERE chat_id=?",
            (chat_id,)
        )
        row = cur.fetchone()
        conn.close()
        
        if not row:
            return {
                "memory": {}, 
                "cart": [], 
                "state": {"active_intent": None, "active_category": None, "slots": {}},
                "last_intent": None
            }
        
        # Поддержка старого формата (без state_json)
        state_data = row[2] if row[2] else '{"active_intent": null, "active_category": null, "slots": {}}'
        
        return {
            "memory": json.loads(row[0] or "{}"),
            "cart": json.loads(row[1] or "[]"),
            "state": json.loads(state_data),
            "last_intent": row[3]
        }
    
    def save_session(self, chat_id: int, memory: Dict, cart: List, state_or_intent=None):
        """Сохранить сессию с поддержкой разных форматов вызова"""
        conn = self._conn()
        
        # Определяем формат вызова
        if isinstance(state_or_intent, dict):
            # Новый формат: save_session(chat_id, memory, cart, state)
            state = state_or_intent
            last_intent = state.get("active_intent")
        else:
            # Старый формат: save_session(chat_id, memory, cart, last_intent)
            state = {"active_intent": state_or_intent, "active_category": None, "slots": {}}
            last_intent = state_or_intent
        
        conn.execute("""
            INSERT INTO sessions(chat_id, memory_json, cart_json, state_json, last_intent, updated_at)
            VALUES(?, ?, ?, ?, ?, ?)
            ON CONFLICT(chat_id) DO UPDATE SET
                memory_json=?, cart_json=?, state_json=?, last_intent=?, updated_at=?
        """, (
            chat_id,
            json.dumps(memory, ensure_ascii=False),
            json.dumps(cart, ensure_ascii=False),
            json.dumps(state, ensure_ascii=False),
            last_intent,
            int(time.time()),
            json.dumps(memory, ensure_ascii=False),
            json.dumps(cart, ensure_ascii=False),
            json.dumps(state, ensure_ascii=False),
            last_intent,
            int(time.time())
        ))
        conn.commit()
        conn.close()
    
    def touch(self, chat_id: int):
        self.upsert_user(chat_id, last_seen=int(time.time()))