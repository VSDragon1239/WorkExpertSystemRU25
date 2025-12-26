import json
from dataclasses import dataclass, asdict, field
from pathlib import Path
from typing import List, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QLabel,
    QPushButton,
    QFileDialog,
    QMessageBox,
    QDialog,
    QFormLayout,
    QLineEdit,
    QComboBox,
    QPlainTextEdit,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QSplitter,
    QGroupBox,
)


# ---------- МОДЕЛЬ ДАННЫХ ----------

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
    title: str = "Новая экспертная система"
    start_node_id: Optional[str] = None
    nodes: List[Node] = field(default_factory=list)

    def get_node(self, node_id: str) -> Optional[Node]:
        for n in self.nodes:
            if n.id == node_id:
                return n
        return None

    def add_node(self, node: Node) -> None:
        if self.get_node(node.id):
            raise ValueError(f"Узел с id={node.id} уже существует")
        self.nodes.append(node)
        if self.start_node_id is None:
            self.start_node_id = node.id

    def delete_node(self, node_id: str) -> None:
        self.nodes = [n for n in self.nodes if n.id != node_id]
        # Чистим ссылки в ответах
        for n in self.nodes:
            for ans in n.answers:
                if ans.next_id == node_id:
                    ans.next_id = None
        if self.start_node_id == node_id:
            self.start_node_id = self.nodes[0].id if self.nodes else None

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
        return es


# ---------- ДИАЛОГ НАСТРОЕК ----------

class SettingsDialog(QDialog):
    def __init__(self, parent=None, current_title: str = ""):
        super().__init__(parent)
        self.setWindowTitle("Настройки экспертной системы")
        self.setModal(True)
        self.resize(400, 180)

        layout = QVBoxLayout(self)

        form = QFormLayout()
        self.title_edit = QLineEdit(current_title)
        form.addRow("Название системы:", self.title_edit)

        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["Неоновая тьма", "Светлая"])
        form.addRow("Тема оформления:", self.theme_combo)

        layout.addLayout(form)

        btn_box = QHBoxLayout()
        btn_box.addStretch()
        ok_btn = QPushButton("ОК")
        cancel_btn = QPushButton("Отмена")
        ok_btn.clicked.connect(self.accept)
        cancel_btn.clicked.connect(self.reject)
        btn_box.addWidget(ok_btn)
        btn_box.addWidget(cancel_btn)
        layout.addLayout(btn_box)

    def get_title(self) -> str:
        return self.title_edit.text().strip()

    def get_theme(self) -> str:
        return self.theme_combo.currentText()


# ---------- ДИАЛОГ РЕДАКТОРА УЗЛА ----------

