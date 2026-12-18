from datetime import datetime
from typing import Dict, List, Any, Optional, Callable
from threading import Lock
from dataclasses import dataclass, asdict
from enum import Enum

from config import Config
from database import Database


class MotorStatus(Enum):
    RUNNING = "running"
    STOPPED = "stopped"
    ERROR = "error"
    MAINTENANCE = "maintenance"


@dataclass
class SensorData:
    """Данные с датчика"""
    type: str
    value: float
    unit: str
    timestamp: str
    status: str


@dataclass
class MotorData:
    """Данные оборудования"""
    motor_id: str
    name: str
    workshop: str
    line: str
    status: MotorStatus
    sensors: Dict[str, SensorData]
    last_update: str
    commands_history: List[Dict[str, Any]]


class EquipmentManager:
    """Менеджер оборудования — источник истины по статусам"""

    def __init__(self):
        self.lock = Lock()
        self.motors: Dict[str, MotorData] = {}
        self._init_motors()
        self.subscribers = []
        self._notify_callback = None
        # Колбэк для отправки команд симулятору (TCP-сервер)
        self._command_callback = None

        # База данных (телеметрия и события)
        self.db = Database(Config.DB_PATH) if Config.DB_ENABLED else None
        self._db_buffer: List[tuple] = []

    def _init_motors(self):
        """Инициализирует оборудование из конфигурации"""
        for motor_id, config in Config.EQUIPMENT.items():
            sensors = {}
            for sensor_type, sensor_config in config['sensors'].items():
                sensors[sensor_type] = SensorData(
                    type=sensor_type,
                    value=0.0,
                    unit=sensor_config['unit'],
                    timestamp=datetime.now().isoformat(),
                    status='unknown'
                )

            self.motors[motor_id] = MotorData(
                motor_id=motor_id,
                name=config['name'],
                workshop=config['workshop'],
                line=config['line'],
                status=MotorStatus.RUNNING,  # Стартуем как работающие
                sensors=sensors,
                last_update=datetime.now().isoformat(),
                commands_history=[]
            )

    def set_notify_callback(self, callback):
        """Устанавливает колбэк для уведомлений (WebSocket broadcast)"""
        self._notify_callback = callback

    def set_command_callback(self, callback: Callable[[str, str], bool]):
        """
        Устанавливает колбэк для отправки команд симулятору.
        callback(motor_id, new_status) -> bool
        """
        self._command_callback = callback

    def update_sensor(self, motor_id: str, sensor_type: str, value: float, status: str = 'running'):
        """
        Обновляет данные датчика.
        НЕ меняет статус оборудования — только значения датчиков.
        Статус меняется только командами оператора или аварийной сигнализацией.
        """
        with self.lock:
            if motor_id not in self.motors:
                print(f"[WARN] Оборудование {motor_id} не найдено")
                return

            motor = self.motors[motor_id]

            # Обновляем датчик
            if sensor_type in motor.sensors:
                motor.sensors[sensor_type].value = value
                motor.sensors[sensor_type].timestamp = datetime.now().isoformat()
                motor.sensors[sensor_type].status = status

            motor.last_update = datetime.now().isoformat()

            # Проверяем аварии (только если оборудование работает)
            if motor.status == MotorStatus.RUNNING:
                self._check_alarms(motor, sensor_type, value)

            # Сохраняем телеметрию в БД (пакетно)
            if self.db:
                self._db_buffer.append((
                    motor_id, sensor_type, float(value), status,
                    datetime.now().isoformat()
                ))
                if len(self._db_buffer) >= Config.BATCH_SIZE:
                    self.db.save_sensor_data_batch(self._db_buffer)
                    self._db_buffer.clear()

            # Уведомляем подписчиков
            self._notify_subscribers({
                'type': 'motor_update',
                'motor_id': motor_id,
                'data': self._motor_to_dict(motor)
            })

    def set_motor_status(self, motor_id: str, status: MotorStatus, command: str = 'manual') -> bool:
        """
        Устанавливает статус оборудования (команда от оператора).
        Отправляет команду симулятору через TCP.
        """
        with self.lock:
            if motor_id not in self.motors:
                return False

            motor = self.motors[motor_id]
            old_status = motor.status
            motor.status = status

            # Логируем команду
            motor.commands_history.append({
                'command': command,
                'old_status': old_status.value,
                'new_status': status.value,
                'timestamp': datetime.now().isoformat(),
                'source': 'operator'
            })

            motor.last_update = datetime.now().isoformat()

            # Отправляем команду симулятору (если есть TCP-соединение)
            if self._command_callback:
                self._command_callback(motor_id, status.value)

            # Событие в журнале
            event = {
                'sensor_id': motor_id,
                'event_type': 'command',
                'message': f"Команда: {command} -> {status.value}",
                'severity': 'info',
                'timestamp': datetime.now().isoformat(),
                'acknowledged': 0
            }

            # Сохраняем событие в БД
            if self.db:
                self.db.save_event(
                    sensor_id=motor_id,
                    event_type='command',
                    message=event['message'],
                    severity='info',
                    timestamp=event['timestamp']
                )

            # Уведомляем подписчиков
            self._notify_subscribers({
                'type': 'motor_status_changed',
                'motor_id': motor_id,
                'old_status': old_status.value,
                'new_status': status.value,
                'command': command,
                'data': self._motor_to_dict(motor)
            })

            self._notify_subscribers({
                'type': 'event',
                'data': event
            })

            print(f"[CMD] {motor.name}: {old_status.value} → {status.value} (команда: {command})")
            return True

    def _check_alarms(self, motor: MotorData, sensor_type: str, value: float):
        """Проверяет аварийные пороги. При критическом значении → ERROR."""
        if sensor_type not in motor.sensors:
            return

        sensor = motor.sensors[sensor_type]
        config = Config.EQUIPMENT.get(motor.motor_id, {}).get('sensors', {}).get(sensor_type, {})

        if not config:
            return

        critical = config.get('critical', float('inf'))
        # Предупреждение — выход за верхнюю границу рабочего диапазона (max),
        # но ещё не критическое значение
        warning = config.get('max', critical)

        if value >= critical:
            # Критическая авария — останавливаем оборудование
            severity = 'critical'
            message = (f"[ALARM] {motor.name}: {sensor_type} достиг критического значения "
                       f"{value}{sensor.unit} (порог: {critical}{sensor.unit})")

            # Ставим статус ERROR
            old_status = motor.status
            motor.status = MotorStatus.ERROR

            # Отправляем команду симулятору
            if self._command_callback:
                self._command_callback(motor.motor_id, MotorStatus.ERROR.value)

            # Создаём событие
            event = {
                'sensor_id': motor.motor_id,
                'event_type': 'alarm',
                'message': message,
                'severity': severity,
                'timestamp': datetime.now().isoformat(),
                'acknowledged': 0
            }

            # Сохраняем в БД
            if self.db:
                self.db.save_event(
                    sensor_id=motor.motor_id,
                    event_type='alarm',
                    message=message,
                    severity=severity,
                    timestamp=event['timestamp']
                )

            # Уведомляем
            self._notify_subscribers({
                'type': 'motor_status_changed',
                'motor_id': motor.motor_id,
                'old_status': old_status.value,
                'new_status': MotorStatus.ERROR.value,
                'command': 'alarm',
                'data': self._motor_to_dict(motor)
            })
            self._notify_subscribers({
                'type': 'alarm',
                'data': event
            })
            self._notify_subscribers({
                'type': 'event',
                'data': event
            })

            print(f"[ALARM] АВАРИЯ: {message}")

        elif value >= warning:
            # Предупреждение
            severity = 'warning'
            message = (f"[WARN] {motor.name}: {sensor_type} превысил рабочий диапазон "
                       f"{value}{sensor.unit} (макс: {warning}{sensor.unit})")

            event = {
                'sensor_id': motor.motor_id,
                'event_type': 'alarm',
                'message': message,
                'severity': severity,
                'timestamp': datetime.now().isoformat(),
                'acknowledged': 0
            }

            # Сохраняем в БД
            if self.db:
                self.db.save_event(
                    sensor_id=motor.motor_id,
                    event_type='alarm',
                    message=message,
                    severity=severity,
                    timestamp=event['timestamp']
                )

            self._notify_subscribers({
                'type': 'alarm',
                'data': event
            })
            self._notify_subscribers({
                'type': 'event',
                'data': event
            })

    def get_motor(self, motor_id: str) -> Optional[Dict[str, Any]]:
        """Получает данные оборудования"""
        with self.lock:
            if motor_id not in self.motors:
                return None
            return self._motor_to_dict(self.motors[motor_id])

    def get_all_motors(self) -> Dict[str, Dict[str, Any]]:
        """Получает всё оборудование"""
        with self.lock:
            return {motor_id: self._motor_to_dict(motor) for motor_id, motor in self.motors.items()}

    def get_motors_by_workshop(self, workshop: str) -> List[Dict[str, Any]]:
        """Получает оборудование по цеху"""
        with self.lock:
            return [
                self._motor_to_dict(motor)
                for motor in self.motors.values()
                if motor.workshop == workshop
            ]

    def get_motors_by_line(self, line: str) -> List[Dict[str, Any]]:
        """Получает оборудование по линии"""
        with self.lock:
            return [
                self._motor_to_dict(motor)
                for motor in self.motors.values()
                if motor.line == line
            ]

    def subscribe(self, client):
        """Подписывает клиента на обновления"""
        with self.lock:
            if client not in self.subscribers:
                self.subscribers.append(client)
                print(f"[SUB] Клиент подписан на обновления (всего: {len(self.subscribers)})")

    def unsubscribe(self, client):
        """Отписывает клиента"""
        with self.lock:
            if client in self.subscribers:
                self.subscribers.remove(client)
                print(f"[SUB] Клиент отписан (осталось: {len(self.subscribers)})")

    def _notify_subscribers(self, message: Dict[str, Any]):
        """Уведомляет подписчиков"""
        if self._notify_callback:
            try:
                self._notify_callback(message)
            except Exception as e:
                print(f"[WARN] Ошибка уведомления: {e}")

    def _motor_to_dict(self, motor: MotorData) -> Dict[str, Any]:
        """Преобразует MotorData в dict для отправки клиентам"""
        eq_type = motor.motor_id.split('_')[0]
        type_info = Config.EQUIPMENT_TYPES.get(eq_type, {})
        sensor_configs = Config.EQUIPMENT.get(motor.motor_id, {}).get('sensors', {})

        return {
            'motor_id': motor.motor_id,
            'name': motor.name,
            'type': eq_type,
            'type_icon': type_info.get('icon', '🔧'),
            'type_name': type_info.get('name', 'Оборудование'),
            'type_color': type_info.get('color', '#888'),
            'workshop': motor.workshop,
            'line': motor.line,
            'description': Config.EQUIPMENT.get(motor.motor_id, {}).get('description', ''),
            'status': motor.status.value,
            'sensors': {
                sensor_type: {
                    'type': sensor.type,
                    'value': sensor.value,
                    'unit': sensor.unit,
                    'timestamp': sensor.timestamp,
                    'status': sensor.status,
                    'label': sensor_configs.get(sensor_type, {}).get('label', sensor_type),
                    'min': sensor_configs.get(sensor_type, {}).get('min'),
                    'max': sensor_configs.get(sensor_type, {}).get('max'),
                    'critical': sensor_configs.get(sensor_type, {}).get('critical')
                }
                for sensor_type, sensor in motor.sensors.items()
            },
            'last_update': motor.last_update,
            'commands_history': motor.commands_history[-10:]
        }