# ---------- ЗАПУСК ----------
import sys

from PySide6.QtWidgets import QApplication

from WorkExpertSystem.App.expert_editor import apply_neon_theme, MainWindow
from WorkExpertSystem.App.expert_manager import show_launch_dialog, LaunchDialog
from WorkExpertSystem.App.expert_runner import RunnerWindow


def main_edit():
    """Основная функция для режима редактирования"""
    win1.show()


def main_app():
    """Основная функция для режима запуска"""
    win2.show()


if __name__ == '__main__':
    app = QApplication(sys.argv)
    apply_neon_theme(app)
    win1 = MainWindow()
    win2 = RunnerWindow()
    dialog = LaunchDialog(win1, win2)
    dialog.show()
    sys.exit(app.exec())
