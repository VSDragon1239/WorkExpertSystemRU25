from PySide6.QtWidgets import (QDialog, QVBoxLayout, QPushButton, QLabel,
                               QHBoxLayout, QSpacerItem, QSizePolicy)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont


class LaunchDialog(QDialog):
    """Диалоговое окно выбора режима работы экспертной системы"""

    # Сигналы для выбора режима
    run_selected = Signal()
    edit_selected = Signal()
    cancelled = Signal()

    def __init__(self, main_edit, main_app):
        super().__init__()
        self.start_app_v1 = main_edit
        self.start_app_v2 = main_app
        self.mode = None
        self.setup_ui()
        self.connect_signals()

    def dstart_app_v1(self):
        self.start_app_v1.show()

    def dstart_app_v2(self):
        self.start_app_v2.show()

    def run_all(self):
        self.start_app_v1.show()
        self.start_app_v2.show()

    def setup_ui(self):
        """Настройка пользовательского интерфейса"""
        self.setWindowTitle("Экспертная система")
        self.setFixedSize(400, 300)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        main_layout = QVBoxLayout(self)

        # Заголовок
        title_label = QLabel("Выберите режим работы")
        title_font = QFont()
        title_font.setPointSize(14)
        title_font.setBold(True)
        title_label.setFont(title_font)
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet("padding: 15px; color: #2c3e50;")
        main_layout.addWidget(title_label)

        # Описание
        desc_label = QLabel(
            "Запустите существующую экспертную систему\n"
            "или создайте/отредактируйте новую"
        )
        desc_label.setAlignment(Qt.AlignCenter)
        desc_label.setStyleSheet("padding: 10px; color: #34495e;")
        main_layout.addWidget(desc_label)

        # Добавляем отступ
        main_layout.addSpacerItem(QSpacerItem(20, 20, QSizePolicy.Minimum, QSizePolicy.Fixed))

        # Кнопки выбора режима
        self.btn_run = QPushButton("▶ Запустить систему")
        self.btn_run.clicked.connect(self.dstart_app_v2)
        self.btn_edit = QPushButton("✎ Редактировать/Создать")
        self.btn_all = QPushButton("▶ Запустить две версии!")
        self.btn_edit.clicked.connect(self.dstart_app_v1)
        self.btn_all.clicked.connect(self.run_all)

        main_layout.addWidget(self.btn_run)
        main_layout.addWidget(self.btn_edit)
        main_layout.addWidget(self.btn_all)

        # Добавляем отступ
        main_layout.addSpacerItem(QSpacerItem(20, 30, QSizePolicy.Minimum, QSizePolicy.Expanding))

        # Панель с кнопкой отмены
        bottom_layout = QHBoxLayout()
        bottom_layout.addSpacerItem(QSpacerItem(20, 20, QSizePolicy.Expanding, QSizePolicy.Minimum))

        self.btn_cancel = QPushButton("Выход")
        self.setup_cancel_button()

        bottom_layout.addWidget(self.btn_cancel)
        main_layout.addLayout(bottom_layout)

        self.btn_run.setMinimumHeight(50)
        self.btn_edit.setMinimumHeight(50)

        # Устанавливаем Enter для кнопки запуска
        self.btn_run.setDefault(True)

    def setup_cancel_button(self):
        """Настройка кнопки отмены"""
        self.btn_cancel.setMinimumWidth(100)
        self.btn_cancel.setAutoDefault(False)

    def connect_signals(self):
        """Подключение сигналов кнопок"""
        self.btn_run.clicked.connect(self.on_run_clicked)
        self.btn_edit.clicked.connect(self.on_edit_clicked)
        self.btn_cancel.clicked.connect(self.on_cancel_clicked)

    def on_run_clicked(self):
        """Обработчик нажатия кнопки запуска"""
        self.mode = "run"
        self.run_selected.emit()
        self.accept()

    def on_edit_clicked(self):
        """Обработчик нажатия кнопки редактирования"""
        self.mode = "edit"
        self.edit_selected.emit()
        self.accept()

    def on_cancel_clicked(self):
        """Обработчик нажатия кнопки отмены"""
        self.mode = None
        self.cancelled.emit()
        self.reject()

    def get_selected_mode(self):
        """Возвращает выбранный режим"""
        return self.mode

    @staticmethod
    def show_dialog(parent=None):
        """
        Статический метод для показа диалога и получения результата
        Возвращает: "run", "edit" или None
        """
        dialog = LaunchDialog(parent)
        result = dialog.exec()

        if result == QDialog.Accepted:
            return dialog.get_selected_mode()
        return None


# Альтернативная версия с фабричным методом для обратной совместимости
def show_launch_dialog(parent=None):
    """
    Функция-обертка для обратной совместимости
    Использует класс LaunchDialog
    """
    return LaunchDialog.show_dialog(parent)
