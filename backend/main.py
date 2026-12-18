import threading
import signal
import sys
import os
from datetime import datetime

from config import Config, BASE_DIR
from equipment_manager import EquipmentManager
from tcp_server import TCPSensorServer
from websocket_server import WebSocketServer


class ProductionDispatcher:
    def __init__(self):
        static_dir = os.path.join(BASE_DIR, 'static')
        os.makedirs(static_dir, exist_ok=True)
        os.makedirs(os.path.join(static_dir, 'css'), exist_ok=True)
        os.makedirs(os.path.join(static_dir, 'js'), exist_ok=True)
        os.makedirs(os.path.join(BASE_DIR, 'certs'), exist_ok=True)

        # Инициализация менеджера оборудования
        self.equipment_manager = EquipmentManager()

        # Инициализация серверов
        self.tcp_server = TCPSensorServer(self.equipment_manager)
        self.ws_server = WebSocketServer(self.equipment_manager)

        # Связываем колбэк: команды от EquipmentManager → TCP серверу (для симулятора)
        self.equipment_manager.set_command_callback(self.tcp_server.send_command)

        self.running = False

    def start(self):
        self.running = True

        print("\n" + "=" * 70)
        print("[FACTORY] PROIZVODSTVENNIY DISPETCHER v2.0")
        print("=" * 70)
        print(f"[START] Zapusk: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"[DB] BD: {Config.DB_PATH}")
        print("=" * 70 + "\n")

        # Запускаем TCP сервер
        tcp_thread = threading.Thread(target=self.tcp_server.start, daemon=True)
        tcp_thread.start()

        # Запускаем WebSocket сервер (блокирующий)
        try:
            self.ws_server.start()
        except KeyboardInterrupt:
            self.stop()

    def stop(self):
        self.running = False
        print("\n[STOP] Ostanovka sistemy...")
        self.tcp_server.stop()
        self.ws_server.stop()
        print("[OK] Sistema ostanovlena")


def _signal_handler(signum, frame):
    """Корректно останавливает серверы при Ctrl+C"""
    dispatcher.stop()
    sys.exit(0)


if __name__ == "__main__":
    dispatcher = ProductionDispatcher()
    signal.signal(signal.SIGINT, _signal_handler)
    dispatcher.start()