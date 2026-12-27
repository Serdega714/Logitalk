import socket
import threading
from customtkinter import (
    CTk,
    CTkButton,
    CTkEntry,
    CTkFrame,
    CTkLabel,
    CTkTextbox,
    END,
    set_appearance_mode,
)

set_appearance_mode("dark")

HOST = "7.tcp.eu.ngrok.io"
PORT = 27194

# Кольорова палітра (Midnight Slate)
BG_WINDOW = "#0b0f17"
BG_SIDEBAR = "#111827"
BG_HEADER = "#131c2e"
BG_CHAT = "#0d131f"
BG_INPUT_BAR = "#111827"
BG_WIDGET = "#1e293b"
BG_WIDGET_HOVER = "#273549"
ACCENT = "#3b82f6"
ACCENT_HOVER = "#2563eb"
SUCCESS = "#16a34a"
SUCCESS_HOVER = "#15803d"
DANGER = "#dc2626"
DANGER_HOVER = "#b91c1c"
BORDER_COLOR = "#1f2937"
TEXT_PRIMARY = "#f8fafc"
TEXT_SECONDARY = "#94a3b8"
TEXT_SYSTEM = "#38bdf8"


class LocalChatServer:
    """Вбудований TCP-сервер для локального запуску та тестування чату."""

    def __init__(self, host: str = HOST, port: int = PORT, on_log=None):
        self.host = host
        self.port = port
        self.on_log = on_log
        self._server_socket: socket.socket | None = None
        self._clients: list[socket.socket] = []
        self._lock = threading.Lock()
        self._running = False

    @property
    def is_running(self) -> bool:
        return self._running

    def _log(self, msg: str):
        if self.on_log:
            self.on_log(msg)

    def start(self):
        if self._running:
            return
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind((self.host, self.port))
        srv.listen(5)
        srv.settimeout(0.5)

        self._server_socket = srv
        self._running = True
        self._log(f"[SERVER] Запущено на {self.host}:{self.port}")
        threading.Thread(target=self._accept_loop, daemon=True).start()

    def stop(self):
        self._running = False
        srv = self._server_socket
        self._server_socket = None
        if srv is not None:
            try:
                srv.close()
            except OSError:
                pass

        with self._lock:
            clients_copy = list(self._clients)
            self._clients.clear()

        for client in clients_copy:
            try:
                client.close()
            except OSError:
                pass

        self._log("[SERVER] Зупинено.")

    def _broadcast(self, data: bytes, exclude_socket: socket.socket):
        with self._lock:
            targets = [c for c in self._clients if c != exclude_socket]

        disconnected: list[socket.socket] = []
        for client in targets:
            try:
                client.sendall(data)
            except OSError:
                disconnected.append(client)

        if disconnected:
            with self._lock:
                for client in disconnected:
                    if client in self._clients:
                        self._clients.remove(client)
                    try:
                        client.close()
                    except OSError:
                        pass

    def _handle_client(self, client_socket: socket.socket):
        try:
            while self._running:
                try:
                    data = client_socket.recv(4096)
                    if not data:
                        break
                    self._broadcast(data, exclude_socket=client_socket)
                except OSError:
                    break
        finally:
            with self._lock:
                if client_socket in self._clients:
                    self._clients.remove(client_socket)
            try:
                client_socket.close()
            except OSError:
                pass

    def _accept_loop(self):
        srv = self._server_socket
        if srv is None:
            return
        while self._running:
            try:
                client_socket, addr = srv.accept()
            except TimeoutError:
                continue
            except OSError:
                break

            with self._lock:
                self._clients.append(client_socket)
            self._log(f"[SERVER] Клієнт підключився: {addr}")
            threading.Thread(
                target=self._handle_client,
                args=(client_socket,),
                daemon=True,
            ).start()


