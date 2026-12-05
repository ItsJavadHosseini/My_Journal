"""Minimal line icons drawn with ``QPainterPath``.

No image assets and no extra dependency: each glyph is a path on a 24-unit
grid, rendered at 2x for crisp edges on high-DPI displays.
"""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

GRID = 24.0


def _shape(name: str) -> QPainterPath:
    """Return the 24-unit path for an icon name."""
    path = QPainterPath()

    if name == "dashboard":
        for x, y in ((3, 3), (13, 3), (3, 13), (13, 13)):
            path.addRoundedRect(QRectF(x, y, 8, 8), 2, 2)

    elif name == "trades":
        path.moveTo(7.5, 3)
        path.lineTo(7.5, 21)
        path.moveTo(16.5, 3)
        path.lineTo(16.5, 21)
        path.addRoundedRect(QRectF(4.5, 7, 6, 8), 1.5, 1.5)
        path.addRoundedRect(QRectF(13.5, 10, 6, 7), 1.5, 1.5)

    elif name == "performance":
        path.moveTo(3, 16.5)
        path.lineTo(9, 10.5)
        path.lineTo(13, 14.5)
        path.lineTo(21, 6)
        path.moveTo(14.5, 6)
        path.lineTo(21, 6)
        path.lineTo(21, 12.5)

    elif name == "behavior":
        path.addRoundedRect(QRectF(3.5, 12, 4, 8.5), 1, 1)
        path.addRoundedRect(QRectF(10, 7, 4, 13.5), 1, 1)
        path.addRoundedRect(QRectF(16.5, 10, 4, 10.5), 1, 1)

    elif name == "accounts":
        path.addRoundedRect(QRectF(3, 6, 18, 13), 2.5, 2.5)
        path.moveTo(3, 10)
        path.lineTo(21, 10)
        path.moveTo(17.5, 14.5)
        path.lineTo(17.5, 14.5)

    elif name == "import":
        path.moveTo(12, 4)
        path.lineTo(12, 15)
        path.moveTo(7.5, 10.5)
        path.lineTo(12, 15)
        path.lineTo(16.5, 10.5)
        path.moveTo(4, 17)
        path.lineTo(4, 19.5)
        path.lineTo(20, 19.5)
        path.lineTo(20, 17)

    elif name == "plus":
        path.moveTo(12, 5)
        path.lineTo(12, 19)
        path.moveTo(5, 12)
        path.lineTo(19, 12)

    elif name == "chevron":
        path.moveTo(7.5, 10)
        path.lineTo(12, 14.5)
        path.lineTo(16.5, 10)

    elif name == "check":
        path.moveTo(5, 12.5)
        path.lineTo(10, 17.5)
        path.lineTo(19.5, 7)

    elif name == "info":
        path.addEllipse(QPointF(12, 12), 8.5, 8.5)
        path.moveTo(12, 11)
        path.lineTo(12, 16.5)
        path.moveTo(12, 7.8)
        path.lineTo(12, 7.8)

    return path


def pixmap(
    name: str,
    color: str,
    size: int = 18,
    *,
    scale: int = 2,
) -> QPixmap:
    """Render an icon to a pixmap at the given colour and logical size."""
    canvas = QPixmap(size * scale, size * scale)
    canvas.setDevicePixelRatio(scale)
    canvas.fill(Qt.GlobalColor.transparent)

    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.scale(size / GRID, size / GRID)

    pen = QPen(QColor(color))
    pen.setWidthF(1.8)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(_shape(name))

    if name == "accounts":
        painter.setBrush(QColor(color))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(17.5, 14.5), 1.6, 1.6)

    painter.end()
    return canvas


def icon(name: str, color: str, size: int = 18) -> QIcon:
    """An ``QIcon`` of a named glyph."""
    return QIcon(pixmap(name, color, size))
