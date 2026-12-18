import sqlite3
from typing import List, Dict, Any, Optional
from threading import Lock


class Database:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.lock = Lock()
        self._init_db()

    def _init_db(self):
        """Инициализация базы данных"""
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # Таблица для истории показаний
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS sensor_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sensor_id TEXT NOT NULL,
                    sensor_type TEXT NOT NULL,
                    value REAL NOT NULL,
                    status TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # Таблица для событий/аварий
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sensor_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    message TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    acknowledged INTEGER DEFAULT 0
                )
            ''')

            # Индексы для быстрого поиска
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_sensor_history_sensor_id ON sensor_history(sensor_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_sensor_history_timestamp ON sensor_history(timestamp)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_events_sensor_id ON events(sensor_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_events_timestamp ON events(timestamp)')

            conn.commit()
            conn.close()

    def save_sensor_data(self, sensor_id: str, sensor_type: str, value: float,
                         status: str, timestamp: str):
        """Сохраняет показания датчика"""
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO sensor_history (sensor_id, sensor_type, value, status, timestamp)
                VALUES (?, ?, ?, ?, ?)
            ''', (sensor_id, sensor_type, value, status, timestamp))
            conn.commit()
            conn.close()

    def save_sensor_data_batch(self, rows: List[tuple]):
        """Пакетно сохраняет показания датчиков (rows — список кортежей)"""
        if not rows:
            return
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.executemany('''
                INSERT INTO sensor_history (sensor_id, sensor_type, value, status, timestamp)
                VALUES (?, ?, ?, ?, ?)
            ''', rows)
            conn.commit()
            conn.close()

    def save_event(self, sensor_id: str, event_type: str, message: str,
                   severity: str, timestamp: str):
        """Сохраняет событие/аварию"""
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO events (sensor_id, event_type, message, severity, timestamp)
                VALUES (?, ?, ?, ?, ?)
            ''', (sensor_id, event_type, message, severity, timestamp))
            conn.commit()
            conn.close()

    def get_history(self, sensor_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Получает историю показаний датчика"""
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute('''
                SELECT sensor_id, sensor_type, value, status, timestamp
                FROM sensor_history
                WHERE sensor_id = ?
                ORDER BY timestamp DESC
                LIMIT ?
            ''', (sensor_id, limit))
            rows = cursor.fetchall()
            conn.close()
            return [dict(row) for row in rows]

    def get_recent_events(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Получает последние события"""
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute('''
                SELECT sensor_id, event_type, message, severity, timestamp, acknowledged
                FROM events
                ORDER BY timestamp DESC
                LIMIT ?
            ''', (limit,))
            rows = cursor.fetchall()
            conn.close()
            return [dict(row) for row in rows]

    def acknowledge_event(self, event_id: int):
        """Подтверждает событие"""
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('UPDATE events SET acknowledged = 1 WHERE id = ?', (event_id,))
            conn.commit()
            conn.close()