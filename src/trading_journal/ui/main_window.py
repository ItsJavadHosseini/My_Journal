"""Main application window and page navigation."""

from pathlib import Path
from uuid import UUID

from PySide6.QtCore import QTimer
from PySide6.QtGui import QKeySequence, QResizeEvent, QShortcut
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from trading_journal import __version__
from trading_journal.domain.models import Account
from trading_journal.imports.base import ImportValidationError
from trading_journal.services.import_service import ImportService
from trading_journal.storage.repositories import AccountRepository
from trading_journal.ui import theme
from trading_journal.ui.components import icons
from trading_journal.ui.components.shell import (
    AccountSwitcher,
    PageHeader,
    ScrollPage,
    ToastHost,
)
from trading_journal.ui.components.sidebar import Sidebar
from trading_journal.ui.pages.accounts_page import AccountsPage
from trading_journal.ui.pages.behavior_page import BehaviorPage
from trading_journal.ui.pages.overview_page import OverviewPage
from trading_journal.ui.pages.performance_page import PerformancePage
from trading_journal.ui.pages.trade_explorer_page import TradeExplorerPage


class CreateAccountDialog(QDialog):
    """Dialog for creating a trading account."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self.setWindowTitle("New trading account")
        self.setMinimumWidth(420)

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("e.g. FundedNext 6000")

        self.broker_input = QLineEdit()
        self.broker_input.setPlaceholderText("Optional")

        self.platform_input = QLineEdit()
        self.platform_input.setPlaceholderText("e.g. MetaTrader 5")

        self.currency_input = QLineEdit("USD")

        form = QFormLayout()
        form.setSpacing(10)
        form.addRow("Account name *", self.name_input)
        form.addRow("Broker", self.broker_input)
        form.addRow("Platform", self.platform_input)
        form.addRow("Currency", self.currency_input)

        hint = QLabel(
            "The currency is used to label every figure in the journal."
        )
        hint.setObjectName("dialogHint")
        hint.setWordWrap(True)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._validate_and_accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 16)
        layout.setSpacing(14)
        layout.addLayout(form)
        layout.addWidget(hint)
        layout.addWidget(buttons)

    def _validate_and_accept(self) -> None:
        if not self.name_input.text().strip():
            QMessageBox.warning(
                self,
                "Missing account name",
                "Enter a name for this account.",
            )
            self.name_input.setFocus()
            return

        self.accept()

    def build_account(self) -> Account:
        return Account(
            name=self.name_input.text().strip(),
            broker=self.broker_input.text().strip() or None,
            platform=self.platform_input.text().strip() or None,
            currency=self.currency_input.text().strip().upper() or None,
        )


class MainWindow(QMainWindow):
    """Application shell that coordinates navigation and account data."""

    PAGE_TITLES = {
        "overview": "Dashboard",
        "trade_explorer": "Trades",
        "performance": "Performance",
        "behavior": "Behavior",
        "accounts": "Accounts",
    }

    PAGE_SHORTCUTS = (
        ("overview", "Ctrl+1"),
        ("trade_explorer", "Ctrl+2"),
        ("performance", "Ctrl+3"),
        ("behavior", "Ctrl+4"),
        ("accounts", "Ctrl+5"),
    )

    def __init__(self, import_service: ImportService) -> None:
        super().__init__()

        self.import_service = import_service
        self.account_repository = AccountRepository(import_service.database)
        self.trade_repository = import_service.trades

        self._accounts: list[Account] = []
        self._selected_account_id: UUID | None = None
        self._syncing_account_selection = False
        self._trade_summary: tuple[int, int] | None = None
        self._shortcuts: list[QShortcut] = []

        self.setWindowTitle("Trading Journal")
        self.resize(1440, 920)
        self.setMinimumSize(1050, 700)

        self._build_pages()
        self._build_ui()
        self._connect_signals()
        self._install_shortcuts()
        self._refresh_accounts()

    # -- construction -------------------------------------------------
    def _build_pages(self) -> None:
        """Create each page once and keep it alive in the stack."""
        self.sidebar = Sidebar()
        self.page_stack = QStackedWidget()

        self.overview_page = OverviewPage()
        self.performance_page = PerformancePage()
        self.trade_explorer_page = TradeExplorerPage()
        self.behavior_page = BehaviorPage()
        self.accounts_page = AccountsPage(self.import_service)

        self.pages: dict[str, QWidget] = {
            "overview": self.overview_page,
            "trade_explorer": self.trade_explorer_page,
            "performance": self.performance_page,
            "behavior": self.behavior_page,
            "accounts": self.accounts_page,
        }

        self.page_indexes: dict[str, int] = {}
        self.scroll_hosts: dict[str, ScrollPage] = {}

        for page_id, page in self.pages.items():
            scroll = ScrollPage(page)
            self.scroll_hosts[page_id] = scroll
            self.page_indexes[page_id] = self.page_stack.addWidget(scroll)

        # Use the confirmation-protected import workflow already present
        # in MainWindow rather than the page's direct import handler.
        try:
            self.accounts_page.import_button.clicked.disconnect()
        except (RuntimeError, TypeError):
            pass

        self.accounts_page.import_button.clicked.connect(
            self._import_history
        )

    def _build_ui(self) -> None:
        root = QWidget()
        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        root_layout.addWidget(self.sidebar)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(32, 22, 32, 0)
        body_layout.setSpacing(18)

        self.header = PageHeader()

        self.account_switcher = AccountSwitcher()

        self.new_account_button = QPushButton("New account")
        self.new_account_button.setObjectName("ghostButton")
        self.new_account_button.setIcon(
            icons.icon("plus", theme.TEXT_SECONDARY, 16)
        )
        self.new_account_button.setMinimumHeight(40)
        self.new_account_button.setToolTip("Create a new trading account")

        self.import_button = QPushButton("Import history")
        self.import_button.setObjectName("primaryButton")
        self.import_button.setIcon(icons.icon("import", theme.ACCENT_INK, 16))
        self.import_button.setMinimumHeight(40)

        self.header.add_action(self.account_switcher)
        self.header.add_action(self.new_account_button)
        self.header.add_action(self.import_button)

        body_layout.addWidget(self.header)
        body_layout.addWidget(self.page_stack, 1)

        footer = QFrame()
        footer.setObjectName("footer")
        footer.setFixedHeight(40)

        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(32, 0, 32, 0)
        footer_layout.setSpacing(12)

        self.status_label = QLabel("Ready")
        self.status_label.setObjectName("statusLabel")

        self.footer_meta = QLabel(f"Local database · v{__version__}")
        self.footer_meta.setObjectName("footerMeta")

        footer_layout.addWidget(self.status_label, 1)
        footer_layout.addWidget(self.footer_meta, 0)

        content_layout.addWidget(body, 1)
        content_layout.addWidget(footer, 0)

        root_layout.addWidget(content, 1)
        self.setCentralWidget(root)

        self.toast_host = ToastHost(root)
        self.toast_host.reposition()

        self._status_timer = QTimer(self)
        self._status_timer.setSingleShot(True)
        self._status_timer.timeout.connect(
            lambda: self.status_label.setText("Ready")
        )

    def _connect_signals(self) -> None:
        self.sidebar.page_changed.connect(self._show_page)
        self.account_switcher.account_selected.connect(
            self._on_account_chosen
        )
        self.account_switcher.create_requested.connect(self._create_account)
        self.new_account_button.clicked.connect(self._create_account)
        self.import_button.clicked.connect(self._import_history)

        self.accounts_page.account_selected.connect(
            self._on_page_account_selected
        )
        self.accounts_page.data_changed.connect(self._on_import_completed)

    def _install_shortcuts(self) -> None:
        for page_id, sequence in self.PAGE_SHORTCUTS:
            shortcut = QShortcut(QKeySequence(sequence), self)
            shortcut.activated.connect(
                lambda key=page_id: self.sidebar.set_active_page(key)
            )
            self._shortcuts.append(shortcut)

        for sequence, slot in (
            ("Ctrl+I", self._import_history),
            ("Ctrl+N", self._create_account),
        ):
            shortcut = QShortcut(QKeySequence(sequence), self)
            shortcut.activated.connect(slot)
            self._shortcuts.append(shortcut)

    # -- navigation ---------------------------------------------------
    def _show_page(self, page_id: str) -> None:
        """Switch the central page using its stable identifier."""
        if page_id not in self.pages:
            return

        self.page_stack.setCurrentIndex(self.page_indexes[page_id])

        title = self.PAGE_TITLES[page_id]
        self.header.set_page(title, self._header_context())
        self.setWindowTitle(f"{title} · Trading Journal")

    def _header_context(self) -> str:
        account = self._selected_account()

        if account is None:
            return "Create or select an account to begin"

        # The switcher already shows the account name.
        if self._trade_summary is None:
            return account.currency or ""

        total, closed = self._trade_summary
        currency = account.currency or "USD"
        return f"{total:,} trades  ·  {closed:,} closed  ·  {currency}"

    def _set_status(self, message: str, timeout_ms: int = 0) -> None:
        self.status_label.setText(message)
        self._status_timer.stop()

        if timeout_ms:
            self._status_timer.start(timeout_ms)

    def show_toast(self, text: str, severity: str = "info") -> None:
        self.toast_host.show_toast(text, severity)

    # -- accounts -----------------------------------------------------
    def _refresh_accounts(
        self,
        selected_account_id: UUID | None = None,
    ) -> None:
        """Reload accounts while preserving the selected account if possible."""
        try:
            accounts = self.account_repository.list_all()
        except Exception as exc:
            self._set_status(f"Could not load accounts: {exc}", 8000)
            return

        previous_id = selected_account_id or self._selected_account_id

        self._accounts = list(accounts)

        selected_index = next(
            (
                index
                for index, account in enumerate(self._accounts)
                if account.account_id == previous_id
            ),
            -1,
        )

        if selected_index < 0 and self._accounts:
            selected_index = 0

        selected_account = (
            self._accounts[selected_index]
            if selected_index >= 0
            else None
        )
        self._selected_account_id = (
            selected_account.account_id
            if selected_account is not None
            else None
        )

        self.account_switcher.set_accounts(
            self._accounts,
            self._selected_account_id,
        )

        self._syncing_account_selection = True
        self.accounts_page.set_accounts(self._accounts)
        self.accounts_page.set_selected_account(selected_account)
        self._syncing_account_selection = False

        self._load_selected_account()

    def _selected_account(self) -> Account | None:
        account_id = self._selected_account_id
        if account_id is None:
            return None

        return next(
            (
                account
                for account in self._accounts
                if account.account_id == account_id
            ),
            None,
        )

    def _on_account_chosen(self, account_id: UUID) -> None:
        if account_id == self._selected_account_id:
            return

        self._selected_account_id = account_id
        account = self._selected_account()

        self._syncing_account_selection = True
        self.accounts_page.set_selected_account(account)
        self._syncing_account_selection = False

        self.account_switcher.set_accounts(
            self._accounts,
            account_id,
        )
        self._load_selected_account()

    def _on_page_account_selected(self, account: Account | None) -> None:
        """Keep the global switcher aligned with the Accounts page."""
        if self._syncing_account_selection:
            return

        account_id = account.account_id if account is not None else None
        self._selected_account_id = account_id
        self.account_switcher.set_accounts(self._accounts, account_id)
        self._load_selected_account()

    def _load_selected_account(self) -> None:
        """Load one account's trades into all analytical pages."""
        account = self._selected_account()

        if account is None:
            # The page echoes the selection back through
            # ``account_selected``; swallow that echo so loading an empty
            # journal cannot re-enter this method.
            self._syncing_account_selection = True
            try:
                self.accounts_page.set_selected_account(None)
            finally:
                self._syncing_account_selection = False

            self.overview_page.set_account_name("No account selected")
            self.overview_page.set_trades([])
            self.performance_page.set_trades([])
            self.trade_explorer_page.set_trades([])
            self.behavior_page.set_trades([])

            self._trade_summary = None
            self.import_button.setEnabled(False)
            self.import_button.setToolTip(
                "Select or create an account first"
            )
            self.header.set_context(self._header_context())
            self._set_status("Create or select an account to begin.")
            return

        try:
            trades = self.trade_repository.list_by_account(
                account.account_id
            )
        except Exception as exc:
            self._set_status(f"Could not load trades: {exc}", 8000)
            return

        currency = account.currency or "USD"
        closed_count = sum(1 for trade in trades if trade.is_closed)

        self.overview_page.set_account_name(account.name)
        self.overview_page.set_trades(trades, currency)
        self.performance_page.set_trades(trades, currency)
        self.trade_explorer_page.set_trades(trades, currency)
        self.behavior_page.set_trades(trades, currency)

        self._trade_summary = (len(trades), closed_count)
        self.header.set_context(self._header_context())

        self.import_button.setEnabled(True)
        self.import_button.setToolTip(
            "Replace this account's history with a report"
        )

        self._set_status(f"Loaded {len(trades)} trades from {account.name}", 5000)

    # -- actions ------------------------------------------------------
    def _create_account(self) -> None:
        dialog = CreateAccountDialog(self)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        account = dialog.build_account()

        try:
            self.account_repository.save(account)
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Account creation failed",
                str(exc),
            )
            return

        self._refresh_accounts(account.account_id)
        self._set_status(f"Account created: {account.name}", 5000)
        self.show_toast(f"Account created — {account.name}", "success")

    def _import_history(self) -> None:
        """Import history after confirming account-history replacement."""
        account = self._selected_account()

        if account is None:
            QMessageBox.warning(
                self,
                "No account selected",
                "Create or select an account first.",
            )
            return

        file_name, _ = QFileDialog.getOpenFileName(
            self,
            "Select trading history report",
            str(Path.home() / "Downloads"),
            (
                "Trading reports (*.html *.htm *.xlsx *.csv *.tsv);;"
                "HTML reports (*.html *.htm);;"
                "Excel reports (*.xlsx);;"
                "CSV reports (*.csv *.tsv);;"
                "All files (*)"
            ),
        )

        if not file_name:
            return

        answer = QMessageBox.warning(
            self,
            "Replace account history?",
            (
                f"Account: {account.name}\n\n"
                "Importing this report replaces the existing trade "
                "history for this account. Other accounts are not affected.\n\n"
                "Continue?"
            ),
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )

        if answer != QMessageBox.StandardButton.Yes:
            return

        self.accounts_page.import_button.setEnabled(False)
        self.new_account_button.setEnabled(False)
        self.account_switcher.setEnabled(False)
        self._set_status("Importing report...")

        try:
            result = self.import_service.import_file(
                file_name,
                account.account_id,
            )

        except (
            ImportValidationError,
            ValueError,
            TypeError,
        ) as exc:
            message = f"Import failed: {exc}"
            self.accounts_page._record_import_result(False, message)

            QMessageBox.warning(
                self,
                "Import failed",
                (
                    f"{exc}\n\n"
                    "Existing history should remain unchanged if parsing "
                    "or validation failed."
                ),
            )

        except Exception as exc:
            message = f"Unexpected import error: {exc}"
            self.accounts_page._record_import_result(False, message)

            QMessageBox.critical(
                self,
                "Import error",
                f"An unexpected error occurred:\n{exc}",
            )

        else:
            imported_count = len(result.trades)
            message = (
                f"Imported {imported_count} trades into {account.name}."
            )

            self.accounts_page.last_file_label.setText(
                Path(file_name).name
            )
            self.accounts_page._record_import_result(True, message)

            self._refresh_accounts(account.account_id)

            self._set_status(f"Imported {imported_count} trades.", 8000)

            QMessageBox.information(
                self,
                "Import completed",
                (
                    f"{imported_count} trades were imported into "
                    f"'{account.name}'."
                ),
            )

        finally:
            self.accounts_page.import_button.setEnabled(True)
            self.new_account_button.setEnabled(True)
            self.account_switcher.setEnabled(True)

    def _on_import_completed(self) -> None:
        """Refresh data after an import initiated by the Accounts page."""
        self._refresh_accounts(self._selected_account_id)

    # -- window -------------------------------------------------------
    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802
        super().resizeEvent(event)
        self.toast_host.reposition()
