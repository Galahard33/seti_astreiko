
class WebSocketClient {
    constructor(url) {
        this.url = url;
        this.ws = null;
        this.isConnected = false;
        this.reconnectAttempts = 0;
        this.maxReconnectAttempts = 10;
        this.reconnectDelay = 3000;
        this.messageHandlers = [];
        this.onConnectCallbacks = [];
        this.onDisconnectCallbacks = [];
    }

    connect() {
        try {
            this.ws = new WebSocket(this.url);

            this.ws.onopen = () => {
                console.log('✅ WebSocket подключен');
                this.isConnected = true;
                this.reconnectAttempts = 0;

                // Обновляем UI
                this.updateConnectionStatus(true);

                // Вызываем колбэки
                this.onConnectCallbacks.forEach(cb => cb());
            };

            this.ws.onmessage = (event) => {
                try {
                    const data = JSON.parse(event.data);
                    this.handleMessage(data);
                } catch (e) {
                    console.error('Ошибка парсинга сообщения:', e);
                }
            };

            this.ws.onclose = () => {
                console.log('⚠️ WebSocket отключен');
                this.isConnected = false;
                this.updateConnectionStatus(false);

                // Вызываем колбэки
                this.onDisconnectCallbacks.forEach(cb => cb());

                // Пытаемся переподключиться
                this.attemptReconnect();
            };

            this.ws.onerror = (error) => {
                console.error('WebSocket ошибка:', error);
            };

        } catch (e) {
            console.error('Ошибка подключения:', e);
            this.attemptReconnect();
        }
    }

    attemptReconnect() {
        if (this.reconnectAttempts < this.maxReconnectAttempts) {
            this.reconnectAttempts++;
            console.log(`🔄 Попытка переподключения ${this.reconnectAttempts}/${this.maxReconnectAttempts}...`);
            setTimeout(() => this.connect(), this.reconnectDelay);
        } else {
            console.error('❌ Превышено количество попыток переподключения');
        }
    }

    handleMessage(data) {
        // Обработка разных типов сообщений
        this.messageHandlers.forEach(handler => {
            try {
                handler(data);
            } catch (e) {
                console.error('Ошибка в обработчике:', e);
            }
        });
    }

    send(data) {
        if (this.isConnected && this.ws.readyState === WebSocket.OPEN) {
            this.ws.send(JSON.stringify(data));
            return true;
        } else {
            console.warn('⚠️ WebSocket не подключен, сообщение не отправлено');
            return false;
        }
    }

    onMessage(handler) {
        this.messageHandlers.push(handler);
    }

    onConnect(callback) {
        this.onConnectCallbacks.push(callback);
    }

    onDisconnect(callback) {
        this.onDisconnectCallbacks.push(callback);
    }

    updateConnectionStatus(connected) {
        const indicator = document.getElementById('connectionStatus');
        const dot = indicator.querySelector('.dot');

        if (connected) {
            dot.className = 'dot online';
            indicator.innerHTML = '<span class="dot online"></span> Подключено';
        } else {
            dot.className = 'dot offline';
            indicator.innerHTML = '<span class="dot offline"></span> Отключено';
        }
    }

    disconnect() {
        if (this.ws) {
            this.ws.close();
        }
    }
}