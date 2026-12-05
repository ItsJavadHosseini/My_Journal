"""Central visual system for Trading Journal.

One source of truth for colour, type, spacing and control styling. Pages
should consume the semantic tokens (``POSITIVE``/``NEGATIVE``/``CAUTION``)
rather than raw colours, and avoid inline stylesheets.

The legacy names (``GREEN``, ``RED``, ``GOLD``, ``SURFACE_ALT``...) are kept
as aliases so pages can be migrated incrementally.
"""

from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette

# --- surfaces -------------------------------------------------------------
CANVAS = "#0A0B0D"
SURFACE = "#101216"
RAISED = "#15181D"
HOVER = "#1A1E24"
BORDER = "#1C2128"
BORDER_STRONG = "#2A313A"
SELECTION = "#1E2833"

# --- text -----------------------------------------------------------------
TEXT_PRIMARY = "#E9EDF2"
TEXT_SECONDARY = "#98A2B1"
TEXT_MUTED = "#66707E"

# --- data semantics -------------------------------------------------------
POSITIVE = "#2FD08A"
POSITIVE_HOVER = "#4DE0A0"
NEGATIVE = "#F2555A"
NEGATIVE_DIM = "#25141A"
NEGATIVE_BORDER = "#4A2229"
CAUTION = "#E2B45C"
INFO = "#6E9BFF"
ACCENT = "#C8A96A"
ACCENT_HOVER = "#D9BE85"
ACCENT_INK = "#181208"

# --- backwards-compatible aliases ----------------------------------------
BACKGROUND = CANVAS
SURFACE_ALT = RAISED
GREEN = POSITIVE
GREEN_HOVER = POSITIVE_HOVER
GOLD = ACCENT
RED = NEGATIVE
BLUE = INFO

FONT_CANDIDATES = ("Segoe UI Variable Text", "Segoe UI", "Inter")
MONO_CANDIDATES = ("Cascadia Mono", "Consolas", "Courier New")
FONT_FAMILY = "Segoe UI"
MONO_FAMILY = "Consolas"
FONT_SIZE = 10

#: Spacing scale used by the shell and components.
SPACE = {"xs": 4, "sm": 8, "md": 12, "lg": 16, "xl": 24, "xxl": 32}


