class DashboardManager {
    constructor() {
        this.motorsData = {};
        this.events = [];
        this.filteredMotors = {};
        this.chartManager = null;
        this.selectedMotor = null;
        this._motorCards = {};

        this.init();
    }

    init() {
        try {
            this.chartManager = new MotorChartManager('motorChart');
        } catch (e) {
            console.error('Ошибка инициализации графика:', e);
            this.chartManager = null;
        }

        // Обработчики фильтров
        document.getElementById('filterWorkshop').addEventListener('change', () => this.applyFilters());
        document.getElementById('filterLine').addEventListener('change', () => this.applyFilters());
        document.getElementById('filterStatus').addEventListener('change', () => this.applyFilters());
        document.getElementById('filterType').addEventListener('change', () => this.applyFilters());
        document.getElementById('refreshBtn').addEventListener('click', () => this.refresh());

        // Обработчики событий
        document.getElementById('clearEventsBtn').addEventListener('click', () => this.clearEvents());
        document.getElementById('exportEventsBtn').addEventListener('click', () => this.exportEvents());
    }

    updateMotors(motors) {
        this.motorsData = motors;
        this.applyFilters();
        this.updateStats(motors);
        this.updateLastUpdate();
    }

    /**
     * Обновляет данные графика на основе отфильтрованного списка
     */
    redrawChart() {
        if (!this.chartManager) return;

        // Если выбран конкретный двигатель — показываем только его
        if (this.chartManager.currentMotor !== 'all') {
            const singleMotor = {};
            if (this.motorsData[this.chartManager.currentMotor]) {
                singleMotor[this.chartManager.currentMotor] = this.motorsData[this.chartManager.currentMotor];
            }
            this.chartManager.updateData(singleMotor);
        } else {
            // Иначе — все отфильтрованные
            this.chartManager.updateData(this.filteredMotors);
        }
    }

    updateStats(motors) {
        const total = Object.keys(motors).length;
        let running = 0, stopped = 0, error = 0, maintenance = 0;

        Object.values(motors).forEach(m => {
            const status = m.status || 'stopped';
            if (status === 'running') running++;
            else if (status === 'stopped') stopped++;
            else if (status === 'error') error++;
            else if (status === 'maintenance') maintenance++;
        });

        document.getElementById('totalMotors').textContent = total;
        document.getElementById('runningMotors').textContent = running;
        document.getElementById('stoppedMotors').textContent = stopped;
        document.getElementById('errorMotors').textContent = error;
        document.getElementById('maintenanceMotors').textContent = maintenance;
        document.getElementById('motorCount').textContent = `Оборудования: ${total}`;
    }

    applyFilters() {
        const workshop = document.getElementById('filterWorkshop').value;
        const line = document.getElementById('filterLine').value;
        const status = document.getElementById('filterStatus').value;
        const type = document.getElementById('filterType').value;

        this.filteredMotors = {};

        Object.keys(this.motorsData).forEach(id => {
            const motor = this.motorsData[id];

            if (status !== 'all' && motor.status !== status) return;
            if (workshop !== 'all' && motor.workshop !== workshop) return;
            if (line !== 'all' && motor.line !== line) return;
            if (type !== 'all' && motor.type !== type) return;

            this.filteredMotors[id] = motor;
        });

        // Обновляем список оборудования
        this.renderMotors(this.filteredMotors);

        // Обновляем кнопки графика
        if (this.chartManager) {
            this.chartManager.updateControls(this.filteredMotors);
            // Перерисовываем график с отфильтрованными данными
            this.redrawChart();
        }
    }

    renderMotors(motors) {
        const grid = document.getElementById('motorsGrid');

        if (Object.keys(motors).length === 0) {
            grid.innerHTML = '<div class="motor-card" style="grid-column: 1/-1; text-align: center; color: #888;">Нет оборудования по заданным фильтрам</div>';
            this._motorCards = {};
            return;
        }

        // Удаляем карточки, которых больше нет в фильтре
        Object.keys(this._motorCards).forEach(id => {
            if (!motors[id]) {
                const card = this._motorCards[id];
                if (card && card.parentNode) {
                    card.parentNode.removeChild(card);
                }
                delete this._motorCards[id];
            }
        });

        // Создаём новые карточки и обновляем существующие на месте
        Object.keys(motors).forEach(id => {
            const motor = motors[id];
            let card = this._motorCards[id];
            if (!card) {
                card = this.createMotorCard(motor);
                this._motorCards[id] = card;
                grid.appendChild(card);
            } else {
                this.updateMotorCard(card, motor);
            }
        });
    }

