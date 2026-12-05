"""Application shell widgets: page header, account switcher, toasts, scrolling."""

from __future__ import annotations

from uuid import UUID

from PySide6.QtCore import QPoint, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QFont,
    QFontMetrics,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPen,
)
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QVBoxLayout,
    QWidget,
)

from trading_journal.ui import theme

from . import icons


class PageHeader(QWidget):
    """Page title, live context line and right-aligned actions."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self.setObjectName("header")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        text = QVBoxLayout()
        text.setSpacing(3)

        self.title_label = QLabel("Dashboard")
        self.title_label.setObjectName("pageTitle")

        self.context_label = QLabel("")
        self.context_label.setObjectName("pageContext")

        text.addWidget(self.title_label)
        text.addWidget(self.context_label)

        self._actions = QHBoxLayout()
        self._actions.setSpacing(10)

        layout.addLayout(text, 1)
        layout.addLayout(self._actions, 0)

    def set_page(self, title: str, context: str = "") -> None:
        self.title_label.setText(title)
        self.context_label.setText(context)

    def set_context(self, context: str) -> None:
        self.context_label.setText(context)

    def add_action(self, widget: QWidget) -> QWidget:
        self._actions.addWidget(widget)
        return widget


class _AccountDelegate(QStyledItemDelegate):
    """Two-line account row: name, metadata, and an active marker."""

    ROW_HEIGHT = 56

    def sizeHint(self, option, index) -> QSize:  # noqa: N802 - Qt API
        return QSize(0, self.ROW_HEIGHT)

    def paint(self, painter: QPainter, option, index) -> None:  # noqa: N802
        painter.save()

        rect = option.rect.adjusted(4, 2, -4, -2)

        if option.state & QStyle.StateFlag.State_MouseOver:
            painter.setBrush(theme_qcolor(theme.HOVER))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(rect, 8, 8)

        name = str(index.data(Qt.ItemDataRole.DisplayRole) or "")
        meta = str(index.data(Qt.ItemDataRole.UserRole + 1) or "")
        active = bool(index.data(Qt.ItemDataRole.UserRole + 2))

        font = QFont(option.font)
        font.setPointSizeF(10.5)
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        painter.setPen(theme_qcolor(theme.TEXT_PRIMARY))
        painter.drawText(
            rect.adjusted(12, 8, -40, -26),
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            name,
        )

        font.setPointSizeF(8.5)
        font.setWeight(QFont.Weight.Normal)
        painter.setFont(font)
        painter.setPen(theme_qcolor(theme.TEXT_MUTED))
        painter.drawText(
            rect.adjusted(12, 26, -40, -8),
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            meta,
        )

        if active:
            painter.setBrush(theme_qcolor(theme.ACCENT))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPoint(rect.right() - 14, rect.center().y()), 3, 3)

        painter.restore()


def theme_qcolor(value: str):
    """Small indirection so this module has a single Qt colour import."""
    from PySide6.QtGui import QColor

    return QColor(value)


class _AccountPopup(QFrame):
    """Popover listing accounts and offering account creation."""

    chosen = Signal(object)
    create = Signal()

    def __init__(
        self,
        accounts: list,
        active_id: UUID | None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            parent,
            Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint,
        )

        self.setObjectName("accountPopup")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(4)

        self.list_widget = QListWidget()
        self.list_widget.setObjectName("accountList")
        self.list_widget.setFrameShape(QFrame.Shape.NoFrame)
        self.list_widget.setMouseTracking(True)
        self.list_widget.setUniformItemSizes(True)
        self.list_widget.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.list_widget.setItemDelegate(_AccountDelegate(self.list_widget))

        if accounts:
            for account in accounts:
                item = QListWidgetItem(account.name)
                item.setSizeHint(QSize(0, _AccountDelegate.ROW_HEIGHT))
                item.setData(Qt.ItemDataRole.UserRole, account.account_id)
                item.setData(
                    Qt.ItemDataRole.UserRole + 1,
                    " · ".join(
                        value
                        for value in (
                            account.broker,
                            account.platform,
                            account.currency,
                        )
                        if value
                    )
                    or "No account details",
                )
                item.setData(
                    Qt.ItemDataRole.UserRole + 2,
                    account.account_id == active_id,
                )
                self.list_widget.addItem(item)
            visible_rows = min(len(accounts), 5)
            self.list_widget.setFixedHeight(
                visible_rows * _AccountDelegate.ROW_HEIGHT + 4
            )
        else:
            empty = QListWidgetItem("No accounts yet")
            empty.setFlags(Qt.ItemFlag.NoItemFlags)
            empty.setSizeHint(QSize(0, 44))
            self.list_widget.addItem(empty)
            self.list_widget.setFixedHeight(48)

        self.create_button = QPushButton("New account")
        self.create_button.setObjectName("popupAction")
        self.create_button.setIcon(icons.icon("plus", theme.TEXT_SECONDARY, 16))
        self.create_button.setCursor(Qt.CursorShape.PointingHandCursor)

        layout.addWidget(self.list_widget)
        layout.addWidget(self.create_button)

        self.list_widget.itemClicked.connect(self._choose)
        self.create_button.clicked.connect(self._request_create)

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        """Paint the panel: QSS does not fill translucent popup windows."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setBrush(theme_qcolor(theme.RAISED))
        painter.setPen(QPen(theme_qcolor(theme.BORDER_STRONG), 1))
        painter.drawRoundedRect(
            self.rect().adjusted(0, 0, -1, -1),
            10,
            10,
        )

    def _choose(self, item: QListWidgetItem) -> None:
        account_id = item.data(Qt.ItemDataRole.UserRole)
        if account_id is not None:
            self.chosen.emit(account_id)
        self.close()

    def _request_create(self) -> None:
        self.close()
        self.create.emit()


