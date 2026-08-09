from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QThread, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QToolButton,
    QWidget,
)

from app.config import AppSettings, SettingsStore
from app.ui.widgets import field_group, page_header, panel, scroll_page, section_header
from app.workers.research_worker import ConnectionTestWorker


class SettingsPage(QWidget):
    settings_saved = Signal()

    def __init__(self, store: SettingsStore):
        super().__init__()
        self.store = store
        self._test_jobs: list[tuple[QThread, ConnectionTestWorker]] = []
        self._build_ui()
        self.reload()
        self._configure_secret_autosave()

    def _build_ui(self) -> None:
        root = scroll_page(self)
        root.addWidget(page_header("设置", "API Key 仅保存在本机 .env 文件中，该文件已被 Git 忽略。模型与服务地址统一在这里配置。"))
        settings_panel, box = panel()
        box.addWidget(section_header("服务与运行配置", "仅保存于本机"))
        self.tavily_key = QLineEdit()
        self.tavily_key.setObjectName("secretInput")
        self.tavily_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.deepseek_key = QLineEdit()
        self.deepseek_key.setObjectName("secretInput")
        self.deepseek_key.setEchoMode(QLineEdit.EchoMode.Password)
        tavily_control, self.tavily_reveal_button = self._secret_control(self.tavily_key)
        deepseek_control, self.deepseek_reveal_button = self._secret_control(self.deepseek_key)
        self.base_url = QLineEdit()
        self.model = QLineEdit()
        self.output_dir = QLineEdit()
        output_control = QWidget()
        output_row = QHBoxLayout(output_control)
        output_row.setContentsMargins(0, 0, 0, 0)
        output_row.setSpacing(8)
        output_row.addWidget(self.output_dir, 1)
        browse = QPushButton("选择目录")
        browse.clicked.connect(self.choose_output_dir)
        output_row.addWidget(browse)
        self.timeout = QSpinBox()
        self.timeout.setRange(15, 300)
        self.timeout.setSuffix(" 秒")

        form = QGridLayout()
        form.setContentsMargins(0, 0, 0, 0)
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(16)
        form.addWidget(field_group("Tavily API Key", tavily_control), 0, 0)
        form.addWidget(field_group("DeepSeek API Key", deepseek_control), 0, 1)
        form.addWidget(field_group("DeepSeek Base URL", self.base_url), 1, 0)
        form.addWidget(field_group("DeepSeek Model", self.model), 1, 1)
        form.addWidget(field_group("默认报告输出目录", output_control), 2, 0, 1, 2)
        timeout_field = field_group("网络请求超时", self.timeout)
        timeout_field.setMaximumWidth(220)
        form.addWidget(timeout_field, 3, 0)
        form.setColumnStretch(0, 1)
        form.setColumnStretch(1, 1)
        box.addLayout(form)
        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.save_button = QPushButton("保存设置")
        self.save_button.setObjectName("primary")
        self.test_tavily_button = QPushButton("测试 Tavily")
        self.test_deepseek_button = QPushButton("测试 DeepSeek")
        self.status = QLabel("")
        self.status.setObjectName("pageSubtitle")
        actions.addWidget(self.save_button)
        actions.addWidget(self.test_tavily_button)
        actions.addWidget(self.test_deepseek_button)
        actions.addStretch()
        box.addLayout(actions)
        box.addWidget(self.status)
        root.addWidget(settings_panel)
        note = QLabel("提示：首次使用请分别填写 Tavily 与 DeepSeek Key。DeepSeek 默认地址为 https://api.deepseek.com，默认模型为 deepseek-chat。")
        note.setWordWrap(True)
        note.setObjectName("helperText")
        root.addWidget(note)
        root.addStretch()
        self.save_button.clicked.connect(self.save)
        self.test_tavily_button.clicked.connect(lambda: self.test_connection("tavily"))
        self.test_deepseek_button.clicked.connect(lambda: self.test_connection("deepseek"))

    def _secret_control(self, editor: QLineEdit) -> tuple[QWidget, QToolButton]:
        container = QWidget()
        layout = QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        button = QToolButton()
        button.setObjectName("revealButton")
        button.setText("显示")
        button.setCheckable(True)
        button.setToolTip("显示 API Key")
        button.setAccessibleName("显示或隐藏 API Key")
        button.toggled.connect(
            lambda visible, field=editor, toggle=button: self._toggle_secret_visibility(
                field, toggle, visible
            )
        )
        layout.addWidget(editor, 1)
        layout.addWidget(button)
        return container, button

    @staticmethod
    def _toggle_secret_visibility(
        editor: QLineEdit, button: QToolButton, visible: bool
    ) -> None:
        editor.setEchoMode(
            QLineEdit.EchoMode.Normal if visible else QLineEdit.EchoMode.Password
        )
        button.setText("隐藏" if visible else "显示")
        button.setToolTip("隐藏 API Key" if visible else "显示 API Key")

    def _configure_secret_autosave(self) -> None:
        self._secret_save_timer = QTimer(self)
        self._secret_save_timer.setSingleShot(True)
        self._secret_save_timer.setInterval(700)
        self._secret_save_timer.timeout.connect(self._autosave_secrets)
        self.tavily_key.textEdited.connect(self._schedule_secret_autosave)
        self.deepseek_key.textEdited.connect(self._schedule_secret_autosave)
        self.tavily_key.editingFinished.connect(self._flush_secret_autosave)
        self.deepseek_key.editingFinished.connect(self._flush_secret_autosave)
        application = QApplication.instance()
        if application is not None:
            application.aboutToQuit.connect(self._flush_secret_autosave)

    def _schedule_secret_autosave(self, _text: str) -> None:
        self.status.setText("API Key 待保存…")
        self._secret_save_timer.start()

    def _autosave_secrets(self) -> None:
        self._persist_settings("API Key 已自动保存")

    def _flush_secret_autosave(self) -> None:
        if self._secret_save_timer.isActive():
            self._secret_save_timer.stop()
            self._autosave_secrets()

    def current_settings(self) -> AppSettings:
        return AppSettings(
            tavily_api_key=self.tavily_key.text().strip(),
            deepseek_api_key=self.deepseek_key.text().strip(),
            deepseek_base_url=self.base_url.text().strip() or "https://api.deepseek.com",
            deepseek_model=self.model.text().strip() or "deepseek-chat",
            output_dir=self.output_dir.text().strip() or "outputs",
            request_timeout=self.timeout.value(),
            max_retries=2,
        )

    def reload(self) -> None:
        settings = self.store.load()
        self.tavily_key.setText(settings.tavily_api_key)
        self.deepseek_key.setText(settings.deepseek_api_key)
        self.base_url.setText(settings.deepseek_base_url)
        self.model.setText(settings.deepseek_model)
        self.output_dir.setText(settings.output_dir)
        self.timeout.setValue(settings.request_timeout)

    def save(self) -> None:
        self._secret_save_timer.stop()
        self._persist_settings("设置已保存")

    def _persist_settings(self, success_message: str) -> bool:
        try:
            self.store.save(self.current_settings())
        except OSError as exc:
            self.status.setText("保存失败")
            QMessageBox.critical(self, "保存失败", str(exc))
            return False
        self.status.setText(success_message)
        self.settings_saved.emit()
        return True

    def choose_output_dir(self) -> None:
        initial = str(self.current_settings().resolved_output_dir)
        path = QFileDialog.getExistingDirectory(self, "选择报告输出目录", initial)
        if path:
            try:
                relative = Path(path).resolve().relative_to(Path.cwd().resolve())
                self.output_dir.setText(str(relative))
            except ValueError:
                self.output_dir.setText(path)

    def test_connection(self, service: str) -> None:
        settings = self.current_settings()
        key = settings.tavily_api_key if service == "tavily" else settings.deepseek_api_key
        if not key:
            QMessageBox.warning(self, "缺少 API Key", f"请先填写 {service.title()} API Key。")
            return
        self._secret_save_timer.stop()
        if not self._persist_settings("API Key 已保存，正在测试连接…"):
            return
        button = self.test_tavily_button if service == "tavily" else self.test_deepseek_button
        button.setEnabled(False)
        self.status.setText("正在测试连接…")
        thread = QThread(self)
        worker = ConnectionTestWorker(settings, service)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.finished.connect(lambda message, t=thread, b=button: self._test_done(message, t, b, False))
        worker.error.connect(lambda message, t=thread, b=button: self._test_done(message, t, b, True))
        thread.finished.connect(lambda t=thread, w=worker: self._remove_test_job(t, w))
        self._test_jobs.append((thread, worker))
        thread.start()

    def _test_done(self, message: str, thread: QThread, button: QPushButton, failed: bool) -> None:
        button.setEnabled(True)
        self.status.setText(("连接失败：" if failed else "") + message)
        if thread.isRunning():
            thread.quit()

    def _remove_test_job(self, thread: QThread, worker: ConnectionTestWorker) -> None:
        if (thread, worker) in self._test_jobs:
            self._test_jobs.remove((thread, worker))
        worker.deleteLater()
        thread.deleteLater()
