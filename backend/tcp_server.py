import socket
import ssl
import threading
from datetime import datetime
from typing import Optional, Dict

from protocol import SensorProtocol
from equipment_manager import EquipmentManager
from config import Config


class TCPSensorServer:
    def __init__(self, equipment_manager: EquipmentManager):
        self.host = Config.TCP_HOST
        self.port = Config.TCP_PORT
        self.equipment_manager = equipment_manager
        self.running = False
        self.server_socket = None
        self.ssl_context = None

        # Сопоставление equipment_id -> client_socket для отправки команд обратно
        self._client_sockets: Dict[str, socket.socket] = {}
        self._client_lock = threading.Lock()

    def _setup_ssl(self):
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        try:
            context.load_cert_chain(Config.CERT_FILE, Config.KEY_FILE)
        except Exception as e:
            print(f"[FAIL] Ошибка загрузки сертификатов: {e}")
            print("   Сгенерируйте сертификаты командой:")
            print(
                f"   openssl req -x509 -newkey rsa:4096 -keyout {Config.KEY_FILE} -out {Config.CERT_FILE} -days 365 -nodes")
            raise
        return context

    def send_command(self, motor_id: str, new_status: str):
        """Отправляет команду симулятору через его TCP-соединение"""
        with self._client_lock:
            sock = self._client_sockets.get(motor_id)
            if not sock:
                print(f"[WARN] Нет TCP-соединения для {motor_id}, команда не отправлена")
                return False

        command_packet = {
            'command': 'set_status',
            'status': new_status,
            'timestamp': datetime.now().isoformat()
        }
        try:
            packet = SensorProtocol.encode(command_packet)
            sock.send(packet)
            print(f"[SEND] Команда отправлена {motor_id}: {new_status}")
            return True
        except Exception as e:
            print(f"[WARN] Ошибка отправки команды {motor_id}: {e}")
            with self._client_lock:
                self._client_sockets.pop(motor_id, None)
            return False

    def start(self):
        self.running = True
        self.ssl_context = self._setup_ssl()

        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server_socket.bind((self.host, self.port))
        self.server_socket.listen(10)

        print(f"[TCP] TCP+SSL сервер запущен на {self.host}:{self.port}")
        print(f"[NET] Ожидание подключения датчиков оборудования...")

        while self.running:
            try:
                client_socket, addr = self.server_socket.accept()
                print(f"[NET] Новое подключение от {addr}")

                try:
                    ssl_client = self.ssl_context.wrap_socket(client_socket, server_side=True)
                except Exception as e:
                    print(f"[WARN] SSL handshake failed: {e}")
                    client_socket.close()
                    continue

                thread = threading.Thread(
                    target=self._handle_client,
                    args=(ssl_client, addr),
                    daemon=True
                )
                thread.start()

            except Exception as e:
                if self.running:
                    print(f"[FAIL] Ошибка в TCP сервере: {e}")

    def _handle_client(self, client_socket, addr):
        """Обрабатывает подключение датчика"""
        buffer = b''
        registered_motor_id = None

        try:
            while self.running:
                data = client_socket.recv(4096)
                if not data:
                    break

                buffer += data

                while len(buffer) >= 4:
                    packet, pkt_len = SensorProtocol.decode_with_length(buffer)
                    if packet is None and pkt_len == 0:
                        break  # неполный пакет — ждём ещё данных
                    if packet is None:
                        # битый пакет — пропускаем, чтобы не потерять синхронизацию
                        buffer = buffer[pkt_len:]
                        continue

                    buffer = buffer[pkt_len:]

                    # Если это команда (от сервера к клиенту) — пропускаем
                    if 'command' in packet:
                        continue

                    self._process_packet(packet, addr, client_socket)

                    # Регистрируем motor_id при первом пакете
                    if registered_motor_id is None and 'motor_id' in packet:
                        registered_motor_id = packet['motor_id']
                        with self._client_lock:
                            self._client_sockets[registered_motor_id] = client_socket
                        print(f"[REG] {registered_motor_id} зарегистрирован для обратной связи")

        except Exception as e:
            print(f"[WARN] Ошибка в клиенте {addr}: {e}")
        finally:
            # Удаляем из реестра при отключении
            if registered_motor_id:
                with self._client_lock:
                    self._client_sockets.pop(registered_motor_id, None)
                print(f"[TCP] {registered_motor_id} отключён")
            client_socket.close()

    def _process_packet(self, packet: dict, addr: tuple, client_socket=None):
        """Обрабатывает пакет от датчика"""
        if 'motor_id' not in packet or 'sensor_type' not in packet or 'value' not in packet:
            print(f"[WARN] Невалидный пакет от {addr}: {packet}")
            return

        motor_id = packet['motor_id']
        sensor_type = packet['sensor_type']
        value = packet['value']
        status = packet.get('status', 'running')

        # Обновляем данные в менеджере оборудования
        self.equipment_manager.update_sensor(motor_id, sensor_type, value, status)

        print(f"[OK] [{motor_id}] {sensor_type}: {value}")

    def stop(self):
        self.running = False
        if self.server_socket:
            self.server_socket.close()