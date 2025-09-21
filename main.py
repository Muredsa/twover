import sys
import socket
import random
import hashlib
from PySide6.QtWidgets import QApplication, QMainWindow, QLabel
from PySide6.QtCore import Qt, Signal, QObject, QThread

# --- НАСТРОЙКИ ---
# Укажите название канала (никнейм стримера в нижнем регистре)
TWITCH_CHANNEL = 'mureesda'

# Палитра приятных, читаемых цветов для никнеймов
USER_COLORS = [
    '#FFADAD', '#FFD6A5', '#FDFFB6', '#CAFFBF', '#9BF6FF', 
    '#A0C4FF', '#BDB2FF', '#FFC6FF', '#FF7B7B', '#FFC97B',
    '#E9FF7B', '#7BFFB8', '#7BDBFF', '#7B9BFF', '#A77BFF',
    '#FF7BE2', '#42A5F5', '#66BB6A', '#FFEE58', '#FF7043',
    '#BDBDBD', '#78909C'
]
# -----------------

def get_user_color(username):
    """
    Получает постоянный цвет для пользователя на основе его ника.
    Использует хэширование для детерминированного выбора цвета из палитры.
    """
    # Преобразуем имя в байты и хэшируем
    hash_bytes = hashlib.md5(username.encode('utf-8')).digest()
    # Преобразуем хэш в целое число
    hash_int = int.from_bytes(hash_bytes, 'little')
    # Получаем индекс в пределах нашей палитры цветов
    color_index = hash_int % len(USER_COLORS)
    return USER_COLORS[color_index]

class TwitchChatWorker(QObject):
    """
    Рабочий класс, который подключается к чату Twitch и получает сообщения.
    Работает в отдельном потоке, чтобы не блокировать GUI.
    """
    message_received = Signal(str, str) # Сигнал теперь передает (имя_пользователя, сообщение)

    def __init__(self, channel):
        super().__init__()
        self.channel = channel
        self.server = 'irc.chat.twitch.tv'
        self.port = 6667
        self.nickname = f'justinfan{random.randint(10000, 99999)}'
        self._is_running = True

    def run(self):
        try:
            sock = socket.socket()
            sock.connect((self.server, self.port))
            sock.send(f"PASS blah\r\n".encode('utf-8'))
            sock.send(f"NICK {self.nickname}\r\n".encode('utf-8'))
            sock.send(f"JOIN #{self.channel}\r\n".encode('utf-8'))
            print(f"Анонимно подключились к чату канала: {self.channel}")

            while self._is_running:
                resp = sock.recv(2048).decode('utf-8', errors='ignore')

                if resp.startswith("PING"):
                    sock.send("PONG\r\n".encode('utf-8'))
                
                elif "PRIVMSG" in resp:
                    try:
                        parts = resp.split('PRIVMSG')
                        # Извлекаем имя пользователя
                        username = parts[0].split('!')[0][1:]
                        # Извлекаем текст сообщения
                        message_content = parts[1].split(f'#{self.channel} :')[1].strip()
                        # Отправляем сигнал с двумя аргументами
                        self.message_received.emit(username, message_content)
                    except IndexError:
                        continue
        
        except Exception as e:
            print(f"Ошибка в потоке чата: {e}")
        finally:
            print("Поток чата завершен.")

    def stop(self):
        self._is_running = False

class OverlayWindow(QMainWindow):
    """
    Основное окно оверлея с улучшенным дизайном.
    """
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Twitch Chat Overlay")
        self.setGeometry(100, 100, 450, 700) # Немного увеличим размер для комфорта

        self.setWindowFlags(
            Qt.FramelessWindowHint |
            Qt.WindowStaysOnTopHint |
            Qt.WindowTransparentForInput
        )
        self.setAttribute(Qt.WA_TranslucentBackground)

        self.label = QLabel(self)
        # Полностью прозрачный фон для окна, стилизация только сообщений
        self.label.setStyleSheet("""
            background-color: transparent; 
            color: #E0E0E0;
            font-size: 18px; 
            font-family: "Arial";
            font-weight: bold;
            padding: 10px; 
        """)
        self.label.setAlignment(Qt.AlignBottom | Qt.AlignLeft)
        self.label.setWordWrap(True)
        self.setCentralWidget(self.label)
        self.chat_lines = []

    def update_chat(self, username, message):
        """
        Обновляет текст в окне оверлея, используя HTML для форматирования.
        """
        user_color = get_user_color(username)
        
        # Экранируем HTML-сущности в сообщении, чтобы избежать конфликтов
        message = message.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')

        # Формируем строку с HTML-разметкой для цвета и фоном для сообщения
        formatted_line = f"""
        <div style="
            background-color: rgba(0, 0, 0, 0.4); 
            padding: 8px 12px; 
            margin: 2px 0; 
            border-radius: 8px; 
            border-left: 3px solid {user_color};
        ">
            <span style="font-weight: bold; color: {user_color}; font-size: 18px;">{username}</span>: 
            <span style="font-weight: bold; color: #E0E0E0; font-size: 18px;">{message}</span>
        </div>
        """
        self.chat_lines.append(formatted_line)
        
        max_lines = 25
        if len(self.chat_lines) > max_lines:
            self.chat_lines.pop(0) # Удаляем самое старое сообщение
        
        # Соединяем все строки, используя HTML-тег переноса строки
        self.label.setText(''.join(self.chat_lines))

if __name__ == '__main__':
    app = QApplication(sys.argv)

    overlay = OverlayWindow()
    overlay.show()

    thread = QThread()
    worker = TwitchChatWorker(TWITCH_CHANNEL)
    worker.moveToThread(thread)
    
    thread.started.connect(worker.run)
    # Сигнал теперь передает два параметра, и мы их принимаем
    worker.message_received.connect(overlay.update_chat)
    
    app.aboutToQuit.connect(worker.stop)
    app.aboutToQuit.connect(thread.quit)
    app.aboutToQuit.connect(worker.deleteLater)
    app.aboutToQuit.connect(thread.deleteLater)
    
    thread.start()

    sys.exit(app.exec())