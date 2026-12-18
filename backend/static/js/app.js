window.motorsData = {};
window.dashboardManager = null;
window.wsClient = null;
window.controlManager = null;

document.addEventListener('DOMContentLoaded', function() {
    console.log('🏭 Производственный диспетчер v2.0 инициализируется...');

    window.dashboardManager = new DashboardManager();
    window.controlManager = new ControlManager();

    const wsUrl = `ws://${window.location.hostname}:8000/ws`;
    window.wsClient = new WebSocketClient(wsUrl);

    window.wsClient.onMessage((data) => {
        switch(data.type) {
            case 'initial_state':
                if (data.motors) {
                    window.motorsData = data.motors;
                    window.dashboardManager.updateMotors(data.motors);
                }
                window.dashboardManager.updateLastUpdate();
                break;

            case 'motor_update':
                if (data.data) {
                    const motorId = data.motor_id;
                    window.motorsData[motorId] = data.data;
                    window.dashboardManager.updateMotors(window.motorsData);
                    window.dashboardManager.updateLastUpdate();
                }
                break;

            case 'motor_status_changed':
                if (data.data) {
                    const motorId = data.motor_id;
                    window.motorsData[motorId] = data.data;
                    window.dashboardManager.updateMotors(window.motorsData);
                    window.dashboardManager.updateLastUpdate();

                    // Показываем уведомление
                    const statusMap = {
                        'running': '▶️ запущен',
                        'stopped': '⏹️ остановлен',
                        'error': '🔴 в ошибке',
                        'maintenance': '🔧 в обслуживании'
                    };
                    const message = `🔄 ${data.data.name} ${statusMap[data.new_status] || data.new_status}`;
                    console.log(message);
                }
                break;

            case 'event':
            case 'alarm':
                if (data.data) {
                    window.dashboardManager.events.unshift(data.data);
                    if (window.dashboardManager.events.length > 100) {
                        window.dashboardManager.events.pop();
                    }
                    window.dashboardManager.updateEvents(window.dashboardManager.events);

                    // Звуковое оповещение при критической аварии
                    if (data.data.severity === 'critical') {
                        console.log('🚨 КРИТИЧЕСКАЯ АВАРИЯ!');
                    }
                }
                break;

            case 'command_response':
                if (window.controlManager) {
                    if (data.status === 'success') {
                        window.controlManager.showToast(`✅ ${data.message}`, 'success');
                    } else {
                        window.controlManager.showToast(`❌ ${data.message || 'Ошибка выполнения команды'}`, 'error');
                    }
                }
                break;

            case 'error':
                console.error('❌ Ошибка сервера:', data.message);
                if (window.controlManager) {
                    window.controlManager.showToast(`❌ ${data.message}`, 'error');
                }
                break;

            default:
                console.log('📨 Получено сообщение:', data);
        }
    });

    window.wsClient.onConnect(() => {
        console.log('✅ Подключено к серверу');
        document.getElementById('connectionStatus').innerHTML = '<span class="dot online"></span> Подключено';
    });

    window.wsClient.onDisconnect(() => {
        console.log('⚠️ Отключено от сервера');
        document.getElementById('connectionStatus').innerHTML = '<span class="dot offline"></span> Отключено';
    });

    window.wsClient.connect();

    setInterval(() => {
        if (window.dashboardManager) {
            window.dashboardManager.updateLastUpdate();
        }
    }, 10000);

    console.log('✅ Приложение инициализировано');
});

window.sendCommand = function(command, motorId, params = {}) {
    if (!window.wsClient || !window.wsClient.isConnected) {
        console.error('❌ Нет соединения с сервером');
        return false;
    }

    const message = {
        command: command,
        motor_id: motorId,
        params: params
    };

    return window.wsClient.send(message);
};

window.getState = function() {
    console.log('📊 Текущее состояние оборудования:', window.motorsData);
    console.log('📋 События:', window.dashboardManager ? window.dashboardManager.events : []);
};