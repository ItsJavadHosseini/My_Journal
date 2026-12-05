"""UI smoke tests: the shell builds and navigates without a display.

These do not exercise business logic; they guarantee the redesign keeps
every page constructible and that navigation still resolves.
"""

from __future__ import annotations

import os

import pytest

# Must be set before PySide6 initialises a windowing backend.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtWidgets import QApplication  # noqa: E402

from trading_journal.domain.models import Account  # noqa: E402
from trading_journal.services.import_service import ImportService  # noqa: E402
from trading_journal.storage.database import Database  # noqa: E402
from trading_journal.ui.main_window import MainWindow  # noqa: E402


@pytest.fixture(scope="module")
def app():
    application = QApplication.instance() or QApplication([])
    yield application


def test_shell_builds_and_navigates(app, tmp_path) -> None:
    database = Database(tmp_path / "ui_smoke.db")
    database.initialize()

    window = MainWindow(ImportService(database))

    try:
        assert window.page_stack.count() == 5
        assert window.header.title_label.text() == "Dashboard"

        # With no accounts, importing is impossible and the shell says so.
        assert not window.import_button.isEnabled()
        assert window.account_switcher.name_label.text() == "No account selected"

        for page_id in (
            "trade_explorer",
            "performance",
            "behavior",
            "accounts",
            "overview",
        ):
            window.sidebar.set_active_page(page_id)
            app.processEvents()
            assert window.page_stack.currentIndex() == window.page_indexes[page_id]
            assert window.header.title_label.text() == window.PAGE_TITLES[page_id]

        assert window.sidebar.active_page == "overview"
    finally:
        window.close()
        window.deleteLater()
        app.processEvents()


def test_account_switcher_switches_the_active_account(app, tmp_path) -> None:
    database = Database(tmp_path / "ui_accounts.db")
    database.initialize()

    service = ImportService(database)
    service.accounts.save(Account(name="Alpha Desk", currency="EUR"))
    beta = Account(name="Beta Desk", currency="USD")
    service.accounts.save(beta)

    window = MainWindow(service)

    try:
        assert window.sidebar.active_page == "overview"
        assert window._selected_account_id is not None

        # The switcher is the single account control; its signal drives the
        # shell exactly like a click in the popup would.
        window.account_switcher.account_selected.emit(beta.account_id)
        app.processEvents()

        assert window._selected_account_id == beta.account_id
        assert window.account_switcher.name_label.text().startswith("Beta")
        assert "USD" in window.header.context_label.text()
        assert window.import_button.isEnabled()
    finally:
        window.close()
        window.deleteLater()
        app.processEvents()
