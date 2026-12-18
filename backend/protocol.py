import json
import struct
from datetime import datetime
from typing import Dict, Any, Optional, Tuple


class SensorProtocol:
    """
    Протокол для датчиков:
    [4 байта - длина JSON] + [JSON-данные]
    """

    @staticmethod
    def encode(data: Dict[str, Any]) -> bytes:
        """Кодирует данные в пакет"""
        json_str = json.dumps(data, ensure_ascii=False)
        json_bytes = json_str.encode('utf-8')
        length = len(json_bytes)
        return struct.pack('>I', length) + json_bytes

    @staticmethod
    def decode(data: bytes) -> Optional[Dict[str, Any]]:
        """Декодирует пакет, возвращает данные или None"""
        if len(data) < 4:
            return None
        length = struct.unpack('>I', data[:4])[0]
        if len(data) < 4 + length:
            return None
        json_bytes = data[4:4 + length]
        try:
            return json.loads(json_bytes.decode('utf-8'))
        except:
            return None

    @staticmethod
    def decode_with_length(data: bytes) -> Tuple[Optional[Dict[str, Any]], int]:
        """
        Декодирует пакет и возвращает (данные, общая_длина_пакета).
        total_length = 4 + длина JSON.
        """
        if len(data) < 4:
            return None, 0
        length = struct.unpack('>I', data[:4])[0]
        total = 4 + length
        if len(data) < total:
            return None, 0
        json_bytes = data[4:total]
        try:
            return json.loads(json_bytes.decode('utf-8')), total
        except:
            return None, total

    @staticmethod
    def validate(data: Dict[str, Any]) -> bool:
        """Проверяет валидность данных от датчика"""
        required = ['motor_id', 'sensor_type', 'value', 'status', 'timestamp']
        if not all(key in data for key in required):
            return False

        if not isinstance(data['motor_id'], str):
            return False
        if not isinstance(data['value'], (int, float)):
            return False
        if data['status'] not in ['running', 'stopped', 'error']:
            return False

        return True


class CommandProtocol:
    """
    Протокол команд от оператора:
    { "command": "start|stop|set_mode", "sensor_id": "...", "params": {...} }
    """

    @staticmethod
    def encode(command: str, sensor_id: str, params: Dict = None) -> str:
        """Кодирует команду в JSON-строку"""
        cmd = {
            'command': command,
            'sensor_id': sensor_id,
            'timestamp': datetime.now().isoformat()
        }
        if params:
            cmd['params'] = params
        return json.dumps(cmd, ensure_ascii=False)

    @staticmethod
    def decode(data: str) -> Optional[Dict[str, Any]]:
        """Декодирует команду из JSON"""
        try:
            return json.loads(data)
        except:
            return None

    @staticmethod
    def validate(cmd: Dict[str, Any]) -> bool:
        """Проверяет валидность команды"""
        required = ['command', 'sensor_id']
        if not all(key in cmd for key in required):
            return False
        if cmd['command'] not in ['start', 'stop', 'set_mode']:
            return False
        return True