def _build_stylesheet(body_family: str, mono_family: str) -> str:
    """Return the application stylesheet for the resolved font families."""
    return f"""
QWidget {{
    background-color: {CANVAS};
    color: {TEXT_PRIMARY};
    font-family: "{body_family}";
    font-size: {FONT_SIZE}pt;
}}

QMainWindow, QDialog {{
    background-color: {CANVAS};
}}

QLabel {{
    background-color: transparent;
    border: none;
}}

QLabel#pageTitle {{
    font-size: 20pt;
    font-weight: 600;
    color: {TEXT_PRIMARY};
}}

QLabel#pageContext {{
    font-size: 9.5pt;
    color: {TEXT_SECONDARY};
}}

QLabel#sectionCaption {{
    color: {TEXT_MUTED};
    font-size: 8pt;
    font-weight: 600;
}}

QLabel#statusLabel {{
    color: {TEXT_SECONDARY};
    font-size: 9pt;
}}

QLabel#footerMeta {{
    color: {TEXT_MUTED};
    font-size: 9pt;
}}

QLabel#dialogHint {{
    color: {TEXT_MUTED};
    font-size: 9pt;
}}

QFrame#header {{
    background-color: transparent;
}}

QFrame#footer {{
    background-color: {CANVAS};
    border-top: 1px solid {BORDER};
}}

QFrame#sidebar {{
    background-color: {SURFACE};
    border-right: 1px solid {BORDER};
}}

QWidget#sidebarChrome {{
    background-color: transparent;
}}

QFrame#brandMark {{
    background-color: {ACCENT};
    border-radius: 9px;
}}

QLabel#brandMarkText {{
    color: {ACCENT_INK};
    font-size: 13pt;
    font-weight: 700;
}}

QLabel#brandName {{
    color: {TEXT_PRIMARY};
    font-size: 13pt;
    font-weight: 600;
}}

QLabel#brandTagline {{
    color: {TEXT_MUTED};
    font-size: 8pt;
}}

QFrame#accountSwitcher {{
    background-color: {RAISED};
    border: 1px solid {BORDER};
    border-radius: 9px;
}}

QFrame#accountSwitcher:hover {{
    background-color: {HOVER};
    border-color: {BORDER_STRONG};
}}

QFrame#accountSwitcher:focus {{
    border-color: {ACCENT};
}}

QLabel#switcherName {{
    color: {TEXT_PRIMARY};
    font-size: 10pt;
    font-weight: 600;
}}

QLabel#switcherMeta {{
    color: {TEXT_MUTED};
    font-size: 8.5pt;
}}

QFrame#accountPopup {{
    background-color: {RAISED};
    border: 1px solid {BORDER_STRONG};
    border-radius: 10px;
}}

QListWidget#accountList {{
    background-color: transparent;
    border: none;
    outline: none;
}}

QFrame#toast {{
    background-color: {RAISED};
    border: 1px solid {BORDER_STRONG};
    border-radius: 10px;
}}

QFrame#toast[severity="success"] {{
    border-left: 3px solid {POSITIVE};
}}

QFrame#toast[severity="error"] {{
    border-left: 3px solid {NEGATIVE};
}}

QLabel#toastText {{
    color: {TEXT_PRIMARY};
    font-size: 9.5pt;
}}

QPushButton {{
    background-color: {RAISED};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 7px 14px;
    font-weight: 500;
}}

QPushButton:hover {{
    background-color: {HOVER};
    border-color: {BORDER_STRONG};
}}

QPushButton:pressed {{
    background-color: {SURFACE};
}}

QPushButton:focus {{
    border-color: {ACCENT};
}}

QPushButton:disabled {{
    color: {TEXT_MUTED};
    background-color: {SURFACE};
    border-color: {BORDER};
}}

QPushButton#primaryButton {{
    background-color: {ACCENT};
    color: {ACCENT_INK};
    border: 1px solid {ACCENT};
    font-weight: 600;
}}

QPushButton#primaryButton:hover {{
    background-color: {ACCENT_HOVER};
    border-color: {ACCENT_HOVER};
}}

QPushButton#primaryButton:disabled {{
    background-color: {SURFACE};
    color: {TEXT_MUTED};
    border-color: {BORDER};
}}

QPushButton#secondaryButton {{
    background-color: transparent;
    border: 1px solid {BORDER_STRONG};
}}

QPushButton#secondaryButton:hover {{
    background-color: {RAISED};
    border-color: {ACCENT};
}}

QPushButton#ghostButton {{
    background-color: transparent;
    border: 1px solid transparent;
    color: {TEXT_SECONDARY};
}}

QPushButton#ghostButton:hover {{
    background-color: {RAISED};
    color: {TEXT_PRIMARY};
}}

QPushButton#dangerButton {{
    background-color: {NEGATIVE_DIM};
    color: {NEGATIVE};
    border: 1px solid {NEGATIVE_BORDER};
}}

QPushButton#popupAction {{
    background-color: transparent;
    border: none;
    border-radius: 8px;
    padding: 8px 12px;
    text-align: left;
    color: {TEXT_SECONDARY};
    font-weight: 500;
}}

QPushButton#popupAction:hover {{
    background-color: {HOVER};
    color: {TEXT_PRIMARY};
}}

QPushButton#navButton {{
    background-color: transparent;
    border: none;
    border-left: 2px solid transparent;
    border-radius: 8px;
    padding: 0 10px;
    text-align: left;
    color: {TEXT_SECONDARY};
    font-weight: 500;
}}

QPushButton#navButton:hover {{
    background-color: {RAISED};
    color: {TEXT_PRIMARY};
}}

QPushButton#navButton:checked {{
    background-color: {RAISED};
    color: {TEXT_PRIMARY};
    border-left: 2px solid {ACCENT};
    font-weight: 600;
}}

QLineEdit,
QComboBox,
QDateEdit,
QDateTimeEdit,
QSpinBox,
QDoubleSpinBox {{
    background-color: {SURFACE};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 7px 10px;
    selection-background-color: {ACCENT};
    selection-color: {ACCENT_INK};
}}

QLineEdit:focus,
QComboBox:focus,
QDateEdit:focus,
QDateTimeEdit:focus,
QSpinBox:focus,
QDoubleSpinBox:focus {{
    border-color: {ACCENT};
}}

QLineEdit::placeholder {{
    color: {TEXT_MUTED};
}}

QComboBox::drop-down {{
    border: none;
    background: transparent;
    width: 22px;
}}

QComboBox QAbstractItemView {{
    background-color: {RAISED};
    color: {TEXT_PRIMARY};
    selection-background-color: {HOVER};
    selection-color: {TEXT_PRIMARY};
    border: 1px solid {BORDER_STRONG};
    border-radius: 8px;
    outline: none;
    padding: 4px;
}}

QTableWidget,
QTableView {{
    background-color: {SURFACE};
    alternate-background-color: #12161B;
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER};
    border-radius: 10px;
    gridline-color: transparent;
    selection-background-color: {SELECTION};
    selection-color: {TEXT_PRIMARY};
    outline: none;
}}

QTableWidget::item {{
    padding: 4px 8px;
    border: none;
}}

QHeaderView::section {{
    background-color: {SURFACE};
    color: {TEXT_MUTED};
    border: none;
    border-bottom: 1px solid {BORDER};
    padding: 8px 10px;
    font-size: 9pt;
    font-weight: 600;
}}

QTableCornerButton::section {{
    background-color: {SURFACE};
    border: none;
}}

QScrollArea {{
    background-color: transparent;
    border: none;
}}

QScrollArea > QWidget > QWidget {{
    background-color: transparent;
}}

QScrollBar:vertical {{
    background-color: transparent;
    width: 10px;
    margin: 2px 2px 2px 0;
}}

QScrollBar::handle:vertical {{
    background-color: #262E38;
    min-height: 28px;
    border-radius: 4px;
}}

QScrollBar::handle:vertical:hover {{
    background-color: #3A4450;
}}

QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical,
QScrollBar::sub-page:vertical {{
    background: transparent;
    height: 0;
}}

QScrollBar:horizontal {{
    background-color: transparent;
    height: 10px;
    margin: 0 2px 2px 2px;
}}

QScrollBar::handle:horizontal {{
    background-color: #262E38;
    min-width: 28px;
    border-radius: 4px;
}}

QScrollBar::handle:horizontal:hover {{
    background-color: #3A4450;
}}

QScrollBar::add-line:horizontal,
QScrollBar::sub-line:horizontal,
QScrollBar::add-page:horizontal,
QScrollBar::sub-page:horizontal {{
    background: transparent;
    width: 0;
}}

QFrame#panel {{
    background-color: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 12px;
}}

QFrame#metricCard {{
    background-color: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 12px;
}}

QToolTip {{
    background-color: {RAISED};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER_STRONG};
    border-radius: 6px;
    padding: 6px 8px;
    font-size: 9pt;
}}
"""