class NodeEditorDialog(QDialog):
    def __init__(self, parent=None, node: Optional[Node] = None, used_ids=None):
        super().__init__(parent)
        self.setWindowTitle("Редактор узла")
        self.resize(600, 450)
        self.used_ids = set(used_ids or [])
        self._is_new = node is None

        layout = QVBoxLayout(self)

        form_box = QGroupBox("Основные параметры")
        form_layout = QFormLayout(form_box)

        self.id_edit = QLineEdit()
        self.type_combo = QComboBox()
        self.type_combo.addItems(["question", "result"])
        self.text_edit = QPlainTextEdit()

        form_layout.addRow("ID узла:", self.id_edit)
        form_layout.addRow("Тип узла:", self.type_combo)
        form_layout.addRow("Текст вопроса / итога:", self.text_edit)

        layout.addWidget(form_box)

        # Таблица ответов только для вопроса
        self.answers_group = QGroupBox("Варианты ответов (только для question)")
        ans_layout = QVBoxLayout(self.answers_group)

        self.answers_table = QTableWidget(0, 2)
        self.answers_table.setHorizontalHeaderLabels(["Текст варианта", "ID следующего узла"])
        self.answers_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.answers_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.answers_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.answers_table.setSelectionMode(QAbstractItemView.SingleSelection)

        btn_row = QHBoxLayout()
        add_ans_btn = QPushButton("Добавить вариант")
        del_ans_btn = QPushButton("Удалить вариант")
        add_ans_btn.clicked.connect(self.add_answer_row)
        del_ans_btn.clicked.connect(self.delete_answer_row)
        btn_row.addWidget(add_ans_btn)
        btn_row.addWidget(del_ans_btn)
        btn_row.addStretch()

        ans_layout.addWidget(self.answers_table)
        ans_layout.addLayout(btn_row)

        layout.addWidget(self.answers_group)

        # Кнопки
        btn_box = QHBoxLayout()
        btn_box.addStretch()
        ok_btn = QPushButton("Сохранить")
        cancel_btn = QPushButton("Отмена")
        ok_btn.clicked.connect(self.on_accept)
        cancel_btn.clicked.connect(self.reject)
        btn_box.addWidget(ok_btn)
        btn_box.addWidget(cancel_btn)
        layout.addLayout(btn_box)

        self.type_combo.currentTextChanged.connect(self.update_type_visibility)

        # Если редактируем существующий
        if node is not None:
            self.id_edit.setText(node.id)
            self.id_edit.setReadOnly(True)  # id меняем только при создании
            self.type_combo.setCurrentText(node.node_type)
            self.text_edit.setPlainText(node.text)
            for a in node.answers:
                self.add_answer_row(a.text, a.next_id)
        else:
            # предлагаемый новый id
            self.id_edit.setText(self.suggest_new_id())

        self.update_type_visibility()

    def suggest_new_id(self) -> str:
        i = 1
        while str(i) in self.used_ids:
            i += 1
        return str(i)

    def update_type_visibility(self):
        node_type = self.type_combo.currentText()
        self.answers_group.setEnabled(node_type == "question")

    def add_answer_row(self, text: str = "", next_id: Optional[str] = None):
        row = self.answers_table.rowCount()
        self.answers_table.insertRow(row)
        self.answers_table.setItem(row, 0, QTableWidgetItem(text))
        self.answers_table.setItem(row, 1, QTableWidgetItem(next_id or ""))

    def delete_answer_row(self):
        row = self.answers_table.currentRow()
        if row >= 0:
            self.answers_table.removeRow(row)

    def on_accept(self):
        node_id = self.id_edit.text().strip()
        if not node_id:
            QMessageBox.warning(self, "Ошибка", "ID узла не может быть пустым")
            return

        if self._is_new and node_id in self.used_ids:
            QMessageBox.warning(self, "Ошибка", f"Узел с ID {node_id} уже существует")
            return

        if not self.text_edit.toPlainText().strip():
            QMessageBox.warning(self, "Ошибка", "Текст узла не может быть пустым")
            return

        self.accept()

    def build_node(self) -> Node:
        node_id = self.id_edit.text().strip()
        node_type = self.type_combo.currentText()
        text = self.text_edit.toPlainText().strip()

        answers: List[Answer] = []
        if node_type == "question":
            for row in range(self.answers_table.rowCount()):
                text_item = self.answers_table.item(row, 0)
                next_item = self.answers_table.item(row, 1)
                a_text = text_item.text().strip() if text_item else ""
                if not a_text:
                    # пустые строки пропускаем
                    continue
                next_id = next_item.text().strip() if next_item else ""
                answers.append(Answer(text=a_text, next_id=next_id or None))

        return Node(id=node_id, node_type=node_type, text=text, answers=answers)