class AccountSwitcher(QFrame):
    """The single active-account control in the application shell."""

    account_selected = Signal(object)
    create_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self.setObjectName("accountSwitcher")
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setFixedSize(248, 40)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setToolTip("Switch the active trading account")

        self._accounts: list = []
        self._active_id: UUID | None = None
        self._popup: _AccountPopup | None = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 4, 10, 4)
        layout.setSpacing(8)

        text = QVBoxLayout()
        text.setSpacing(1)

        self.name_label = QLabel("No account selected")
        self.name_label.setObjectName("switcherName")

        self.meta_label = QLabel("Create your first account")
        self.meta_label.setObjectName("switcherMeta")

        text.addWidget(self.name_label)
        text.addWidget(self.meta_label)

        self.chevron = QLabel()
        self.chevron.setPixmap(
            icons.pixmap("chevron", theme.TEXT_MUTED, 16)
        )

        layout.addLayout(text, 1)
        layout.addWidget(self.chevron, 0, Qt.AlignmentFlag.AlignVCenter)

    # -- data ---------------------------------------------------------
    def set_accounts(
        self,
        accounts: list,
        active_id: UUID | None,
    ) -> None:
        self._accounts = list(accounts)
        self._active_id = active_id

        active = next(
            (
                account
                for account in self._accounts
                if account.account_id == active_id
            ),
            None,
        )

        if active is None:
            self.name_label.setText("No account selected")
            self.meta_label.setText("Create your first account")
            self.setToolTip("No account yet — create one to start journaling")
            return

        self._set_elided(active.name)

        details = " · ".join(
            value
            for value in (active.broker, active.platform, active.currency)
            if value
        )
        self.meta_label.setText(details or "No account details")
        self.setToolTip(f"Active account: {active.name}")

    def _set_elided(self, text: str) -> None:
        """Keep a long account name from colliding with the chevron."""
        label = self.name_label
        label.ensurePolished()

        metrics = QFontMetrics(label.font())
        available = max(120, self.width() - 46)

        if metrics.horizontalAdvance(text) <= available:
            label.setText(text)
            return

        label.setText(
            metrics.elidedText(
                text,
                Qt.TextElideMode.ElideRight,
                available,
            )
        )

    # -- interaction --------------------------------------------------
    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._toggle_popup()
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() in (
            Qt.Key.Key_Return,
            Qt.Key.Key_Enter,
            Qt.Key.Key_Space,
            Qt.Key.Key_Down,
        ):
            self._toggle_popup()
            return
        super().keyPressEvent(event)

    def _toggle_popup(self) -> None:
        if self._popup is not None:
            self._popup.close()
            return

        popup = _AccountPopup(self._accounts, self._active_id, self)
        popup.setFixedWidth(self.width() + 48)
        popup.chosen.connect(self._on_chosen)
        popup.create.connect(self.create_requested.emit)
        popup.destroyed.connect(self._clear_popup)
        popup.adjustSize()

        self._popup = popup
        popup.move(self.mapToGlobal(QPoint(0, self.height() + 6)))
        popup.show()
        popup.raise_()
        popup.list_widget.setFocus()

    def _clear_popup(self, *_args) -> None:
        self._popup = None

    def _on_chosen(self, account_id: UUID) -> None:
        if account_id != self._active_id:
            self.account_selected.emit(account_id)


class Toast(QFrame):
    """A transient, non-modal notification."""

    closed = Signal(object)

    def __init__(
        self,
        text: str,
        severity: str = "info",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)

        self.setObjectName("toast")
        self.setProperty("severity", severity)
        self.style().unpolish(self)
        self.style().polish(self)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(10)

        self.label = QLabel(text)
        self.label.setObjectName("toastText")
        self.label.setWordWrap(True)

        layout.addWidget(self.label)

        QTimer.singleShot(4200, self._dismiss)

    def _dismiss(self) -> None:
        self.closed.emit(self)
        self.hide()
        self.deleteLater()


class ToastHost(QWidget):
    """Overlay that stacks toasts in the bottom-right of its parent."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)

        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)

        self._toasts: list[Toast] = []

    def show_toast(self, text: str, severity: str = "info") -> None:
        toast = Toast(text, severity, self)
        toast.closed.connect(self._remove)
        self._toasts.append(toast)
        toast.show()
        toast.raise_()
        self.reposition()

    def _remove(self, toast: Toast) -> None:
        if toast in self._toasts:
            self._toasts.remove(toast)

    def reposition(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return

        self.setGeometry(parent.rect())
        self.raise_()

        bottom = self.height() - 18

        for toast in reversed(self._toasts):
            toast.setFixedWidth(min(440, max(300, toast.sizeHint().width())))
            toast.adjustSize()
            bottom -= toast.height()
            toast.move(self.width() - toast.width() - 26, bottom)
            bottom -= 10


class ScrollPage(QScrollArea):
    """Vertical scroll host so no page content is ever clipped."""

    def __init__(self, page: QWidget, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.viewport().setAutoFillBackground(False)
        self.setWidget(page)
