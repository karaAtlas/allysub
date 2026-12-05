from PyQt6.QtCore import QPoint, QRect, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QGuiApplication, QPainter, QPen
from PyQt6.QtWidgets import QWidget


class RegionSelector(QWidget):
    region_selected = pyqtSignal(int, int, int, int)

    def __init__(self) -> None:
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setCursor(Qt.CursorShape.CrossCursor)

        self._origin = QPoint()
        self._current = QPoint()
        self._selecting = False

        # Tüm ekranı (birincil monitör) kapla
        screen = QGuiApplication.primaryScreen()
        if screen:
            self.setGeometry(screen.geometry())

    def showEvent(self, event) -> None:
        self._origin = QPoint()
        self._current = QPoint()
        self._selecting = False
        super().showEvent(event)
        self.activateWindow()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._origin = event.pos()
            self._current = event.pos()
            self._selecting = True
            self.update()
        elif event.button() == Qt.MouseButton.RightButton:
            self.close()

    def mouseMoveEvent(self, event) -> None:
        if self._selecting:
            self._current = event.pos()
            self.update()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._selecting:
            self._selecting = False
            rect = QRect(self._origin, self._current).normalized()
            self.close()
            if rect.width() > 10 and rect.height() > 10:
                self.region_selected.emit(
                    rect.x(), rect.y(), rect.width(), rect.height()
                )

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.close()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        # Ekranı hafif karart
        painter.fillRect(self.rect(), QColor(0, 0, 0, 110))

        if self._selecting:
            rect = QRect(self._origin, self._current).normalized()
            # Seçilen alanı temizle (şeffaf bırak)
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
            painter.fillRect(rect, Qt.GlobalColor.transparent)

            # Seçim çerçevesini çiz
            painter.setCompositionMode(
                QPainter.CompositionMode.CompositionMode_SourceOver
            )
            painter.setPen(QPen(QColor("#3B82F6"), 2, Qt.PenStyle.SolidLine))
            painter.drawRect(rect)