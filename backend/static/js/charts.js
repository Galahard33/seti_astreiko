class MotorChartManager {
    constructor(canvasId) {
        this.canvas = document.getElementById(canvasId);
        if (!this.canvas) return;

        this.chart = null;
        this.data = {};
        this.labels = [];
        this.maxPoints = 30;
        this.currentMotor = 'all';
        this.filteredMotorIds = [];
        this.colors = {};

        this.initChart();
    }

    initChart() {
        const ctx = this.canvas.getContext('2d');

        if (typeof Chart === 'undefined') {
            console.error('Chart.js не загружен — график недоступен, оборудование продолжит отображаться');
            this.chart = null;
            return;
        }

        this.chart = new Chart(ctx, {
            type: 'line',
            data: {
                labels: [],
                datasets: []
            },
            options: {
                responsive: true,
                maintainAspectRatio: true,
                animation: {
                    duration: 200
                },
                plugins: {
                    legend: {
                        display: true,
                        position: 'top',
                        labels: {
                            font: { size: 11 },
                            boxWidth: 12,
                            padding: 10
                        }
                    }
                },
                scales: {
                    x: {
                        display: true,
                        title: {
                            display: true,
                            text: 'Время',
                            font: { size: 11 }
                        },
                        ticks: {
                            maxTicksLimit: 10,
                            font: { size: 10 }
                        }
                    },
                    y: {
                        display: true,
                        title: {
                            display: true,
                            text: 'Значение',
                            font: { size: 11 }
                        },
                        beginAtZero: true
                    }
                }
            }
        });
    }

    /**
     * Обновляет кнопки выбора оборудования над графиком
     * на основе отфильтрованного списка.
     * Перестраивает кнопки ТОЛЬКО когда меняется состав фильтра,
     * а не на каждый приход данных.
     */
    updateControls(filteredMotors) {
        const container = document.getElementById('chartControls');
        if (!container) return;

        const newMotorIds = Object.keys(filteredMotors).sort();
        const prevMotorIds = this.filteredMotorIds.sort();

        // Проверяем, изменился ли состав фильтра
        const idsChanged = JSON.stringify(newMotorIds) !== JSON.stringify(prevMotorIds);
        this.filteredMotorIds = newMotorIds;

        if (!idsChanged) {
            // Состав не изменился — только обновляем имена и активную кнопку
            this.filteredMotorIds.forEach(id => {
                const btn = container.querySelector(`[data-motor="${CSS.escape(id)}"]`);
                if (btn && filteredMotors[id]) {
                    btn.textContent = `${filteredMotors[id].type_icon || '🔧'} ${filteredMotors[id].name || id}`;
                }
            });
            return;
        }

        // Состав фильтра изменился — перестраиваем кнопки
        container.innerHTML = '';

        // Кнопка "Все"
        const allBtn = document.createElement('button');
        allBtn.className = 'btn btn-sm btn-outline active';
        allBtn.dataset.motor = 'all';
        allBtn.textContent = '📊 Все';
        allBtn.addEventListener('click', () => this._onChartButtonClick('all'));
        container.appendChild(allBtn);

        // Кнопки для каждого оборудования
        this.filteredMotorIds.forEach(id => {
            const motor = filteredMotors[id];
            const btn = document.createElement('button');
            btn.className = 'btn btn-sm btn-outline';
            btn.dataset.motor = id;
            btn.textContent = `${motor.type_icon || '🔧'} ${motor.name || id}`;
            btn.addEventListener('click', () => this._onChartButtonClick(id));
            container.appendChild(btn);
        });

        // Сбрасываем на "Все" при смене фильтра
        this.currentMotor = 'all';
        this.clear();
        if (window.dashboardManager) {
            window.dashboardManager.redrawChart();
        }
    }

    _onChartButtonClick(motorId) {
        const container = document.getElementById('chartControls');
        if (!container) return;

        container.querySelectorAll('[data-motor]').forEach(b => b.classList.remove('active'));
        const btn = container.querySelector(`[data-motor="${CSS.escape(motorId)}"]`);
        if (btn) btn.classList.add('active');

        this.currentMotor = motorId;
        this.clear();
        if (window.dashboardManager) {
            window.dashboardManager.redrawChart();
        }
    }

    getColor(motorId, sensorType) {
        const key = `${motorId}_${sensorType}`;
        if (!this.colors[key]) {
            // Генерируем цвет на основе хеша motorId + sensorType
            let hash = 0;
            const str = key;
            for (let i = 0; i < str.length; i++) {
                hash = str.charCodeAt(i) + ((hash << 5) - hash);
            }
            const hue = Math.abs(hash % 360);
            this.colors[key] = `hsl(${hue}, 65%, 50%)`;
        }
        return this.colors[key];
    }

    getSensorLabel(sensorType) {
        const labels = {
            'temperature': '🌡️ Температура',
            'temperature_winding': '🌡️ Темп. обмотки',
            'temperature_bearing': '🌡️ Темп. подшип.',
            'pressure': '💨 Давление',
            'speed': '⚡ Обороты',
            'current': '⚡ Ток',
            'vibration': '📳 Вибрация',
            'power': '⚡ Мощность',
            'voltage': '⚡ Напряжение',
            'flow': '💧 Расход',
            'load': '📦 Загрузка'
        };
        return labels[sensorType] || sensorType;
    }

    /**
     * Обновляет данные графика на основе переданных двигателей
     * и текущего фильтра (currentMotor)
     */
    updateData(motors) {
        const now = new Date();
        const timeStr = now.toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit', second: '2-digit' });

        // Добавляем метку времени
        this.labels.push(timeStr);
        if (this.labels.length > this.maxPoints) {
            this.labels.shift();
        }

        // Какие двигатели показывать?
        let motorIds;
        if (this.currentMotor === 'all') {
            // Показываем все отфильтрованные
            motorIds = Object.keys(motors);
        } else {
            // Показываем только выбранный
            motorIds = [this.currentMotor];
        }

        // Обновляем данные для каждого двигателя
        motorIds.forEach(motorId => {
            const motor = motors[motorId];
            if (!motor) return;

            if (!this.data[motorId]) {
                this.data[motorId] = {};
            }

            // Обновляем каждый датчик
            if (motor.sensors) {
                Object.keys(motor.sensors).forEach(sensorType => {
                    const sensor = motor.sensors[sensorType];
                    if (!this.data[motorId][sensorType]) {
                        this.data[motorId][sensorType] = [];
                    }
                    this.data[motorId][sensorType].push(sensor.value);
                    if (this.data[motorId][sensorType].length > this.maxPoints) {
                        this.data[motorId][sensorType].shift();
                    }
                });
            }
        });

        this.updateChart(motors);
    }

    updateChart(motors) {
        if (!this.chart) return;

        this.chart.data.labels = this.labels;

        const datasets = [];

        // Какие двигатели показывать?
        let motorIds;
        if (this.currentMotor === 'all') {
            motorIds = Object.keys(motors);
        } else {
            motorIds = [this.currentMotor];
        }

        motorIds.forEach(motorId => {
            const motor = motors[motorId];
            if (!motor) return;
            const motorData = this.data[motorId];
            if (!motorData) return;

            // Для каждого датчика создаём отдельную линию
            Object.keys(motorData).forEach(sensorType => {
                const values = motorData[sensorType] || [];
                if (values.length === 0) return;

                const label = `${motor.name || motorId} — ${this.getSensorLabel(sensorType)}`;

                datasets.push({
                    label: label,
                    data: values,
                    borderColor: this.getColor(motorId, sensorType),
                    backgroundColor: this.getColor(motorId, sensorType) + '20',
                    borderWidth: 2,
                    pointRadius: 2,
                    tension: 0.3,
                    fill: false
                });
            });
        });

        this.chart.data.datasets = datasets;
        this.chart.update('none');
    }

    setFilter(motorId) {
        this.currentMotor = motorId;
        this.clear();
    }

    clear() {
        this.data = {};
        this.labels = [];
        if (this.chart) {
            this.chart.data.datasets = [];
            this.chart.update('none');
        }
    }
}