APP_STYLESHEET = _build_stylesheet(FONT_FAMILY, MONO_FAMILY)


def configure_application(app) -> None:
    """Apply the palette, base font and stylesheet to a ``QApplication``."""
    global FONT_FAMILY, MONO_FAMILY, APP_STYLESHEET

    families = set(QFontDatabase.families())
    FONT_FAMILY = next(
        (family for family in FONT_CANDIDATES if family in families),
        "Segoe UI",
    )
    MONO_FAMILY = next(
        (family for family in MONO_CANDIDATES if family in families),
        "Consolas",
    )
    APP_STYLESHEET = _build_stylesheet(FONT_FAMILY, MONO_FAMILY)

    app.setStyle("Fusion")

    font = QFont(FONT_FAMILY)
    font.setPointSize(FONT_SIZE)
    app.setFont(font)

    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(CANVAS))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(TEXT_PRIMARY))
    palette.setColor(QPalette.ColorRole.Base, QColor(SURFACE))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(RAISED))
    palette.setColor(QPalette.ColorRole.Text, QColor(TEXT_PRIMARY))
    palette.setColor(QPalette.ColorRole.Button, QColor(RAISED))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(TEXT_PRIMARY))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(ACCENT))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(ACCENT_INK))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(RAISED))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(TEXT_PRIMARY))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(TEXT_MUTED))
    palette.setColor(
        QPalette.ColorGroup.Disabled,
        QPalette.ColorRole.Text,
        QColor(TEXT_MUTED),
    )
    palette.setColor(
        QPalette.ColorGroup.Disabled,
        QPalette.ColorRole.WindowText,
        QColor(TEXT_MUTED),
    )

    app.setPalette(palette)
    app.setStyleSheet(APP_STYLESHEET)


def numeric_font(size: float = 10, weight: int = 400) -> QFont:
    """A tabular-figures font for money, prices and counts."""
    font = QFont(MONO_FAMILY)
    font.setPointSizeF(size)
    font.setWeight(QFont.Weight(weight))
    return font
