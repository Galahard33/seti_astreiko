class ControlManager {
    constructor() {
        this.init();
    }

    init() {
        // Кнопки команд находятся на карточках оборудования (см. dashboard.js)
        document.addEventListener('click', (e) => {
            const btn = e.target.closest('[data-cmd]');
            if (!btn) return;
            this.sendCommand(btn.dataset.cmd, btn.dataset.motor);
        });
    }

    sendCommand(command, motorId) {
        if (!motorId) {
            this.showToast('⚠️ Не указано оборудование', 'error');
            return;
        }

        const commandMap = {
            'start': { label: '▶️ Запуск', color: 'success' },
            'stop': { label: '⏹️ Остановка', color: 'error' },
            'restart': { label: '🔄 Перезапуск', color: 'warning' },
            'maintenance': { label: '🔧 Обслуживание', color: 'info' }
        };

        const cmd = commandMap[command];
        if (!cmd) return;

        // Отправляем команду через WebSocket
        if (window.wsClient && window.wsClient.isConnected) {
            const message = {
                command: command,
                motor_id: motorId,
                params: {}
            };

            const sent = window.wsClient.send(message);
            if (sent) {
                this.showToast(`✅ ${cmd.label} отправлен для ${motorId}`, 'success');
            } else {
                this.showToast('❌ Ошибка отправки команды', 'error');
            }
        } else {
            this.showToast('❌ Нет соединения с сервером', 'error');
        }
    }

    showToast(message, type) {
        const toast = document.getElementById('commandToast');
        if (!toast) return;

        toast.textContent = message;
        toast.className = 'toast show';
        if (type) {
            toast.classList.add(type);
        }

        clearTimeout(this.toastTimeout);
        this.toastTimeout = setTimeout(() => {
            toast.className = 'toast';
        }, 5000);
    }
}