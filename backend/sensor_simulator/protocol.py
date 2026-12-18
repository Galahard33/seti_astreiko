import json
import struct


class SensorProtocol:
    """
    Протокол для датчиков:
    [4 байта - длина JSON] + [JSON-данные]
    """

    @staticmethod
    def encode(data: dict) -> bytes:
        """Кодирует данные в пакет"""
        json_str = json.dumps(data, ensure_ascii=False)
        json_bytes = json_str.encode('utf-8')
        length = len(json_bytes)
        return struct.pack('>I', length) + json_bytes

    @staticmethod
    def decode(data: bytes) -> dict:
        """Декодирует пакет"""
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