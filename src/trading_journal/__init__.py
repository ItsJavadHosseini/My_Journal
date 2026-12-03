"""Trading Journal: a local trading journal (desktop app + REST API).

``main`` launches the PySide6 desktop application. The Qt imports are
kept inside the function so that importing the API package does not load
the GUI toolkit.
"""

from __future__ import annotations

__version__ = "0.1.0"

__all__ = ["__version__", "main"]


def main() -> int:
    """Run the desktop application (console script ``trading-journal``)."""
    from PySide6.QtWidgets import QApplication, QMessageBox

    from trading_journal.services.import_service import ImportService
    from trading_journal.storage.database import Database
    from trading_journal.ui import theme
    from trading_journal.ui.main_window import MainWindow

    app = QApplication([])
    app.setApplicationName("Trading Journal")
    app.setOrganizationName("Trading Journal")

    theme.configure_application(app)

    try:
        database = Database()
        # initialize() applies the shared Alembic schema and bootstraps
        # any tables the desktop application needs.
        database.initialize()

        import_service = ImportService(database)
        window = MainWindow(import_service)
        window.show()

    except Exception as exc:  # pragma: no cover - GUI startup failures
        QMessageBox.critical(
            None,
            "Trading Journal — Startup Error",
            f"The application could not start.\n\n{exc}",
        )
        return 1

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
