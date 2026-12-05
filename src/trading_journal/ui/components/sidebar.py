"""Navigation sidebar for the Trading Journal application."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from trading_journal import __version__
from trading_journal.ui import theme

from . import icons


class NavButton(QPushButton):
    """Sidebar destination with an icon and an active state."""

    def __init__(
        self,
        page_id: str,
        label: str,
        icon_name: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(label, parent)

        self.page_id = page_id
        self.icon_name = icon_name

        self.setObjectName("navButton")
        self.setCheckable(True)
        self.setFixedHeight(36)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setIconSize(QSize(18, 18))
        self.setIcon(icons.icon(icon_name, theme.TEXT_SECONDARY))
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def set_active(self, active: bool) -> None:
        self.blockSignals(True)
        self.setChecked(active)
        self.blockSignals(False)
        self.setIcon(
            icons.icon(
                self.icon_name,
                theme.ACCENT if active else theme.TEXT_SECONDARY,
            )
        )


class Sidebar(QFrame):
    """Grouped navigation that emits the selected page identifier."""

    page_changed = Signal(str)

    SECTIONS = (
        ("WORKSPACE", (("overview", "Dashboard", "dashboard"),)),
        (
            "TRADING",
            (
                ("trade_explorer", "Trades", "trades"),
                ("performance", "Performance", "performance"),
                ("behavior", "Behavior", "behavior"),
            ),
        ),
        ("DATA", (("accounts", "Accounts", "accounts"),)),
    )

    #: Flat list of destinations, kept for callers that iterate pages.
    PAGES = [entry for _, entries in SECTIONS for entry in entries]

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self.setObjectName("sidebar")
        self.setFixedWidth(232)

        self._buttons: dict[str, NavButton] = {}
        self._active_page: str | None = None

        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 20, 14, 16)
        layout.setSpacing(2)

        layout.addWidget(self._build_brand())
        layout.addSpacing(18)

        for index, (caption, entries) in enumerate(self.SECTIONS):
            if index:
                layout.addSpacing(14)

            caption_label = QLabel(caption)
            caption_label.setObjectName("sectionCaption")
            caption_label.setContentsMargins(10, 0, 0, 4)
            layout.addWidget(caption_label)

            for page_id, label, icon_name in entries:
                button = NavButton(page_id, label, icon_name)
                button.clicked.connect(
                    lambda checked=False, key=page_id: self.set_active_page(key)
                )
                self._buttons[page_id] = button
                layout.addWidget(button)

        layout.addStretch()
        layout.addWidget(self._build_footer())

        self.set_active_page("overview", emit_signal=False)

    @staticmethod
    def _build_brand() -> QWidget:
        brand = QWidget()
        brand.setObjectName("sidebarChrome")

        layout = QHBoxLayout(brand)
        layout.setContentsMargins(8, 0, 0, 0)
        layout.setSpacing(10)

        mark = QFrame()
        mark.setObjectName("brandMark")
        mark.setFixedSize(34, 34)

        mark_layout = QVBoxLayout(mark)
        mark_layout.setContentsMargins(0, 0, 0, 0)

        initials = QLabel("TJ")
        initials.setObjectName("brandMarkText")
        initials.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mark_layout.addWidget(initials)

        wordmark = QVBoxLayout()
        wordmark.setSpacing(0)

        name = QLabel("Trading Journal")
        name.setObjectName("brandName")

        tagline = QLabel("Discipline, measured")
        tagline.setObjectName("brandTagline")

        wordmark.addWidget(name)
        wordmark.addWidget(tagline)

        layout.addWidget(mark)
        layout.addLayout(wordmark, 1)

        return brand

    @staticmethod
    def _build_footer() -> QWidget:
        footer = QWidget()
        footer.setObjectName("sidebarChrome")

        layout = QVBoxLayout(footer)
        layout.setContentsMargins(10, 0, 0, 0)
        layout.setSpacing(1)

        storage = QLabel("Local database")
        storage.setObjectName("brandTagline")

        version = QLabel(f"v{__version__}")
        version.setObjectName("brandTagline")

        layout.addWidget(storage)
        layout.addWidget(version)

        return footer

    def set_active_page(
        self,
        page_id: str,
        emit_signal: bool = True,
    ) -> None:
        """Highlight a page and optionally notify the main window."""
        if page_id not in self._buttons:
            raise ValueError(f"Unknown page identifier: {page_id}")

        self._active_page = page_id

        for key, button in self._buttons.items():
            button.set_active(key == page_id)

        if emit_signal:
            self.page_changed.emit(page_id)

    @property
    def active_page(self) -> str | None:
        return self._active_page
