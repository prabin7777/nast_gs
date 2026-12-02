"""Pop-out support: open any panel in its own window and dock it back.

The same widget instance is moved into a separate window (nothing is copied),
so every button, timer and signal keeps working exactly as before. Closing the
window, or pressing "Dock back", returns the panel to where it was.
"""
from __future__ import annotations

from typing import Optional

from PyQt6 import QtCore, QtGui, QtWidgets


def _inherited_stylesheet(widget: QtWidgets.QWidget) -> str:
    """Stylesheets set on the panel's ancestors, outermost first.

    A panel taken out of its parent would otherwise lose styling that the
    parent applied (for example the TLE panel's rounded style).
    """
    sheets = []
    w = widget.parentWidget()

    while w is not None:
        sheet = w.styleSheet()
        if sheet:
            sheets.append(sheet)
        w = w.parentWidget()

    return "\n".join(reversed(sheets))


class _PopOutWindow(QtWidgets.QWidget):
    def __init__(self, controller: "PopOutController", title: str, parent: Optional[QtWidgets.QWidget]):
        super().__init__(parent, QtCore.Qt.WindowType.Window)
        self._controller = controller
        self.setWindowTitle(title)
        self.setObjectName("PopOutWindow")

        if parent is not None and not parent.windowIcon().isNull():
            self.setWindowIcon(parent.windowIcon())

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(0)

    def closeEvent(self, event: QtGui.QCloseEvent):
        self._controller.dock()
        super().closeEvent(event)


class PopOutController(QtCore.QObject):
    """Adds a small pop-out button to the top-right corner of a panel."""

    def __init__(self, widget: QtWidgets.QWidget, title: str, window_size: Optional[QtCore.QSize] = None):
        super().__init__(widget)

        self.window_size = window_size
        self.widget = widget
        self.title = title
        self.window: Optional[_PopOutWindow] = None
        self.placeholder: Optional[QtWidgets.QWidget] = None
        self._layout: Optional[QtWidgets.QBoxLayout] = None
        self._stretch = 0
        self._docking = False

        self.button = QtWidgets.QToolButton(widget)
        self.button.setObjectName("PopOutButton")
        self.button.setText("⧉")  # two joined squares
        self.button.setToolTip(f"Open {title} in a separate window")
        self.button.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.button.setAutoRaise(True)
        self.button.setFixedSize(18, 16)
        self.button.setStyleSheet(
            "QToolButton#PopOutButton { border: none; padding: 0px; font-size: 11px; }"
            "QToolButton#PopOutButton:hover { background: rgba(127,127,127,0.30); border-radius: 3px; }"
        )
        self.button.clicked.connect(self.toggle)

        widget.installEventFilter(self)
        self._reposition()
        self.button.raise_()
        self.button.show()

    # ---- button placement -------------------------------------------------
    def eventFilter(self, obj, event):
        if obj is self.widget and event.type() in (
            QtCore.QEvent.Type.Resize,
            QtCore.QEvent.Type.Show,
            QtCore.QEvent.Type.LayoutRequest,
        ):
            self._reposition()

        return False

    def _reposition(self):
        x = max(0, self.widget.width() - self.button.width() - 4)
        self.button.move(x, 0)
        self.button.raise_()

    # ---- pop out / dock ---------------------------------------------------
    def is_popped(self) -> bool:
        return self.window is not None

    def toggle(self):
        if self.is_popped():
            self.dock()
        else:
            self.pop_out()

    def pop_out(self):
        if self.is_popped():
            self.window.raise_()
            self.window.activateWindow()
            return

        parent = self.widget.parentWidget()
        layout = parent.layout() if parent is not None else None

        if not isinstance(layout, QtWidgets.QBoxLayout):
            return

        index = layout.indexOf(self.widget)

        if index < 0:
            return

        self._layout = layout
        self._stretch = layout.stretch(index)
        style = _inherited_stylesheet(self.widget)
        size = self.widget.size()

        self.placeholder = self._make_placeholder()
        layout.insertWidget(index, self.placeholder, 0)
        layout.removeWidget(self.widget)

        self.window = _PopOutWindow(self, self.title, self.widget.window())
        if style:
            self.window.setStyleSheet(style)

        self.window.layout().addWidget(self.widget, 1)
        self.window.layout().addStretch(0)
        self.widget.show()

        w = max(380, size.width() + 16)
        h = max(160, size.height() + 16)
        if self.window_size is not None:
            w = max(w, self.window_size.width())
            h = max(h, self.window_size.height())
        self.window.resize(w, h)
        self._place_window()
        self.window.show()

        self.button.setText("↙")  # arrow pointing back into the main window
        self.button.setToolTip(f"Dock {self.title} back into the main window")

    def dock(self):
        if self.window is None or self._docking:
            return

        self._docking = True

        try:
            window = self.window
            self.window = None
            layout = self._layout
            placeholder = self.placeholder
            self.placeholder = None

            window.layout().removeWidget(self.widget)

            if layout is not None and placeholder is not None:
                index = layout.indexOf(placeholder)
                layout.insertWidget(max(0, index), self.widget, self._stretch)
                layout.removeWidget(placeholder)
                placeholder.deleteLater()
            elif layout is not None:
                layout.addWidget(self.widget, self._stretch)

            self.widget.show()
            window.hide()
            window.deleteLater()

            self.button.setText("⧉")
            self.button.setToolTip(f"Open {self.title} in a separate window")
            self._reposition()
        finally:
            self._docking = False

    def _make_placeholder(self) -> QtWidgets.QWidget:
        bar = QtWidgets.QFrame()
        bar.setObjectName("PopOutPlaceholder")
        bar.setFrameShape(QtWidgets.QFrame.Shape.StyledPanel)
        bar.setFixedHeight(30)

        row = QtWidgets.QHBoxLayout(bar)
        row.setContentsMargins(8, 2, 4, 2)
        row.setSpacing(6)

        label = QtWidgets.QLabel(f"{self.title}: open in a separate window")
        label.setStyleSheet("font-style: italic;")

        show_btn = QtWidgets.QPushButton("Show")
        show_btn.setFixedHeight(22)
        show_btn.setToolTip("Bring the window to the front")
        show_btn.clicked.connect(self.pop_out)

        dock_btn = QtWidgets.QPushButton("Dock back")
        dock_btn.setFixedHeight(22)
        dock_btn.clicked.connect(self.dock)

        row.addWidget(label, 1)
        row.addWidget(show_btn, 0)
        row.addWidget(dock_btn, 0)

        return bar

    def _place_window(self):
        try:
            main = self.widget.window() if self.window is None else self.window.parentWidget()
            anchor = self.placeholder.mapToGlobal(QtCore.QPoint(0, 0)) if self.placeholder else None

            if anchor is None and main is not None:
                anchor = main.geometry().center()

            screen = QtGui.QGuiApplication.screenAt(anchor) or QtGui.QGuiApplication.primaryScreen()
            area = screen.availableGeometry()
            x = min(max(area.left(), anchor.x() + 30), area.right() - self.window.width())
            y = min(max(area.top(), anchor.y() + 30), area.bottom() - self.window.height())
            self.window.move(x, y)
        except Exception:
            pass


def add_popout(widget: QtWidgets.QWidget, title: str, window_size: Optional[QtCore.QSize] = None) -> Optional[PopOutController]:
    if widget is None or getattr(widget, "_popout_controller", None) is not None:
        return getattr(widget, "_popout_controller", None)

    controller = PopOutController(widget, title, window_size)
    widget._popout_controller = controller
    return controller