class MainWindow(CTk):
    def __init__(self):
        super().__init__()
        self.title("PulseChat")
        self.geometry("700x500")
        self.minsize(460, 360)
        self.configure(fg_color=BG_WINDOW)

        self.is_show_menu = False
        self.target_menu_width = 44
        self.current_menu_width = 44
        self.max_menu_width = 225
        self.menu_step = 28  # Швидший крок руху панелі
        self.header_height = 48
        self.input_bar_height = 56
        self._anim_job: str | None = None

        # --- Бокове меню ---
        self.menu_frame = CTkFrame(
            self,
            width=44,
            height=500,
            corner_radius=0,
            fg_color=BG_SIDEBAR,
        )
        self.menu_frame.pack_propagate(False)
        self.menu_frame.place(x=0, y=0)

        self.btn = CTkButton(
            self,
            text="☰",
            command=self.toggle_show_menu,
            width=34,
            height=34,
            corner_radius=8,
            fg_color=BG_WIDGET,
            hover_color=BG_WIDGET_HOVER,
            text_color=TEXT_PRIMARY,
            font=("Segoe UI", 16, "bold"),
        )
        self.btn.place(x=5, y=7)

        self.username = "Serdega714"
        self._init_menu_widgets()

        # --- Верхня панель чату ---
        self.header_frame = CTkFrame(
            self,
            height=self.header_height,
            corner_radius=0,
            fg_color=BG_HEADER,
        )
        self.header_frame.pack_propagate(False)
        self.header_frame.place(x=44, y=0)

        self.room_label = CTkLabel(
            self.header_frame,
            text="Загальний канал",
            font=("Segoe UI", 15, "bold"),
            text_color=TEXT_PRIMARY,
        )
        self.room_label.pack(side="left", padx=16)

        self.user_badge = CTkLabel(
            self.header_frame,
            text=f"@{self.username}",
            font=("Segoe UI", 12, "bold"),
            text_color=TEXT_SYSTEM,
            fg_color=BG_WIDGET,
            corner_radius=6,
            padx=10,
            pady=4,
        )
        self.user_badge.pack(side="right", padx=14)

        # --- Поле повідомлень ---
        self.chat_field = CTkTextbox(
            self,
            font=("Segoe UI", 14),
            state="disabled",
            wrap="word",
            fg_color=BG_CHAT,
            text_color=TEXT_PRIMARY,
            border_width=1,
            border_color=BORDER_COLOR,
            corner_radius=12,
        )
        self.chat_field.place(x=54, y=56)

        # --- Нижня панель вводу ---
        self.input_bar = CTkFrame(
            self,
            height=self.input_bar_height,
            corner_radius=0,
            fg_color=BG_INPUT_BAR,
        )
        self.input_bar.pack_propagate(False)
        self.input_bar.place(x=44, y=444)

        self.message_entry = CTkEntry(
            self.input_bar,
            placeholder_text="Напишіть повідомлення...",
            height=40,
            corner_radius=10,
            fg_color=BG_WIDGET,
            border_color=BORDER_COLOR,
            border_width=1,
            text_color=TEXT_PRIMARY,
            placeholder_text_color=TEXT_SECONDARY,
            font=("Segoe UI", 13),
        )
        self.message_entry.place(x=10, y=8)
        self.message_entry.bind("<Return>", lambda _event: self.send_message())

        self.send_button = CTkButton(
            self.input_bar,
            text="Надіслати",
            width=96,
            height=40,
            corner_radius=10,
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            text_color="#ffffff",
            font=("Segoe UI", 13, "bold"),
            command=self.send_message,
        )
        self.send_button.place(x=520, y=8)

        # --- Сервер та мережеве підключення ---
        self.server = LocalChatServer(host=HOST, port=PORT, on_log=self.add_message)
        self.sock: socket.socket | None = None
        self._closing = False

        self.connect_to_server()
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.bind("<Configure>", self.adaptive_ui)
        self.adaptive_ui()

    def _init_menu_widgets(self):
        self.menu_label = CTkLabel(
            self.menu_frame,
            text="Профіль",
            font=("Segoe UI", 15, "bold"),
            text_color=TEXT_PRIMARY,
        )
        self.menu_hint = CTkLabel(
            self.menu_frame,
            text="Відображуване ім'я",
            font=("Segoe UI", 12),
            text_color=TEXT_SECONDARY,
        )
        self.entry = CTkEntry(
            self.menu_frame,
            placeholder_text="Ваше ім'я...",
            height=36,
            corner_radius=8,
            fg_color=BG_WIDGET,
            border_color=BORDER_COLOR,
            text_color=TEXT_PRIMARY,
            font=("Segoe UI", 13),
        )
        self.save_name_btn = CTkButton(
            self.menu_frame,
            text="Зберегти ім'я",
            height=36,
            corner_radius=8,
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            text_color="#ffffff",
            font=("Segoe UI", 13, "bold"),
            command=self.update_username,
        )
        self.server_section_label = CTkLabel(
            self.menu_frame,
            text=f"Сервер ({HOST}:{PORT})",
            font=("Segoe UI", 13, "bold"),
            text_color=TEXT_PRIMARY,
        )
        self.server_btn = CTkButton(
            self.menu_frame,
            text="Запустити сервер",
            height=36,
            corner_radius=8,
            fg_color=SUCCESS,
            hover_color=SUCCESS_HOVER,
            text_color="#ffffff",
            font=("Segoe UI", 13, "bold"),
            command=self.toggle_server,
        )
        self.reconnect_btn = CTkButton(
            self.menu_frame,
            text="Перепідключитися",
            height=34,
            corner_radius=8,
            fg_color=BG_WIDGET,
            hover_color=BG_WIDGET_HOVER,
            text_color=TEXT_PRIMARY,
            font=("Segoe UI", 12, "bold"),
            command=self.connect_to_server,
        )
        self._menu_widgets = (
            self.menu_label,
            self.menu_hint,
            self.entry,
            self.save_name_btn,
            self.server_section_label,
            self.server_btn,
            self.reconnect_btn,
        )

    def _show_menu_widgets(self):
        self.entry.delete(0, END)
        self.entry.insert(0, self.username)
        self._refresh_server_button()

        self.menu_label.pack(pady=(56, 4), padx=14, anchor="w")
        self.menu_hint.pack(pady=(0, 6), padx=14, anchor="w")
        self.entry.pack(pady=4, padx=14, fill="x")
        self.save_name_btn.pack(pady=(8, 18), padx=14, fill="x")
        self.server_section_label.pack(pady=(4, 8), padx=14, anchor="w")
        self.server_btn.pack(pady=4, padx=14, fill="x")
        self.reconnect_btn.pack(pady=6, padx=14, fill="x")

    def _hide_menu_widgets(self):
        for widget in self._menu_widgets:
            widget.pack_forget()

    def connect_to_server(self):
        if self.sock is not None:
            try:
                self.sock.close()
            except OSError:
                pass
            self.sock = None

        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.connect((HOST, PORT))
            self.sock = sock
            hello = f"{self.username}\n"
            sock.sendall(hello.encode("utf-8"))
            threading.Thread(target=self.recv_message, daemon=True).start()
        except OSError as exc:
            self.add_message(f"[SYSTEM] Не вдалося підключитися до сервера: {exc}")

    def toggle_server(self):
        if self.server.is_running:
            self.server.stop()
        else:
            try:
                self.server.start()
                self.connect_to_server()
            except OSError as exc:
                self.add_message(f"[SERVER] Помилка запуску сервера: {exc}")
        self._refresh_server_button()

    def _refresh_server_button(self):
        if self.server.is_running:
            self.server_btn.configure(
                text="Зупинити сервер",
                fg_color=DANGER,
                hover_color=DANGER_HOVER,
            )
        else:
            self.server_btn.configure(
                text="Запустити сервер",
                fg_color=SUCCESS,
                hover_color=SUCCESS_HOVER,
            )

    def toggle_show_menu(self):
        if self._anim_job is not None:
            self.after_cancel(self._anim_job)
            self._anim_job = None

        if self.is_show_menu:
            self.is_show_menu = False
            self.btn.configure(text="☰")
            self.target_menu_width = 44
            self._hide_menu_widgets()
        else:
            self.is_show_menu = True
            self.btn.configure(text="✕")
            self.target_menu_width = self.max_menu_width

        self.animate_menu()

    def update_username(self):
        new_name = self.entry.get().strip()
        if new_name:
            old_name = self.username
            self.username = new_name
            self.user_badge.configure(text=f"@{self.username}")
            self.add_message(f"[SYSTEM] Ім'я змінено з {old_name} на {self.username}")

    def _shift_content_x(self):
        menu_w = self.current_menu_width
        self.menu_frame.configure(width=menu_w)
        self.header_frame.place(x=menu_w, y=0)
        self.input_bar.place(x=menu_w, y=max(self.header_height + 40, self.winfo_height() - self.input_bar_height))
        self.chat_field.place(x=menu_w + 10, y=self.header_height + 8)
        self.btn.lift()

    def animate_menu(self):
        self._anim_job = None
        if self.current_menu_width < self.target_menu_width:
            self.current_menu_width = min(self.current_menu_width + self.menu_step, self.target_menu_width)
            self._shift_content_x()
            self._anim_job = self.after(8, self.animate_menu)
        elif self.current_menu_width > self.target_menu_width:
            self.current_menu_width = max(self.current_menu_width - self.menu_step, self.target_menu_width)
            self._shift_content_x()
            self._anim_job = self.after(8, self.animate_menu)
        else:
            self.adaptive_ui()
            if self.is_show_menu:
                self._show_menu_widgets()

    def adaptive_ui(self, _event=None):
        win_w = max(self.winfo_width(), 200)
        win_h = max(self.winfo_height(), 200)
        menu_w = self.current_menu_width

        self.menu_frame.configure(width=menu_w, height=win_h)
        self.btn.place(x=5, y=7)
        self.btn.lift()

        content_w = max(80, win_w - menu_w)
        self.header_frame.place(x=menu_w, y=0)
        self.header_frame.configure(width=content_w, height=self.header_height)

        bar_y = max(self.header_height + 40, win_h - self.input_bar_height)
        self.input_bar.place(x=menu_w, y=bar_y)
        self.input_bar.configure(width=content_w, height=self.input_bar_height)

        send_w = 96
        gap = 8
        pad_x = 10
        entry_w = max(60, content_w - pad_x * 2 - send_w - gap)
        self.message_entry.place(x=pad_x, y=8)
        self.message_entry.configure(width=entry_w)
        self.send_button.place(x=pad_x + entry_w + gap, y=8)

        chat_pad_x = 10
        chat_pad_y = 8
        chat_w = max(60, content_w - chat_pad_x * 2)
        chat_h = max(60, bar_y - self.header_height - chat_pad_y * 2)
        self.chat_field.place(x=menu_w + chat_pad_x, y=self.header_height + chat_pad_y)
        self.chat_field.configure(width=chat_w, height=chat_h)

    def add_message(self, text: str):
        if self._closing:
            return
        try:
            self.after(0, self._append_text, text)
        except RuntimeError:
            pass

    def _append_text(self, text: str):
        if self._closing:
            return
        self.chat_field.configure(state="normal")
        self.chat_field.insert(END, text + "\n")
        self.chat_field.see(END)
        self.chat_field.configure(state="disabled")

    def send_message(self):
        message = self.message_entry.get().strip()
        if message:
            self.add_message(f"{self.username}: {message}")
            if self.sock is not None:
                try:
                    self.sock.sendall(data.encode("utf-8"))
                except OSError as exc:
                    self.add_message(f"[SYSTEM] Помилка надсилання: {exc}")
        self.message_entry.delete(0, END)

    def recv_message(self):
        sock = self.sock
        if sock is None:
            return

        buffer = ""
        while not self._closing:
            try:
                chunk = sock.recv(4096)
                if not chunk:
                    break
                buffer += chunk.decode("utf-8", errors="replace")

                while "\n" in buffer:
                    line, buffer = buffer.split("\n", 1)
                    self.handle_line(line.strip())
            except OSError:
                break

        try:
            sock.close()
        except OSError:
            pass
        if self.sock is sock:
            self.sock = None
        if not self._closing:
            self.add_message("[SYSTEM] З'єднання із сервером завершено.")

    def handle_line(self, line: str):
        if not line:
            return
        parts = line.split("@", 3)
        msg_type = parts[0]

        if msg_type == "TEXT" and len(parts) >= 3:
            author = parts[1]
            message = parts[2]
            self.add_message(f"{author}: {message}")
        elif msg_type == "IMAGE" and len(parts) >= 4:
            author = parts[1]
            filename = parts[2]
            self.add_message(f"{author} надіслав(ла) зображення: {filename}")
        else:
            self.add_message(line)

    def on_close(self):
        self._closing = True
        if self._anim_job is not None:
            try:
                self.after_cancel(self._anim_job)
            except ValueError:
                pass
        if self.sock is not None:
            try:
                self.sock.close()
            except OSError:
                pass
        self.server.stop()
        self.destroy()


if __name__ == "__main__":
    win = MainWindow()
    win.mainloop()