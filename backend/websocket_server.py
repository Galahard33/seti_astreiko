import socket
import threading
import json
import base64
import hashlib
import struct
import os
import html
from datetime import datetime
from typing import Set, Dict, Any, Optional

from equipment_manager import EquipmentManager, MotorStatus
from config import Config


class WebSocketServer:
    """
    HTTP + WebSocket сервер (ручная реализация)
    - Отдает статические файлы (HTML, CSS, JS)
    - Обрабатывает WebSocket соединения на /ws
    """

    def __init__(self, equipment_manager: EquipmentManager):
        self.host = Config.WS_HOST
        self.port = Config.WS_PORT
        self.equipment_manager = equipment_manager  # <-- ИСПРАВЛЕНО
        self.clients: Set[socket.socket] = set()
        self.running = False
        self.server_socket = None
        self.static_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static')

        # Устанавливаем колбэк для уведомлений
        equipment_manager.set_notify_callback(self.broadcast)

        # MIME типы для статики
        self.mime_types = {
            '.html': 'text/html; charset=utf-8',
            '.css': 'text/css; charset=utf-8',
            '.js': 'application/javascript; charset=utf-8',
            '.json': 'application/json',
            '.png': 'image/png',
            '.jpg': 'image/jpeg',
            '.jpeg': 'image/jpeg',
            '.gif': 'image/gif',
            '.svg': 'image/svg+xml',
            '.ico': 'image/x-icon',
            '.txt': 'text/plain; charset=utf-8',
            '.pdf': 'application/pdf',
            '.zip': 'application/zip',
            '.csv': 'text/csv; charset=utf-8'
        }

    def _parse_http_request(self, data: bytes) -> Dict[str, Any]:
        """Парсит HTTP запрос"""
        try:
            text = data.decode('utf-8', errors='ignore')
            lines = text.split('\r\n')

            if not lines:
                return {}

            first_line = lines[0].split(' ')
            if len(first_line) < 2:
                return {}

            method = first_line[0]
            path = first_line[1]

            headers = {}
            for line in lines[1:]:
                if ': ' in line:
                    key, value = line.split(': ', 1)
                    headers[key.lower()] = value

            query_params = {}
            if '?' in path:
                path_part, query = path.split('?', 1)
                for param in query.split('&'):
                    if '=' in param:
                        k, v = param.split('=', 1)
                        query_params[k] = v
                path = path_part

            return {
                'method': method,
                'path': path,
                'headers': headers,
                'query_params': query_params,
                'raw': text
            }
        except Exception as e:
            print(f"[WARN] Ошибка парсинга HTTP: {e}")
            return {}

    def _is_websocket_request(self, request: Dict[str, Any]) -> bool:
        """Проверяет, является ли запрос WebSocket handshake"""
        headers = request.get('headers', {})
        return (
                request.get('method') == 'GET' and
                'upgrade' in headers and
                headers.get('upgrade', '').lower() == 'websocket' and
                'sec-websocket-key' in headers
        )

    def _generate_websocket_accept(self, key: str) -> str:
        """Генерирует accept ключ для WebSocket handshake"""
        GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
        combined = key + GUID
        sha1 = hashlib.sha1(combined.encode('utf-8')).digest()
        return base64.b64encode(sha1).decode('utf-8')

    def _create_websocket_response(self, key: str) -> bytes:
        """Создает ответ на WebSocket handshake"""
        accept = self._generate_websocket_accept(key)
        response = (
            "HTTP/1.1 101 Switching Protocols\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Accept: {accept}\r\n"
            "\r\n"
        )
        return response.encode('utf-8')

    def _serve_static_file(self, path: str) -> Optional[tuple]:
        """Отдает статический файл"""
        if path == '/' or path == '':
            path = '/index.html'

        if '..' in path or not path.startswith('/'):
            return None

        file_path = os.path.join(self.static_dir, path.lstrip('/'))

        if not os.path.exists(file_path) or not os.path.isfile(file_path):
            return None

        ext = os.path.splitext(file_path)[1].lower()
        content_type = self.mime_types.get(ext, 'application/octet-stream')

        try:
            with open(file_path, 'rb') as f:
                content = f.read()

            response = (
                f"HTTP/1.1 200 OK\r\n"
                f"Content-Type: {content_type}\r\n"
                f"Content-Length: {len(content)}\r\n"
                "Connection: keep-alive\r\n"
                "Access-Control-Allow-Origin: *\r\n"
                "Cache-Control: no-cache\r\n"
                "\r\n"
            )
            return response.encode('utf-8') + content
        except Exception as e:
            print(f"[WARN] Ошибка чтения файла {file_path}: {e}")
            return None

    def _send_http_response(self, client_socket, status_code: int, status_text: str,
                            content: str = '', content_type: str = 'text/html'):
        """Отправляет HTTP ответ"""
        content_bytes = content.encode('utf-8')
        response = (
            f"HTTP/1.1 {status_code} {status_text}\r\n"
            f"Content-Type: {content_type}; charset=utf-8\r\n"
            f"Content-Length: {len(content_bytes)}\r\n"
            "Connection: close\r\n"
            "Access-Control-Allow-Origin: *\r\n"
            "\r\n"
        )
        client_socket.send(response.encode('utf-8') + content_bytes)

    def _decode_websocket_frame(self, data: bytes) -> tuple:
        """Декодирует WebSocket фрейм"""
        if len(data) < 2:
            return None, None, 0

        first_byte = data[0]
        opcode = first_byte & 0x0F

        second_byte = data[1]
        masked = (second_byte & 0x80) != 0
        payload_len = second_byte & 0x7F

        offset = 2

        if payload_len == 126:
            if len(data) < 4:
                return None, None, 0
            payload_len = struct.unpack('>H', data[offset:offset + 2])[0]
            offset += 2
        elif payload_len == 127:
            if len(data) < 10:
                return None, None, 0
            payload_len = struct.unpack('>Q', data[offset:offset + 8])[0]
            offset += 8

        mask = None
        if masked:
            if len(data) < offset + 4:
                return None, None, 0
            mask = data[offset:offset + 4]
            offset += 4

        if len(data) < offset + payload_len:
            return None, None, 0

        payload = data[offset:offset + payload_len]

        if masked and mask:
            payload = bytes([payload[i] ^ mask[i % 4] for i in range(len(payload))])

        frame_length = offset + payload_len

        return opcode, payload, frame_length

    def _encode_websocket_frame(self, payload: bytes, opcode: int = 0x01) -> bytes:
        """Кодирует WebSocket фрейм"""
        first_byte = 0x80 | opcode
        payload_len = len(payload)

        if payload_len <= 125:
            header = struct.pack('>BB', first_byte, payload_len)
        elif payload_len <= 65535:
            header = struct.pack('>BBH', first_byte, 126, payload_len)
        else:
            header = struct.pack('>BBQ', first_byte, 127, payload_len)

        return header + payload

    def _handle_client(self, client_socket, addr):
        """Обрабатывает клиента (HTTP или WebSocket)"""
        try:
            data = client_socket.recv(4096)
            if not data:
                client_socket.close()
                return

            request = self._parse_http_request(data)

            if self._is_websocket_request(request):
                self._handle_websocket(client_socket, addr, request, data)
            else:
                self._handle_http(client_socket, request, data)

        except Exception as e:
            print(f"[WARN] Ошибка в клиенте {addr}: {e}")
            try:
                client_socket.close()
            except:
                pass

    def _handle_http(self, client_socket, request: Dict[str, Any], first_data: bytes):
        """Обрабатывает HTTP запрос"""
        path = request.get('path', '/')
        response = self._serve_static_file(path)

        if response:
            client_socket.send(response)
        else:
            safe_path = html.escape(path)
            error_page = f"""
            <!DOCTYPE html>
            <html>
            <head><title>404 Not Found</title></head>
            <body>
                <h1>404 - Страница не найдена</h1>
                <p>Запрошенный путь: {safe_path}</p>
                <p><a href="/">Вернуться на главную</a></p>
            </body>
            </html>
            """
            self._send_http_response(client_socket, 404, 'Not Found', error_page)

        try:
            client_socket.close()
        except:
            pass

    def _handle_websocket(self, client_socket, addr, request: Dict[str, Any], first_data: bytes):
        """Обрабатывает WebSocket соединение"""
        try:
            key = request.get('headers', {}).get('sec-websocket-key')
            if not key:
                client_socket.close()
                return

            response = self._create_websocket_response(key)
            client_socket.send(response)

            print(f"[WS] WebSocket подключен: {addr}")

            self.clients.add(client_socket)
            self.equipment_manager.subscribe(client_socket)  # <-- ИСПРАВЛЕНО

            self._send_initial_state(client_socket)

            buffer = b''
            while self.running:
                try:
                    data = client_socket.recv(4096)
                    if not data:
                        break

                    buffer += data

                    while len(buffer) >= 2:
                        opcode, payload, frame_len = self._decode_websocket_frame(buffer)
                        if opcode is None:
                            break

                        buffer = buffer[frame_len:]

                        if opcode == 0x08:  # Close
                            close_frame = self._encode_websocket_frame(b'', 0x08)
                            client_socket.send(close_frame)
                            break

                        elif opcode == 0x01:  # Text
                            try:
                                message = json.loads(payload.decode('utf-8'))
                                self._process_command(message, client_socket)
                            except json.JSONDecodeError as e:
                                print(f"[WARN] Ошибка JSON: {e}")
                            except Exception as e:
                                print(f"[WARN] Ошибка обработки сообщения: {e}")

                except socket.error as e:
                    break
                except Exception as e:
                    print(f"[WARN] Ошибка в цикле WebSocket {addr}: {e}")
                    break

            self.clients.discard(client_socket)
            self.equipment_manager.unsubscribe(client_socket)  # <-- ИСПРАВЛЕНО
            client_socket.close()
            print(f"[TCP] WebSocket отключен: {addr}")

        except Exception as e:
            print(f"[WARN] Ошибка WebSocket {addr}: {e}")
            client_socket.close()

    def _send_initial_state(self, client_socket):
        """Отправляет начальное состояние новому клиенту"""
        motors = self.equipment_manager.get_all_motors()  # <-- ИСПРАВЛЕНО

        state = {
            'type': 'initial_state',
            'motors': motors,
            'timestamp': datetime.now().isoformat()
        }

        self._send_message(client_socket, state)
        print(f"[SEND] Отправлено начальное состояние: {len(motors)} двигателей")

    def _process_command(self, command: Dict[str, Any], client_socket):
        """Обрабатывает команду от оператора"""
        # Фронтенд может слать {command: ...} или {type: ...}
        cmd_type = command.get('command') or command.get('type')

        # refresh не требует motor_id
        if cmd_type == 'refresh':
            motors = self.equipment_manager.get_all_motors()
            self._send_message(client_socket, {
                'type': 'initial_state',
                'motors': motors,
                'timestamp': datetime.now().isoformat()
            })
            return

        if not cmd_type or 'motor_id' not in command:
            self._send_error(client_socket, "Невалидная команда: требуется command и motor_id")
            return

        motor_id = command['motor_id']

        valid_commands = ['start', 'stop', 'restart', 'maintenance']
        if cmd_type not in valid_commands:
            self._send_error(client_socket, f"Неизвестная команда: {cmd_type}")
            return

        print(f"[CMD] Команда: {cmd_type} для {motor_id} от {client_socket.getpeername()}")

        # Проверяем существование двигателя
        motor = self.equipment_manager.get_motor(motor_id)
        if not motor:
            self._send_error(client_socket, f"Двигатель {motor_id} не найден")
            return

        # Обрабатываем команды
        if cmd_type == 'start':
            success = self.equipment_manager.set_motor_status(motor_id, MotorStatus.RUNNING, 'start')
            message = f"[OK] {motor['name']} запущен"
        elif cmd_type == 'stop':
            success = self.equipment_manager.set_motor_status(motor_id, MotorStatus.STOPPED, 'stop')
            message = f"[STOP] {motor['name']} остановлен"
        elif cmd_type == 'restart':
            self.equipment_manager.set_motor_status(motor_id, MotorStatus.STOPPED, 'restart')
            import time
            time.sleep(0.5)
            success = self.equipment_manager.set_motor_status(motor_id, MotorStatus.RUNNING, 'restart')
            message = f"[RESTART] {motor['name']} перезапущен"
        elif cmd_type == 'maintenance':
            success = self.equipment_manager.set_motor_status(motor_id, MotorStatus.MAINTENANCE, 'maintenance')
            message = f"[TOOL] {motor['name']} переведен в режим обслуживания"
        else:
            self._send_error(client_socket, f"Неизвестная команда: {cmd_type}")
            return

        if success:
            response = {
                'type': 'command_response',
                'command': cmd_type,
                'motor_id': motor_id,
                'status': 'success',
                'message': message,
                'timestamp': datetime.now().isoformat()
            }
            self._send_message(client_socket, response)

            # Добавляем событие в журнал (через equipment_manager)
            # Это уже делается внутри set_motor_status
        else:
            self._send_error(client_socket, f"Ошибка выполнения команды для {motor_id}")

    def _send_message(self, client_socket, message: Dict[str, Any]):
        """Отправляет сообщение клиенту"""
        try:
            json_str = json.dumps(message, ensure_ascii=False)
            frame = self._encode_websocket_frame(json_str.encode('utf-8'))
            client_socket.send(frame)
        except Exception as e:
            print(f"[WARN] Ошибка отправки сообщения: {e}")

    def _send_error(self, client_socket, error_message: str):
        """Отправляет ошибку"""
        self._send_message(client_socket, {
            'type': 'error',
            'message': error_message,
            'timestamp': datetime.now().isoformat()
        })

    def broadcast(self, message: Dict[str, Any]):
        """Рассылает сообщение всем клиентам"""
        if not self.clients:
            return

        msg_type = message.get('type', 'unknown')
        if msg_type in ['motor_update', 'motor_status_changed', 'alarm']:
            motor_id = message.get('motor_id', 'unknown')
            print(f"[NET] Broadcast {msg_type} для {motor_id} -> {len(self.clients)} клиентов")

        to_remove = []
        json_str = json.dumps(message, ensure_ascii=False)
        frame = self._encode_websocket_frame(json_str.encode('utf-8'))

        for client in self.clients:
            try:
                client.send(frame)
            except Exception as e:
                print(f"[WARN] Ошибка отправки клиенту: {e}")
                to_remove.append(client)

        for client in to_remove:
            self.clients.discard(client)
            self.equipment_manager.unsubscribe(client)

    def start(self):
        """Запускает HTTP + WebSocket сервер"""
        self.running = True

        os.makedirs(self.static_dir, exist_ok=True)
        os.makedirs(os.path.join(self.static_dir, 'css'), exist_ok=True)
        os.makedirs(os.path.join(self.static_dir, 'js'), exist_ok=True)

        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server_socket.bind((self.host, self.port))
        self.server_socket.listen(10)

        print(f"[WS] HTTP + WebSocket сервер запущен на http://{self.host}:{self.port}")
        print(f"[DIR] Статика из папки: {self.static_dir}")
        print(f"[TCP] WebSocket доступен на: ws://{self.host}:{self.port}/ws\n")

        while self.running:
            try:
                client, addr = self.server_socket.accept()
                print(f"[NET] Новое соединение от {addr}")

                thread = threading.Thread(
                    target=self._handle_client,
                    args=(client, addr),
                    daemon=True
                )
                thread.start()

            except Exception as e:
                if self.running:
                    print(f"[FAIL] Ошибка в сервере: {e}")

    def stop(self):
        """Останавливает сервер"""
        self.running = False
        if self.server_socket:
            try:
                self.server_socket.close()
            except:
                pass

        for client in self.clients:
            try:
                client.close()
            except:
                pass
        self.clients.clear()