from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget


class SubtitleOverlay(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.label = QLabel("")
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setWordWrap(True)
        layout.addWidget(self.label)

        self.update_appearance("Segoe UI", 22, "#FFFFFF")

    def update_appearance(
        self, font_family: str, font_size: int, font_color: str = "#FFFFFF"
    ) -> None:
        self.label.setStyleSheet(
            f"""
            QLabel {{
                color: {font_color};
                background-color: rgba(15, 23, 42, 185);
                font-family: "{font_family}";
                font-size: {font_size}pt;
                font-weight: bold;
                padding: 10px 18px;
                border-radius: 10px;
            }}
            """
        )

    def show_subtitle(self, text: str) -> None:
        if not text.strip():
            self.hide()
            return

        self.label.setText(text)
        self.adjustSize()

        screen = QApplication.primaryScreen().availableGeometry()
        max_width = int(screen.width() * 0.72)
        self.label.setMaximumWidth(max_width)
        self.adjustSize()

        x = screen.x() + (screen.width() - self.width()) // 2
        y = screen.y() + screen.height() - self.height() - 75
        self.move(x, y)
        self.show()