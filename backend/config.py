
import os

# Каталог бэкенда — все пути строятся относительно него,
# чтобы сервер можно было запускать из любого рабочего каталога
BASE_DIR = os.path.dirname(os.path.abspath(__file__))


class Config:
    # TCP сервер для датчиков
    TCP_HOST = '0.0.0.0'
    TCP_PORT = 8443

    # WebSocket сервер
    WS_HOST = '0.0.0.0'
    WS_PORT = 8000

    # SSL
    CERT_FILE = os.path.join(BASE_DIR, 'certs', 'server.crt')
    KEY_FILE = os.path.join(BASE_DIR, 'certs', 'server.key')

    # База данных
    DB_PATH = os.path.join(BASE_DIR, 'production.db')
    DB_ENABLED = True

    # Настройки хранения
    MAX_HISTORY_SIZE = 1000
    BATCH_SIZE = 100

    # ============================================================
    # КОНФИГУРАЦИЯ ОБОРУДОВАНИЯ
    # ============================================================

    # Типы оборудования и их иконки
    EQUIPMENT_TYPES = {
        'motor': {'name': 'Двигатель', 'icon': '🔧', 'color': '#3b82f6'},
        'furnace': {'name': 'Печь', 'icon': '🔥', 'color': '#ef4444'},
        'compressor': {'name': 'Компрессор', 'icon': '🌀', 'color': '#22c55e'},
        'conveyor': {'name': 'Конвейер', 'icon': '📦', 'color': '#eab308'},
        'pump': {'name': 'Насос', 'icon': '💧', 'color': '#06b6d4'},
        'generator': {'name': 'Генератор', 'icon': '💡', 'color': '#8b5cf6'}
    }

    # Полная конфигурация оборудования по цехам
    EQUIPMENT = {
        # ========== ЦЕХ №1 (Линия A) ==========
        'motor_101': {
            'name': 'Двигатель M-101',
            'type': 'motor',
            'workshop': 'Цех №1',
            'line': 'Линия A',
            'description': 'Асинхронный двигатель 250кВт',
            'sensors': {
                'temperature_winding': {'min': 20, 'max': 85, 'unit': '°C', 'critical': 95, 'label': 'Темп. обмотки'},
                'temperature_bearing': {'min': 15, 'max': 65, 'unit': '°C', 'critical': 75, 'label': 'Темп. подшип.'},
                'speed': {'min': 100, 'max': 1500, 'unit': 'RPM', 'critical': 1600, 'label': 'Обороты'},
                'current': {'min': 0, 'max': 400, 'unit': 'A', 'critical': 450, 'label': 'Ток'},
                'vibration': {'min': 0, 'max': 5, 'unit': 'mm/s', 'critical': 7, 'label': 'Вибрация'}
            }
        },
        'motor_102': {
            'name': 'Двигатель M-102',
            'type': 'motor',
            'workshop': 'Цех №1',
            'line': 'Линия A',
            'description': 'Синхронный двигатель 160кВт',
            'sensors': {
                'temperature_winding': {'min': 20, 'max': 75, 'unit': '°C', 'critical': 85, 'label': 'Темп. обмотки'},
                'speed': {'min': 100, 'max': 1200, 'unit': 'RPM', 'critical': 1300, 'label': 'Обороты'},
                'current': {'min': 0, 'max': 250, 'unit': 'A', 'critical': 280, 'label': 'Ток'},
                'voltage': {'min': 350, 'max': 420, 'unit': 'V', 'critical': 440, 'label': 'Напряжение'}
            }
        },
        'furnace_101': {
            'name': 'Печь P-101',
            'type': 'furnace',
            'workshop': 'Цех №1',
            'line': 'Линия A',
            'description': 'Индукционная печь 500кВт',
            'sensors': {
                'temperature': {'min': 100, 'max': 1200, 'unit': '°C', 'critical': 1300, 'label': 'Температура'},
                'power': {'min': 0, 'max': 500, 'unit': 'kW', 'critical': 550, 'label': 'Мощность'},
                'pressure': {'min': 0, 'max': 2.5, 'unit': 'MPa', 'critical': 3.0, 'label': 'Давление'}
            }
        },
        'compressor_101': {
            'name': 'Компрессор C-101',
            'type': 'compressor',
            'workshop': 'Цех №1',
            'line': 'Линия A',
            'description': 'Центробежный компрессор',
            'sensors': {
                'pressure': {'min': 0.5, 'max': 6.0, 'unit': 'MPa', 'critical': 7.0, 'label': 'Давление'},
                'temperature': {'min': 15, 'max': 80, 'unit': '°C', 'critical': 90, 'label': 'Температура'},
                'speed': {'min': 500, 'max': 3000, 'unit': 'RPM', 'critical': 3200, 'label': 'Обороты'}
            }
        },
        'conveyor_101': {
            'name': 'Конвейер K-101',
            'type': 'conveyor',
            'workshop': 'Цех №1',
            'line': 'Линия A',
            'description': 'Ленточный конвейер 50м',
            'sensors': {
                'speed': {'min': 0, 'max': 2.5, 'unit': 'm/s', 'critical': 3.0, 'label': 'Скорость'},
                'load': {'min': 0, 'max': 100, 'unit': '%', 'critical': 95, 'label': 'Загрузка'}
            }
        },

        # ========== ЦЕХ №2 (Линия B) ==========
        'motor_201': {
            'name': 'Двигатель M-201',
            'type': 'motor',
            'workshop': 'Цех №2',
            'line': 'Линия B',
            'description': 'Высоковольтный двигатель 800кВт',
            'sensors': {
                'temperature_winding': {'min': 15, 'max': 80, 'unit': '°C', 'critical': 90, 'label': 'Темп. обмотки'},
                'temperature_bearing': {'min': 10, 'max': 55, 'unit': '°C', 'critical': 65, 'label': 'Темп. подшип.'},
                'speed': {'min': 50, 'max': 1000, 'unit': 'RPM', 'critical': 1100, 'label': 'Обороты'},
                'current': {'min': 0, 'max': 1200, 'unit': 'A', 'critical': 1300, 'label': 'Ток'},
                'vibration': {'min': 0, 'max': 4, 'unit': 'mm/s', 'critical': 6, 'label': 'Вибрация'}
            }
        },
        'furnace_201': {
            'name': 'Печь P-201',
            'type': 'furnace',
            'workshop': 'Цех №2',
            'line': 'Линия B',
            'description': 'Плазменная печь 1МВт',
            'sensors': {
                'temperature': {'min': 200, 'max': 1800, 'unit': '°C', 'critical': 2000, 'label': 'Температура'},
                'power': {'min': 0, 'max': 1000, 'unit': 'kW', 'critical': 1100, 'label': 'Мощность'},
                'pressure': {'min': 0, 'max': 5.0, 'unit': 'MPa', 'critical': 5.5, 'label': 'Давление'}
            }
        },
        'compressor_201': {
            'name': 'Компрессор C-201',
            'type': 'compressor',
            'workshop': 'Цех №2',
            'line': 'Линия B',
            'description': 'Винтовой компрессор',
            'sensors': {
                'pressure': {'min': 0.8, 'max': 8.0, 'unit': 'MPa', 'critical': 9.0, 'label': 'Давление'},
                'temperature': {'min': 20, 'max': 90, 'unit': '°C', 'critical': 100, 'label': 'Температура'},
                'speed': {'min': 300, 'max': 2500, 'unit': 'RPM', 'critical': 2700, 'label': 'Обороты'}
            }
        },
        'conveyor_201': {
            'name': 'Конвейер K-201',
            'type': 'conveyor',
            'workshop': 'Цех №2',
            'line': 'Линия B',
            'description': 'Роликовый конвейер 80м',
            'sensors': {
                'speed': {'min': 0, 'max': 3.0, 'unit': 'm/s', 'critical': 3.5, 'label': 'Скорость'},
                'load': {'min': 0, 'max': 100, 'unit': '%', 'critical': 90, 'label': 'Загрузка'}
            }
        },
        'pump_201': {
            'name': 'Насос N-201',
            'type': 'pump',
            'workshop': 'Цех №2',
            'line': 'Линия B',
            'description': 'Центробежный насос 150кВт',
            'sensors': {
                'pressure': {'min': 0.2, 'max': 4.0, 'unit': 'MPa', 'critical': 4.5, 'label': 'Давление'},
                'flow': {'min': 0, 'max': 200, 'unit': 'm³/h', 'critical': 220, 'label': 'Расход'},
                'temperature': {'min': 10, 'max': 70, 'unit': '°C', 'critical': 80, 'label': 'Температура'}
            }
        },

        # ========== ЦЕХ №3 (Линия C) ==========
        'motor_301': {
            'name': 'Двигатель M-301',
            'type': 'motor',
            'workshop': 'Цех №3',
            'line': 'Линия C',
            'description': 'Двигатель постоянного тока 200кВт',
            'sensors': {
                'temperature_winding': {'min': 20, 'max': 70, 'unit': '°C', 'critical': 80, 'label': 'Темп. обмотки'},
                'speed': {'min': 50, 'max': 800, 'unit': 'RPM', 'critical': 900, 'label': 'Обороты'},
                'current': {'min': 0, 'max': 500, 'unit': 'A', 'critical': 550, 'label': 'Ток'},
                'voltage': {'min': 200, 'max': 280, 'unit': 'V', 'critical': 300, 'label': 'Напряжение'}
            }
        },
        'furnace_301': {
            'name': 'Печь P-301',
            'type': 'furnace',
            'workshop': 'Цех №3',
            'line': 'Линия C',
            'description': 'Электродуговая печь 800кВт',
            'sensors': {
                'temperature': {'min': 150, 'max': 1500, 'unit': '°C', 'critical': 1600, 'label': 'Температура'},
                'power': {'min': 0, 'max': 800, 'unit': 'kW', 'critical': 850, 'label': 'Мощность'},
                'pressure': {'min': 0, 'max': 3.0, 'unit': 'MPa', 'critical': 3.5, 'label': 'Давление'}
            }
        },
        'compressor_301': {
            'name': 'Компрессор C-301',
            'type': 'compressor',
            'workshop': 'Цех №3',
            'line': 'Линия C',
            'description': 'Поршневой компрессор',
            'sensors': {
                'pressure': {'min': 1.0, 'max': 10.0, 'unit': 'MPa', 'critical': 11.0, 'label': 'Давление'},
                'temperature': {'min': 25, 'max': 100, 'unit': '°C', 'critical': 110, 'label': 'Температура'},
                'speed': {'min': 200, 'max': 2000, 'unit': 'RPM', 'critical': 2200, 'label': 'Обороты'}
            }
        },
        'conveyor_301': {
            'name': 'Конвейер K-301',
            'type': 'conveyor',
            'workshop': 'Цех №3',
            'line': 'Линия C',
            'description': 'Цепной конвейер 60м',
            'sensors': {
                'speed': {'min': 0, 'max': 2.0, 'unit': 'm/s', 'critical': 2.5, 'label': 'Скорость'},
                'load': {'min': 0, 'max': 100, 'unit': '%', 'critical': 85, 'label': 'Загрузка'}
            }
        },
        'generator_301': {
            'name': 'Генератор G-301',
            'type': 'generator',
            'workshop': 'Цех №3',
            'line': 'Линия C',
            'description': 'Дизельный генератор 500кВт',
            'sensors': {
                'temperature': {'min': 30, 'max': 95, 'unit': '°C', 'critical': 105, 'label': 'Температура'},
                'power': {'min': 0, 'max': 500, 'unit': 'kW', 'critical': 550, 'label': 'Мощность'},
                'speed': {'min': 500, 'max': 1500, 'unit': 'RPM', 'critical': 1600, 'label': 'Обороты'},
                'voltage': {'min': 350, 'max': 400, 'unit': 'V', 'critical': 420, 'label': 'Напряжение'}
            }
        }
    }