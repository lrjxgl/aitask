import sqlite3
import json
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional

class SessionDB:
    def __init__(self, db_path: str = None):
        if db_path is None:
            db_path = Path(__file__).parent / "data" / "sessions.db"
        else:
            db_path = Path(db_path)
        
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.db_path = str(db_path)
        self._init_db()
    
    def _init_db(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                title TEXT,
                created_at TEXT,
                updated_at TEXT,
                messages TEXT,
                status TEXT DEFAULT 'idle',
                files TEXT
            )
        """)
        
        conn.commit()
        conn.close()
    
    def create_session(self, session_id: str, title: str = None) -> bool:
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            now = datetime.now().isoformat()
            title = title or f"会话 {now[:16]}"
            
            cursor.execute("""
                INSERT OR IGNORE INTO sessions (session_id, title, created_at, updated_at, messages, status)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (session_id, title, now, now, "[]", "idle"))
            
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"[SessionDB] 创建会话失败: {e}")
            return False
    
    def update_session(self, session_id: str, messages: List[Dict], status: str = None, title: str = None) -> bool:
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            now = datetime.now().isoformat()
            messages_json = json.dumps(messages, ensure_ascii=False)
            
            if title:
                cursor.execute("""
                    UPDATE sessions 
                    SET messages = ?, updated_at = ?, status = ?, title = ?
                    WHERE session_id = ?
                """, (messages_json, now, status or "idle", title, session_id))
            else:
                cursor.execute("""
                    UPDATE sessions 
                    SET messages = ?, updated_at = ?, status = ?
                    WHERE session_id = ?
                """, (messages_json, now, status or "idle", session_id))
            
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"[SessionDB] 更新会话失败: {e}")
            return False
    
    def get_session(self, session_id: str) -> Optional[Dict]:
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT session_id, title, created_at, updated_at, messages, status
                FROM sessions WHERE session_id = ?
            """, (session_id,))
            
            row = cursor.fetchone()
            conn.close()
            
            if row:
                return {
                    "session_id": row[0],
                    "title": row[1],
                    "created_at": row[2],
                    "updated_at": row[3],
                    "messages": json.loads(row[4]) if row[4] else [],
                    "status": row[5]
                }
            return None
        except Exception as e:
            print(f"[SessionDB] 获取会话失败: {e}")
            return None
    
    def get_all_sessions(self, limit: int = 50) -> List[Dict]:
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT session_id, title, created_at, updated_at, messages, status
                FROM sessions 
                ORDER BY updated_at DESC
                LIMIT ?
            """, (limit,))
            
            rows = cursor.fetchall()
            conn.close()
            
            sessions = []
            for row in rows:
                messages = json.loads(row[4]) if row[4] else []
                preview = ""
                if messages:
                    last_msg = messages[-1]
                    if isinstance(last_msg.get("content"), str):
                        preview = last_msg["content"][:100]
                    elif isinstance(last_msg.get("content"), dict):
                        preview = str(last_msg["content"].get("type", ""))
                
                sessions.append({
                    "session_id": row[0],
                    "title": row[1],
                    "created_at": row[2],
                    "updated_at": row[3],
                    "message_count": len(messages),
                    "preview": preview,
                    "status": row[5]
                })
            
            return sessions
        except Exception as e:
            print(f"[SessionDB] 获取会话列表失败: {e}")
            return []
    
    def delete_session(self, session_id: str) -> bool:
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute("DELETE FROM sessions WHERE session_id = ?", (session_id,))
            
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"[SessionDB] 删除会话失败: {e}")
            return False
    
    def update_title(self, session_id: str, title: str) -> bool:
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            now = datetime.now().isoformat()
            cursor.execute("""
                UPDATE sessions SET title = ?, updated_at = ? WHERE session_id = ?
            """, (title, now, session_id))
            
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"[SessionDB] 更新标题失败: {e}")
            return False

session_db = SessionDB()