    createMotorCard(motor) {
        const card = document.createElement('div');
        card.className = `motor-card status-${motor.status}`;

        const statusMap = {
            'running': '🟢 Работает',
            'stopped': '🟡 Остановлен',
            'error': '🔴 Ошибка',
            'maintenance': '🔧 Обслуживание'
        };

        // Иконка типа оборудования
        const icon = motor.type_icon || '🔧';
        const typeName = motor.type_name || 'Оборудование';

        // Собираем датчики
        let sensorsHtml = '';
        if (motor.sensors) {
            Object.keys(motor.sensors).forEach(sensorType => {
                const sensor = motor.sensors[sensorType];
                const valueClass = this.getValueClass(sensorType, sensor.value, sensor);
                const label = sensor.label || sensorType;
                sensorsHtml += `
                    <div class="sensor-item">
                        <span class="sensor-label">${label}</span>
                        <span class="sensor-value ${valueClass}" data-sensor="${sensorType}">${sensor.value}</span>
                        <span class="sensor-unit">${sensor.unit}</span>
                    </div>
                `;
            });
        }

        // Кнопки управления на карточке
        const actionsHtml = this.buildActionsHtml(motor);

        card.innerHTML = `
            <div class="motor-top">
                <div class="motor-info">
                    <div class="motor-name">
                        <span style="font-size: 20px;">${icon}</span>
                        ${motor.name}
                    </div>
                    <div class="motor-id">${typeName} • ID: ${motor.motor_id}</div>
                    <div class="motor-location">${motor.workshop} • ${motor.line}</div>
                    ${motor.description ? `<div class="motor-type">${motor.description}</div>` : ''}
                </div>
                <div class="motor-sensors">
                    ${sensorsHtml}
                </div>
                <div style="text-align: right;">
                    <span class="motor-status-badge ${motor.status}">${statusMap[motor.status] || motor.status}</span>
                    <div class="motor-time">⏱️ ${new Date(motor.last_update).toLocaleTimeString('ru-RU')}</div>
                </div>
            </div>
            <div class="motor-actions">
                ${actionsHtml}
            </div>
        `;

        return card;
    }

    updateMotorCard(card, motor) {
        // Цвет рамки по статусу
        card.className = `motor-card status-${motor.status}`;

        // Бейдж статуса
        const statusMap = {
            'running': '🟢 Работает',
            'stopped': '🟡 Остановлен',
            'error': '🔴 Ошибка',
            'maintenance': '🔧 Обслуживание'
        };
        const badge = card.querySelector('.motor-status-badge');
        if (badge) {
            badge.className = `motor-status-badge ${motor.status}`;
            badge.textContent = statusMap[motor.status] || motor.status;
        }

        // Время последнего обновления
        const time = card.querySelector('.motor-time');
        if (time) {
            time.textContent = `⏱️ ${new Date(motor.last_update).toLocaleTimeString('ru-RU')}`;
        }

        // Значения датчиков — обновляем только изменившиеся
        if (motor.sensors) {
            Object.keys(motor.sensors).forEach(sensorType => {
                const sensor = motor.sensors[sensorType];
                const valueEl = card.querySelector(`[data-sensor="${sensorType}"]`);
                if (valueEl) {
                    valueEl.textContent = sensor.value;
                    valueEl.className = `sensor-value ${this.getValueClass(sensorType, sensor.value, sensor)}`;
                }
            });
        }

        // Кнопки — обновляем доступность по статусу
        const disabledMap = {
            'start': motor.status === 'running',
            'stop': motor.status === 'stopped',
            'restart': motor.status === 'error',
            'maintenance': motor.status === 'maintenance'
        };
        card.querySelectorAll('[data-cmd]').forEach(btn => {
            btn.disabled = disabledMap[btn.dataset.cmd] || false;
        });
    }

