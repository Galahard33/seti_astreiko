from datetime import datetime
from typing import Dict, List, Any, Optional
from threading import Lock
from collections import deque

from database import Database
from config import Config


class DataManager:
    def __init__(self, db: Database):
        self.db = db
        self.lock = Lock()

        # Хранение последних данных по каждому датчику
        self.sensors_data: Dict[str, Dict[str, Any]] = {}

        # История в памяти (ограниченный размер)
        self.history: Dict[str, deque] = {}

        # События в памяти
        self.events: List[Dict[str, Any]] = []

        # Подписчики на обновления (WebSocket клиенты)
        self.subscribers: List[Any] = []

        self.max_history_size = Config.MAX_HISTORY_SIZE

        # Колбэк для уведомления подписчиков
        self._notify_callback = None

    def set_notify_callback(self, callback):
        """Устанавливает колбэк для уведомления подписчиков"""
        self._notify_callback = callback

    def update_sensor_data(self, data: Dict[str, Any]):
        """Обновляет данные датчика и уведомляет подписчиков"""
        sensor_id = data['sensor_id']

        with self.lock:
            # Обновляем последние данные
            self.sensors_data[sensor_id] = {
                'sensor_id': sensor_id,
                'type': data.get('type', 'unknown'),
                'value': data['value'],
                'status': data['status'],
                'timestamp': data['timestamp'],
                'last_update': datetime.now().isoformat()
            }

            # Добавляем в историю (в памяти)
            if sensor_id not in self.history:
                self.history[sensor_id] = deque(maxlen=self.max_history_size)
            self.history[sensor_id].append(data)

        # Сохраняем в БД (асинхронно)
        self.db.save_sensor_data(
            sensor_id=sensor_id,
            sensor_type=data.get('type', 'unknown'),
            value=data['value'],
            status=data['status'],
            timestamp=data['timestamp']
        )

        # Проверяем на аварийные ситуации
        alarm_triggered = self._check_alarms(data)

        # Уведомляем всех подписчиков об обновлении
        self._notify_subscribers({
            'type': 'sensor_update',
            'data': self.sensors_data[sensor_id]
        })

        # Если была авария, уведомляем отдельно
        if alarm_triggered:
            self._notify_subscribers({
                'type': 'alarm',
                'data': alarm_triggered
            })

    def _check_alarms(self, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Проверяет аварийные пороги и возвращает событие если есть"""
        sensor_type = data.get('sensor_type', '')
        value = data['value']

        # Пороги берём из конфигурации оборудования (по типу датчика)
        thresholds = None
        for eq_config in Config.EQUIPMENT.values():
            sensor_config = eq_config.get('sensors', {}).get(sensor_type)
            if sensor_config:
                thresholds = {
                    'min': sensor_config.get('min', 0),
                    'max': sensor_config.get('max', float('inf')),
                    'critical': sensor_config.get('critical', float('inf'))
                }
                break

        if thresholds is None:
            return None

        # Определяем severity
        if value >= thresholds['critical']:
            severity = 'critical'
            message = f"Значение {value} достигло критического порога {thresholds['critical']}"
        elif value > thresholds['max']:
            severity = 'warning'
            message = f"Значение {value} превысило рабочий диапазон (макс: {thresholds['max']})"
        else:
            return None

        # Создаем событие
        event = {
            'sensor_id': data['sensor_id'],
            'event_type': 'alarm',
            'message': message,
            'severity': severity,
            'timestamp': data['timestamp'],
            'acknowledged': 0
        }

        with self.lock:
            self.events.insert(0, event)
            if len(self.events) > 100:
                self.events.pop()

        # Сохраняем в БД
        self.db.save_event(
            sensor_id=data['sensor_id'],
            event_type='alarm',
            message=message,
            severity=severity,
            timestamp=data['timestamp']
        )

        return event

    def get_sensor_data(self, sensor_id: str) -> Optional[Dict[str, Any]]:
        """Получает данные датчика"""
        with self.lock:
            return self.sensors_data.get(sensor_id)

    def get_all_sensors(self) -> Dict[str, Dict[str, Any]]:
        """Получает все датчики"""
        with self.lock:
            return self.sensors_data.copy()

    def get_history(self, sensor_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Получает историю датчика"""
        with self.lock:
            if sensor_id in self.history:
                history = list(self.history[sensor_id])
                if len(history) >= limit:
                    return history[-limit:]

        # Если в памяти недостаточно, из БД
        return self.db.get_history(sensor_id, limit)

    def get_events(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Получает события"""
        with self.lock:
            return self.events[:limit]

    def subscribe(self, client):
        """Подписывает клиента на обновления"""
        with self.lock:
            if client not in self.subscribers:
                self.subscribers.append(client)
                print(f"📨 Клиент подписан на обновления (всего: {len(self.subscribers)})")

    def unsubscribe(self, client):
        """Отписывает клиента"""
        with self.lock:
            if client in self.subscribers:
                self.subscribers.remove(client)
                print(f"📨 Клиент отписан (осталось: {len(self.subscribers)})")

    def _notify_subscribers(self, message: Dict[str, Any]):
        """Уведомляет всех подписчиков через колбэк"""
        if self._notify_callback:
            try:
                self._notify_callback(message)
            except Exception as e:
                print(f"⚠️ Ошибка уведомления подписчиков: {e}")