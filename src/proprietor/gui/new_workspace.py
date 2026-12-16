"""Starting a new business: three plain questions, then a folder."""

from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QDialog, QFileDialog, QLineEdit, QRadioButton,
                               QVBoxLayout)

from ..workspace import Workspace, WorkspaceError
from pressroom.gui.widgets import Field, button, hbox, label, warn


class NewWorkspaceDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Start a new business")
        self.setMinimumWidth(520)
        self.created = None
        lay = QVBoxLayout(self)
        lay.setSpacing(10)
        lay.addWidget(label("Start a new business", "title"))

        self.name = QLineEdit()
        self.name.setPlaceholderText("e.g. Larkfield Joinery")
        self.name.textChanged.connect(self._suggest_folder)
        lay.addWidget(Field("What is it called?", self.name))

        self.kind_business = QRadioButton("A business — I sell things or services")
        self.kind_personal = QRadioButton("A personal brand — a website about me and my work")
        self.kind_business.setChecked(True)
        group = QButtonGroup(self)
        group.addButton(self.kind_business)
        group.addButton(self.kind_personal)
        self.kind_business.toggled.connect(self._kind_changed)
        lay.addWidget(label("What kind?", "section"))
        lay.addWidget(self.kind_business)
        lay.addWidget(self.kind_personal)

        lay.addWidget(label("What do you need?", "section"))
        self.f_site = QCheckBox("A website")
        self.f_catalog = QCheckBox("Products I make and sell, with prices")
        self.f_software = QCheckBox("Software or games I publish")
        self.f_docs = QCheckBox("Quotes, invoices and receipts for customers")
        for box, on in ((self.f_site, True), (self.f_catalog, True), (self.f_software, False), (self.f_docs, True)):
            box.setChecked(on)
            lay.addWidget(box)
        lay.addWidget(label("You can change these any time under Business > Features.", "hint"))

        self.folder = QLineEdit()
        browse = button("Choose…", "folder", on_click=self._browse)
        lay.addWidget(Field("Where should its folder go?", self.folder,
                            "Everything about the business lives in this one folder."))
        lay.addLayout(hbox(None, browse))
        lay.addSpacing(6)
        create = button("Create", "check", "primary", on_click=self._create)
        lay.addLayout(hbox(None, button("Cancel", on_click=self.reject), create))
        self._base = Path.home() / "business"

    def _kind_changed(self, business: bool) -> None:
        self.f_catalog.setChecked(business)
        self.f_docs.setChecked(business)

    def _suggest_folder(self, text: str) -> None:
        slug = re.sub(r"[^A-Za-z0-9]+", "", text).upper() or "NEWBUSINESS"
        self.folder.setText(str(self._base / slug))

    def _browse(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Choose where the folder goes", str(self._base.parent))
        if d:
            self._base = Path(d)
            self._suggest_folder(self.name.text())

    def _create(self) -> None:
        name = self.name.text().strip()
        if not name:
            warn(self, "A name, please", "Give the business a name first.")
            return
        plugins = ["brand"]
        for box, pid in ((self.f_site, "site"), (self.f_catalog, "catalog"),
                         (self.f_software, "software"), (self.f_docs, "documents")):
            if box.isChecked():
                plugins.append(pid)
        try:
            ws = Workspace.create(Path(self.folder.text()), name,
                                  kind="personal" if self.kind_personal.isChecked() else "business",
                                  plugins=plugins)
        except (WorkspaceError, OSError) as exc:
            warn(self, "Could not create it", str(exc))
            return
        self.created = ws.root
        self.accept()