    buildActionsHtml(motor) {
        const status = motor.status;
        const buttons = [
            { cmd: 'start', label: '▶️ Запустить', cls: 'btn-success', disabled: status === 'running' },
            { cmd: 'stop', label: '⏹️ Остановить', cls: 'btn-danger', disabled: status === 'stopped' },
            { cmd: 'restart', label: '🔄 Перезапуск', cls: 'btn-warning', disabled: status === 'error' },
            { cmd: 'maintenance', label: '🔧 Обслуживание', cls: 'btn-info', disabled: status === 'maintenance' }
        ];

        return buttons.map(b => {
            const disabled = b.disabled ? 'disabled' : '';
            return `<button class="btn btn-sm ${b.cls}" data-cmd="${b.cmd}" data-motor="${motor.motor_id}" ${disabled}>${b.label}</button>`;
        }).join('');
    }

    getValueClass(sensorType, value, sensor) {
        // Пороги приходят с сервера из конфигурации оборудования
        const critical = sensor && sensor.critical;
        const max = sensor && sensor.max;

        if (critical !== undefined && value >= critical) return 'critical';
        if (max !== undefined && value >= max) return 'warning';
        return 'normal';
    }

    getSensorLabel(sensorType) {
        const labels = {
            'temperature': '🌡️ Темп.',
            'pressure': '💨 Давл.',
            'speed': '⚡ Об/мин'
        };
        return labels[sensorType] || sensorType;
    }

    updateEvents(events) {
        this.events = events || [];
        this.renderEvents(this.events);

        // Обновляем статистику аварий
        let critical = 0;
        this.events.forEach(e => {
            if (e.severity === 'critical') critical++;
        });
        document.getElementById('criticalEvents').textContent = critical;
    }

    renderEvents(events) {
        const tbody = document.getElementById('eventsBody');
        tbody.innerHTML = '';

        if (!events || events.length === 0) {
            tbody.innerHTML = '<tr><td colspan="6" style="text-align: center; color: #888;">Нет событий</td></tr>';
            return;
        }

        events.slice(0, 50).forEach(event => {
            const tr = document.createElement('tr');

            const severityMap = {
                'critical': '🔴 Критическая',
                'warning': '🟡 Предупреждение',
                'info': '🔵 Информация'
            };

            const ackStatus = event.acknowledged ? '✅ Подтверждено' : '⏳ Ожидает';

            // Получаем имя оборудования
            const motorName = this.motorsData[event.sensor_id]?.name || event.sensor_id;
            const motorIcon = this.motorsData[event.sensor_id]?.type_icon || '';

            tr.innerHTML = `
                <td>${new Date(event.timestamp).toLocaleTimeString('ru-RU')}</td>
                <td><strong>${motorIcon} ${motorName}</strong></td>
                <td>${event.event_type || 'alarm'}</td>
                <td>${event.message}</td>
                <td><span class="severity-badge severity-${event.severity}">${severityMap[event.severity] || event.severity}</span></td>
                <td class="event-ack">${ackStatus}</td>
            `;

            tbody.appendChild(tr);
        });
    }

    clearEvents() {
        this.events = [];
        this.renderEvents([]);
        document.getElementById('criticalEvents').textContent = '0';
    }

    exportEvents() {
        if (!this.events || this.events.length === 0) {
            alert('Нет событий для экспорта');
            return;
        }

        let csv = 'Время,Оборудование,Тип,Сообщение,Важность,Статус\n';
        this.events.forEach(e => {
            const motorName = this.motorsData[e.sensor_id]?.name || e.sensor_id;
            csv += `${e.timestamp},${motorName},${e.event_type||'alarm'},${e.message},${e.severity},${e.acknowledged?'Подтверждено':'Ожидает'}\n`;
        });

        const blob = new Blob(['\uFEFF' + csv], { type: 'text/csv;charset=utf-8' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `events_${new Date().toISOString().slice(0,10)}.csv`;
        a.click();
        URL.revokeObjectURL(url);
    }

    refresh() {
        if (window.wsClient && window.wsClient.isConnected) {
            window.wsClient.send({ command: 'refresh' });
            document.getElementById('refreshBtn').textContent = '⏳ Обновление...';
            setTimeout(() => {
                document.getElementById('refreshBtn').textContent = '🔄 Обновить';
            }, 1000);
        }
    }

    updateLastUpdate() {
        const now = new Date();
        document.getElementById('lastUpdate').textContent = `Обновлено: ${now.toLocaleTimeString('ru-RU')}`;
    }
}