# ---------- ОСНОВНОЕ ОКНО ----------

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Редактор экспертных систем XR -- MGStyle")
        self.resize(1100, 650)

        self.current_file: Optional[Path] = None
        self.expert_system = ExpertSystem()

        self.create_actions()
        self.create_ui()
        self.update_window_title()
        self.refresh_nodes_list()

    # --- UI ---

    def create_actions(self):
        self.new_action = QAction("Новый", self)
        self.open_action = QAction("Открыть...", self)
        self.save_action = QAction("Сохранить", self)
        self.save_as_action = QAction("Сохранить как...", self)
        self.settings_action = QAction("Настройки...", self)

        self.new_action.triggered.connect(self.new_system)
        self.open_action.triggered.connect(self.open_system)
        self.save_action.triggered.connect(self.save_system)
        self.save_as_action.triggered.connect(self.save_system_as)
        self.settings_action.triggered.connect(self.open_settings)

        menu = self.menuBar().addMenu("Файл")
        menu.addAction(self.new_action)
        menu.addAction(self.open_action)
        menu.addSeparator()
        menu.addAction(self.save_action)
        menu.addAction(self.save_as_action)

        settings_menu = self.menuBar().addMenu("Правка")
        settings_menu.addAction(self.settings_action)

    def create_ui(self):
        central = QWidget()
        main_layout = QVBoxLayout(central)

        # Верхняя строка -- текущий файл
        self.file_label = QLabel("Файл не выбран")
        self.file_label.setObjectName("fileLabel")
        main_layout.addWidget(self.file_label)

        splitter = QSplitter()
        splitter.setOrientation(Qt.Horizontal)
        main_layout.addWidget(splitter, 1)

        # Левая часть -- список узлов
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)

        self.nodes_list = QListWidget()
        self.nodes_list.itemSelectionChanged.connect(self.on_node_selection_changed)
        self.nodes_list.itemDoubleClicked.connect(self.edit_selected_node)

        left_layout.addWidget(QLabel("Узлы системы"))
        left_layout.addWidget(self.nodes_list, 1)

        btn_row = QHBoxLayout()
        self.add_question_btn = QPushButton("Новый вопрос")
        self.add_result_btn = QPushButton("Новый итог")
        self.edit_node_btn = QPushButton("Редактировать")
        self.delete_node_btn = QPushButton("Удалить")

        self.add_question_btn.clicked.connect(lambda: self.create_node("question"))
        self.add_result_btn.clicked.connect(lambda: self.create_node("result"))
        self.edit_node_btn.clicked.connect(self.edit_selected_node)
        self.delete_node_btn.clicked.connect(self.delete_selected_node)

        btn_row.addWidget(self.add_question_btn)
        btn_row.addWidget(self.add_result_btn)
        btn_row.addWidget(self.edit_node_btn)
        btn_row.addWidget(self.delete_node_btn)
        left_layout.addLayout(btn_row)

        splitter.addWidget(left_widget)

        # Правая часть -- предпросмотр выбранного узла
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)

        self.preview_title = QLabel("Предпросмотр узла")
        self.preview_title.setObjectName("previewTitle")
        self.preview_text = QPlainTextEdit()
        self.preview_text.setReadOnly(True)

        right_layout.addWidget(self.preview_title)
        right_layout.addWidget(self.preview_text, 1)

        splitter.addWidget(right_widget)
        splitter.setSizes([350, 750])

        self.setCentralWidget(central)

    # --- Действия с системой ---

    def new_system(self):
        if not self.confirm_discard_changes():
            return
        self.expert_system = ExpertSystem()
        self.current_file = None
        self.update_window_title()
        self.refresh_nodes_list()
        self.preview_text.clear()

    def open_system(self):
        if not self.confirm_discard_changes():
            return
        path_str, _ = QFileDialog.getOpenFileName(
            self, "Открыть JSON экспертной системы", "", "JSON (*.json);;Все файлы (*.*)"
        )
        if not path_str:
            return
        path = Path(path_str)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            self.expert_system = ExpertSystem.from_dict(data)
            self.current_file = path
            self.update_window_title()
            self.refresh_nodes_list()
            self.file_label.setText(f"Текущий файл: {path}")
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось открыть файл:\n{e}")

    def save_system(self):
        if self.current_file is None:
            self.save_system_as()
            return
        try:
            data = self.expert_system.to_dict()
            self.current_file.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            QMessageBox.information(self, "Сохранено", "Файл успешно сохранён.")
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить файл:\n{e}")

    def save_system_as(self):
        path_str, _ = QFileDialog.getSaveFileName(
            self, "Сохранить JSON экспертной системы", "", "JSON (*.json);;Все файлы (*.*)"
        )
        if not path_str:
            return
        self.current_file = Path(path_str)
        self.file_label.setText(f"Текущий файл: {self.current_file}")
        self.update_window_title()
        self.save_system()

    def confirm_discard_changes(self) -> bool:
        # Для простоты считаем, что изменения всегда есть
        reply = QMessageBox.question(
            self,
            "Подтверждение",
            "Текущие данные могут быть не сохранены.\nПродолжить?",
            QMessageBox.Yes | QMessageBox.No,
        )
        return reply == QMessageBox.Yes

    # --- Работа с узлами ---

    def refresh_nodes_list(self):
        self.nodes_list.clear()
        for node in self.expert_system.nodes:
            prefix = "Q" if node.node_type == "question" else "R"
            text_preview = node.text.strip().replace("\n", " ")
            if len(text_preview) > 60:
                text_preview = text_preview[:57] + "..."
            item = QListWidgetItem(f"{prefix}{node.id}: {text_preview}")
            item.setData(Qt.UserRole, node.id)
            self.nodes_list.addItem(item)

    def get_selected_node_id(self) -> Optional[str]:
        item = self.nodes_list.currentItem()
        if not item:
            return None
        return item.data(Qt.UserRole)

    def on_node_selection_changed(self):
        node_id = self.get_selected_node_id()
        node = self.expert_system.get_node(node_id) if node_id else None
        self.show_node_preview(node)

    def show_node_preview(self, node: Optional[Node]):
        if node is None:
            self.preview_text.clear()
            self.preview_title.setText("Предпросмотр узла")
            return

        kind = "Вопрос" if node.node_type == "question" else "Итог"
        self.preview_title.setText(f"{kind} {node.id}")
        lines = [node.text.strip(), ""]
        if node.node_type == "question":
            lines.append("Варианты ответов:")
            for ans in node.answers:
                arrow = f" -> {ans.next_id}" if ans.next_id else ""
                lines.append(f"  • {ans.text}{arrow}")
        self.preview_text.setPlainText("\n".join(lines))

    def create_node(self, node_type: str):
        used_ids = [n.id for n in self.expert_system.nodes]
        dlg = NodeEditorDialog(self, node=None, used_ids=used_ids)
        dlg.type_combo.setCurrentText(node_type)
        if dlg.exec() == QDialog.Accepted:
            node = dlg.build_node()
            try:
                self.expert_system.add_node(node)
                self.refresh_nodes_list()
                self.select_node(node.id)
            except ValueError as e:
                QMessageBox.warning(self, "Ошибка", str(e))

    def select_node(self, node_id: str):
        for i in range(self.nodes_list.count()):
            item = self.nodes_list.item(i)
            if item.data(Qt.UserRole) == node_id:
                self.nodes_list.setCurrentItem(item)
                return

    def edit_selected_node(self):
        node_id = self.get_selected_node_id()
        if not node_id:
            return
        node = self.expert_system.get_node(node_id)
        if not node:
            return
        used_ids = [n.id for n in self.expert_system.nodes]
        dlg = NodeEditorDialog(self, node=node, used_ids=used_ids)
        if dlg.exec() == QDialog.Accepted:
            new_node = dlg.build_node()
            # заменяем старый
            for idx, n in enumerate(self.expert_system.nodes):
                if n.id == node_id:
                    self.expert_system.nodes[idx] = new_node
                    break
            self.refresh_nodes_list()
            self.select_node(new_node.id)

    def delete_selected_node(self):
        node_id = self.get_selected_node_id()
        if not node_id:
            return
        reply = QMessageBox.question(
            self,
            "Удаление узла",
            f"Удалить узел {node_id}? Все ссылки на него будут очищены.",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return
        self.expert_system.delete_node(node_id)
        self.refresh_nodes_list()
        self.preview_text.clear()

    # --- Настройки ---

    def open_settings(self):
        dlg = SettingsDialog(self, current_title=self.expert_system.title)
        if dlg.exec() == QDialog.Accepted:
            self.expert_system.title = dlg.get_title() or self.expert_system.title
            theme = dlg.get_theme()
            if "Светлая" in theme:
                apply_light_theme(QApplication.instance())
            else:
                apply_neon_theme(QApplication.instance())
            self.update_window_title()

    def update_window_title(self):
        base = f"Редактор экспертных систем -- {self.expert_system.title}"
        if self.current_file:
            base += f" [{self.current_file.name}]"
        self.setWindowTitle(base)


# ---------- СТИЛИ ----------

def apply_neon_theme(app: QApplication):
    # минималистичный неон под твой стиль MGSD
    qss = """
    QMainWindow {
        background-color: #020812;
    }
    QWidget {
        background-color: #020812;
        color: #e6f7ff;
        font-family: "Segoe UI", "Verdana";
        font-size: 10pt;
    }
    #fileLabel {
        color: #55e0ff;
        padding: 4px 8px;
        border: 1px solid #1b3c4d;
        border-radius: 4px;
        background-color: #031320;
    }
    #previewTitle {
        color: #66f7ff;
        font-weight: bold;
        padding: 4px;
    }
    QMenuBar {
        background-color: #031320;
    }
    QMenuBar::item {
        padding: 4px 10px;
        background: transparent;
    }
    QMenuBar::item:selected {
        background: #044055;
    }
    QMenu {
        background-color: #031320;
        border: 1px solid #077799;
    }
    QMenu::item:selected {
        background-color: #055a7a;
    }
    QListWidget, QPlainTextEdit, QLineEdit, QComboBox, QTableWidget {
        background-color: #041321;
        border: 1px solid #0888aa;
        border-radius: 4px;
        selection-background-color: #0aa0c8;
    }
    QPushButton {
        background-color: #031b28;
        border: 1px solid #09c0ff;
        border-radius: 4px;
        padding: 4px 10px;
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
        margin-top: 12px;
    }
    QGroupBox::title {
        subcontrol-origin: margin;
        left: 8px;
        padding: 0 4px;
        background-color: #020812;
        color: #55e0ff;
    }
    QHeaderView::section {
        background-color: #022333;
        color: #e6f7ff;
        padding: 2px;
        border: 1px solid #04485c;
    }
    """
    app.setStyleSheet(qss)


def apply_light_theme(app: QApplication):
    app.setStyleSheet("")  # дефолтная светлая
