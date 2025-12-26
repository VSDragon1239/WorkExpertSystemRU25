import json
from dataclasses import dataclass, asdict, field
from pathlib import Path
from typing import List, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QTextOption
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QFileDialog,
    QMessageBox,
    QPlainTextEdit,
    QScrollArea,
    QGroupBox,
)


# ---------- МОДЕЛЬ (та же логика, что в редакторе) ----------

@dataclass
class Answer:
    text: str
    next_id: Optional[str] = None


@dataclass
class Node:
    id: str
    node_type: str  # "question" или "result"
    text: str
    answers: List[Answer] = field(default_factory=list)


@dataclass
class ExpertSystem:
    title: str = "Экспертная система"
    start_node_id: Optional[str] = None
    nodes: List[Node] = field(default_factory=list)

    def get_node(self, node_id: str) -> Optional[Node]:
        for n in self.nodes:
            if n.id == node_id:
                return n
        return None

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "start_node_id": self.start_node_id,
            "nodes": [
                {
                    "id": n.id,
                    "node_type": n.node_type,
                    "text": n.text,
                    "answers": [asdict(a) for a in n.answers],
                }
                for n in self.nodes
            ],
        }

    @staticmethod
    def from_dict(data: dict) -> "ExpertSystem":
        es = ExpertSystem(
            title=data.get("title", "Экспертная система"),
            start_node_id=data.get("start_node_id"),
            nodes=[],
        )
        for nd in data.get("nodes", []):
            answers = [
                Answer(text=a.get("text", ""), next_id=a.get("next_id"))
                for a in nd.get("answers", [])
            ]
            es.nodes.append(
                Node(
                    id=str(nd.get("id")),
                    node_type=nd.get("node_type", "question"),
                    text=nd.get("text", ""),
                    answers=answers,
                )
            )
        # если стартовый id не задан – берём первый узел
        if es.start_node_id is None and es.nodes:
            es.start_node_id = es.nodes[0].id
        return es


# ---------- ТЕМА ОФОРМЛЕНИЯ (неоновая, как MG) ----------

def apply_neon_theme(app: QApplication):
    qss = """
    QMainWindow {
        background-color: #020814;
    }
    QWidget {
        background-color: #020814;
        color: #e6f7ff;
        font-family: "Segoe UI", "Verdana";
        font-size: 10pt;
    }
    #titleLabel {
        color: #66f7ff;
        font-size: 14pt;
        font-weight: bold;
        padding: 6px 10px;
        border: 1px solid #0a6d8c;
        border-radius: 4px;
        background-color: #031320;
        qproperty-alignment: 'AlignCenter';
    }
    #nodeKindLabel {
        color: #55e0ff;
        font-weight: bold;
    }
    QPlainTextEdit {
        background-color: #041321;
        border: 1px solid #0888aa;
        border-radius: 4px;
    }
    QPushButton {
        background-color: #031b28;
        border: 1px solid #09c0ff;
        border-radius: 4px;
        padding: 6px 12px;
        color: #e6f7ff;
    }
    QPushButton:hover {
        background-color: #04384e;
    }
    QPushButton:pressed {
        background-color: #02232f;
    }
    QGroupBox {
        border: 1px solid #0a6d8c;
        border-radius: 6px;
        margin-top: 10px;
    }
    QGroupBox::title {
        subcontrol-origin: margin;
        left: 8px;
        padding: 0 4px;
        background-color: #020814;
        color: #55e0ff;
    }
    """
    app.setStyleSheet(qss)


# ---------- ОКНО ПРОХОЖДЕНИЯ ----------

class RunnerWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("XR Expert Runner")
        self.resize(900, 600)

        self.system: Optional[ExpertSystem] = None
        self.current_node: Optional[Node] = None
        self.current_file: Optional[Path] = None
        self.history: list[str] = []  # стек ids для кнопки «Назад»

        self._create_actions()
        self._create_ui()
        self._update_header()

    # --- меню ---

    def _create_actions(self):
        self.open_action = QAction("Открыть систему...", self)
        self.restart_action = QAction("Начать сначала", self)
        self.exit_action = QAction("Выход", self)

        self.open_action.triggered.connect(self.open_system)
        self.restart_action.triggered.connect(self.restart)
        self.exit_action.triggered.connect(self.close)

        menu = self.menuBar().addMenu("Файл")
        menu.addAction(self.open_action)
        menu.addAction(self.restart_action)
        menu.addSeparator()
        menu.addAction(self.exit_action)

    # --- UI ---

    def _create_ui(self):
        central = QWidget()
        main_layout = QVBoxLayout(central)

        # заголовок системы
        self.title_label = QLabel("Система не загружена")
        self.title_label.setObjectName("titleLabel")
        self.title_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        main_layout.addWidget(self.title_label)

        # область контента
        content_box = QGroupBox("Диалог экспертной системы")
        content_layout = QVBoxLayout(content_box)

        self.node_kind_label = QLabel("—")
        self.node_kind_label.setObjectName("nodeKindLabel")
        content_layout.addWidget(self.node_kind_label)

        # текст вопроса / итога
        self.text_view = QPlainTextEdit()
        self.text_view.setReadOnly(True)
        self.text_view.setMinimumHeight(120)
        self.text_view.setStyleSheet("""
        QPlainTextEdit {
            text-align: center;
            font-size: 36px;
        }
    """)
        option = QTextOption()
        option.setAlignment(Qt.AlignCenter)
        self.text_view.document().setDefaultTextOption(option)
        content_layout.addWidget(self.text_view)

        # блок с ответами
        self.answers_group = QGroupBox("Выберите ответ")
        answers_outer = QVBoxLayout(self.answers_group)

        self.answers_scroll = QScrollArea()
        self.answers_scroll.setWidgetResizable(True)
        answers_outer.addWidget(self.answers_scroll)

        self.answers_container = QWidget()
        self.answers_layout = QVBoxLayout(self.answers_container)
        self.answers_layout.addStretch()
        self.answers_scroll.setWidget(self.answers_container)

        content_layout.addWidget(self.answers_group)
        main_layout.addWidget(content_box, 1)

        # нижняя панель
        bottom_layout = QHBoxLayout()
        self.path_label = QLabel("")
        bottom_layout.addWidget(self.path_label)
        bottom_layout.addStretch()
        self.back_button = QPushButton("Назад")
        self.back_button.clicked.connect(self.go_back)
        self.back_button.setEnabled(False)
        self.reset_button = QPushButton("Сброс")
        self.reset_button.clicked.connect(self.restart)
        bottom_layout.addWidget(self.back_button)
        bottom_layout.addWidget(self.reset_button)
        main_layout.addLayout(bottom_layout)

        self.setCentralWidget(central)

    # --- загрузка / состояние ---

    def _update_header(self):
        if self.system:
            title = self.system.title
        else:
            title = "Система не загружена"
        if self.current_file:
            self.title_label.setText(f"{title}  —  {self.current_file.name}")
        else:
            self.title_label.setText(title)

    def open_system(self):
        path_str, _ = QFileDialog.getOpenFileName(
            self,
            "Открыть JSON экспертной системы",
            "",
            "JSON (*.json);;Все файлы (*.*)",
        )
        if not path_str:
            return
        path = Path(path_str)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            self.system = ExpertSystem.from_dict(data)
            self.current_file = path
            self.history.clear()
            self._update_header()
            if not self.system.nodes:
                QMessageBox.warning(self, "Пустая система", "В файле нет ни одного узла.")
                return
            self.goto_node(self.system.start_node_id, push_history=False)
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось открыть файл:\n{e}")

    def restart(self):
        if not self.system:
            return
        self.history.clear()
        self.goto_node(self.system.start_node_id, push_history=False)

    # --- перемещение по дереву ---

    def goto_node(self, node_id: Optional[str], push_history: bool = True):
        if not self.system:
            return
        if node_id is None:
            QMessageBox.warning(
                self,
                "Конец",
                "У выбранного варианта не указан следующий узел.\n"
                "Проверь структуру в редакторе.",
            )
            return

        node = self.system.get_node(node_id)
        if node is None:
            QMessageBox.warning(
                self,
                "Ошибка структуры",
                f"Узел с id={node_id} не найден в системе.",
            )
            return

        if push_history and self.current_node is not None:
            self.history.append(self.current_node.id)

        self.current_node = node
        self.render_node()
        self.back_button.setEnabled(len(self.history) > 0)

    def go_back(self):
        if not self.history or not self.system:
            return
        last_id = self.history.pop()
        self.goto_node(last_id, push_history=False)
        self.back_button.setEnabled(len(self.history) > 0)

    # --- отрисовка текущего узла ---

    def clear_answers(self):
        # удаляем все кнопки из layouts
        while self.answers_layout.count() > 1:  # оставляем только stretch
            item = self.answers_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def render_node(self):
        if not self.current_node:
            self.node_kind_label.setText("—")
            self.text_view.clear()
            self.clear_answers()
            return

        node = self.current_node
        kind = "Вопрос" if node.node_type == "question" else "Итог"
        self.node_kind_label.setText(f"{kind} ID={node.id}")
        self.text_view.setPlainText(node.text.strip())

        self.clear_answers()

        if node.node_type == "question":
            self.answers_group.setTitle("Выберите ответ")
            self.answers_group.setEnabled(True)
            if not node.answers:
                info_btn = QPushButton("В этом вопросе нет вариантов — ошибка структуры")
                info_btn.setEnabled(False)
                self.answers_layout.insertWidget(0, info_btn)
            else:
                for ans in node.answers:
                    btn = QPushButton(ans.text)
                    btn.clicked.connect(lambda checked=False, a=ans: self.goto_node(a.next_id))
                    self.answers_layout.insertWidget(self.answers_layout.count() - 1, btn)
        else:
            # итог
            self.answers_group.setTitle("Результат")
            self.answers_group.setEnabled(False)
            info_btn = QPushButton("Начать сначала")
            info_btn.clicked.connect(self.restart)
            self.answers_layout.insertWidget(0, info_btn)

        # отображаем краткий путь (глубина)
        self.path_label.setText(f"Глубина: {len(self.history)}")
