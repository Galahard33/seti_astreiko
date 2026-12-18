import socket
import ssl
import json
import time
import random
import select
import struct
import threading
from datetime import datetime


class SensorProtocol:
    @staticmethod
    def encode(data: dict) -> bytes:
        json_str = json.dumps(data, ensure_ascii=False)
        json_bytes = json_str.encode('utf-8')
        length = len(json_bytes)
        return struct.pack('>I', length) + json_bytes

    @staticmethod
    def decode(data: bytes) -> dict:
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
    def decode_with_length(data: bytes):
        """Декодирует и возвращает (dict, total_length)"""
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


class EquipmentSimulator:
    """Симулятор производственного оборудования"""

    def __init__(self, equipment_id: str, config: dict, host: str = 'localhost', port: int = 8443):
        self.equipment_id = equipment_id
        self.config = config
        self.host = host
        self.port = port
        self.interval = random.uniform(1.0, 2.0)
        self.running = True
        # Стартуем в рабочем состоянии
        self.status = 'running'

        # Инициализация датчиков с начальными значениями
        self.sensors = {}
        for sensor_name, sensor_config in config.get('sensors', {}).items():
            min_val = sensor_config.get('min', 0)
            max_val = sensor_config.get('max', 100)
            self.sensors[sensor_name] = {
                'value': (min_val + max_val) / 2,
                'min': min_val,
                'max': max_val,
                'step': (max_val - min_val) / 20,
                'unit': sensor_config.get('unit', '')
            }

        self.ssl_sock = None
        self._recv_buffer = b''

    def connect(self):
        """Подключается к серверу"""
        try:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE

            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.ssl_sock = context.wrap_socket(sock, server_hostname=self.host)
            self.ssl_sock.connect((self.host, self.port))
            self.ssl_sock.setblocking(False)  # Неблокирующий режим

            print(f"[OK] {self.config['name']} подключен")
            return True
        except Exception as e:
            print(f"[FAIL] {self.config['name']} не удалось подключиться: {e}")
            return False

    def generate_sensor_data(self, sensor_name: str):
        """Генерирует данные для датчика"""
        sensor = self.sensors[sensor_name]

        if self.status == 'stopped':
            # Остановлен — датчики на минимальных значениях
            sensor['value'] = sensor['min'] * 0.1
        elif self.status == 'error':
            # Ошибка — хаотичные значения
            sensor['value'] = sensor['min'] + random.random() * (sensor['max'] - sensor['min'])
        else:
            # Работа — плавно меняем значение
            change = random.uniform(-sensor['step'], sensor['step'])
            sensor['value'] += change
            sensor['value'] = max(sensor['min'] * 0.9, min(sensor['max'] * 1.05, sensor['value']))

        return {
            'motor_id': self.equipment_id,
            'sensor_type': sensor_name,
            'value': round(sensor['value'], 2),
            'status': self.status,
            'timestamp': datetime.now().isoformat()
        }

    def send_packet(self, data: dict):
        """Отправляет пакет"""
        packet = SensorProtocol.encode(data)
        try:
            self.ssl_sock.send(packet)
        except Exception as e:
            print(f"[WARN] {self.config['name']} ошибка отправки: {e}")
            self.running = False

    def _check_incoming_commands(self):
        """
        Проверяет входящие команды от сервера (неблокирующий режим).
        Вызывается из основного цикла.
        """
        try:
            ready = select.select([self.ssl_sock], [], [], 0.0)
            if not ready[0]:
                return

            data = self.ssl_sock.recv(4096)
            if not data:
                self.running = False
                return

            self._recv_buffer += data

            while len(self._recv_buffer) >= 4:
                packet, pkt_len = SensorProtocol.decode_with_length(self._recv_buffer)
                if packet is None and pkt_len == 0:
                    break  # неполный пакет — ждём ещё данных
                if packet is None:
                    # битый пакет — пропускаем, чтобы не потерять синхронизацию
                    self._recv_buffer = self._recv_buffer[pkt_len:]
                    continue

                self._recv_buffer = self._recv_buffer[pkt_len:]

                if 'command' in packet:
                    self._process_command(packet)

        except ssl.SSLWantReadError:
            pass  # Нет данных для чтения — нормально
        except BlockingIOError:
            pass
        except Exception as e:
            if self.running:
                print(f"[WARN] {self.config['name']} ошибка приёма: {e}")

    def _process_command(self, packet: dict):
        """Обрабатывает команду от сервера"""
        cmd = packet.get('command', '')
        new_status = packet.get('status', '')

        if cmd == 'set_status' and new_status:
            old_status = self.status
            self.status = new_status
            print(f"[CMD] {self.config['name']}: {old_status} → {new_status} (команда сервера)")

    def run(self):
        """Основной цикл работы оборудования"""
        if not self.connect():
            return

        print(f"[RESTART] {self.config['name']} начал передачу данных (статус: {self.status})")

        sensor_index = 0
        sensor_names = list(self.sensors.keys())

        try:
            while self.running:
                # Проверяем входящие команды (неблокирующий)
                self._check_incoming_commands()

                # Отправляем данные с одного датчика за раз
                sensor_name = sensor_names[sensor_index % len(sensor_names)]
                data = self.generate_sensor_data(sensor_name)
                self.send_packet(data)
                sensor_index += 1

                time.sleep(0.3)

        except KeyboardInterrupt:
            print(f"\n[STOP] {self.config['name']} остановлен")
        finally:
            if self.ssl_sock:
                self.ssl_sock.close()

    def stop(self):
        self.running = False


def run_all_equipment():
    """Запускает все оборудование"""
    from config import Config

    equipment_list = []

    for eq_id, config in Config.EQUIPMENT.items():
        eq = EquipmentSimulator(eq_id, config)
        equipment_list.append(eq)

    threads = []
    for eq in equipment_list:
        t = threading.Thread(target=eq.run, daemon=True)
        t.start()
        threads.append(t)
        time.sleep(0.5)

    print(f"\n[START] Запущено {len(equipment_list)} единиц оборудования")
    print("=" * 60)

    types = {}
    for eq in equipment_list:
        eq_type = eq.config.get('type', 'unknown')
        types[eq_type] = types.get(eq_type, 0) + 1

    for eq_type, count in types.items():
        type_info = Config.EQUIPMENT_TYPES.get(eq_type, {})
        print(f"   {type_info.get('name', eq_type)}: {count}")

    print("=" * 60)
    print("Nagmite Ctrl+C dlya ostanovki\n")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n[STOP] Ostanovka vsego oborudovaniya...")
        for eq in equipment_list:
            eq.stop()
        print("[BYE] Все оборудование остановлено")


if __name__ == "__main__":
    print("=" * 60)
    print("[FACTORY] СИМУЛЯТОР ПРОИЗВОДСТВЕННОГО ОБОРУДОВАНИЯ v2.0")
    print("=" * 60)
    run_all_equipment()