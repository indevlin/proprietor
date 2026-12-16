"""Business details: who you are, how customers reach you, how you bill."""

from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QDoubleSpinBox, QLineEdit, QPlainTextEdit, QVBoxLayout, QWidget

from pressroom.gui.widgets import Field, Header, button, confirm, hbox, label, scroll

SOCIAL = [("github", "GitHub"), ("discord", "Discord"), ("instagram", "Instagram"), ("facebook", "Facebook"),
          ("etsy", "Etsy"), ("youtube", "YouTube"), ("linkedin", "LinkedIn"), ("mastodon", "Mastodon"),
          ("bluesky", "Bluesky"), ("kofi", "Ko-fi")]


class BusinessPanel(QWidget):
    def __init__(self, ws, window):
        super().__init__()
        self.ws = ws
        self.window = window
        p = ws.profile
        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 24, 28, 20)
        outer.addWidget(Header("Details and billing", "Who you are and how you bill. Quotes, invoices and the website's contact page use them.",
                               button("Save", "save", "primary", on_click=self.save)))
        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setSpacing(10)
        self.name = QLineEdit(p.name)
        self.legal = QLineEdit(p.legal_name)
        self.email = QLineEdit(p.email)
        self.phone = QLineEdit(p.phone)
        self.website = QLineEdit(p.website)
        self.hours = QLineEdit(p.hours)
        self.address = QPlainTextEdit(p.address)
        self.address.setFixedHeight(80)
        lay.addWidget(label("Who you are", "section"))
        lay.addLayout(hbox(Field("Name", self.name), Field("Legal name", self.legal, "As registered, e.g. ending in LLC")))
        lay.addLayout(hbox(Field("Email", self.email), Field("Phone", self.phone)))
        lay.addLayout(hbox(Field("Website", self.website), Field("Hours", self.hours)))
        lay.addWidget(Field("Address", self.address))
        lay.addWidget(label("Elsewhere online", "section"))
        self.social = {}
        row = []
        for key, title in SOCIAL:
            w = QLineEdit(p.social.get(key, ""))
            w.setPlaceholderText("https://…")
            self.social[key] = w
            row.append(Field(title, w))
            if len(row) == 2:
                lay.addLayout(hbox(*row))
                row = []
        if row:
            lay.addLayout(hbox(*row, None))
        if ws.enabled("documents"):
            lay.addWidget(label("Billing", "section"))
            self.tax = QDoubleSpinBox()
            self.tax.setRange(0, 100)
            self.tax.setDecimals(3)
            self.tax.setSuffix(" %")
            self.tax.setValue(float(p.tax_rate or 0) * 100)
            self.jur = QLineEdit(p.tax_jurisdiction)
            self.provider = QLineEdit(p.payment_provider)
            self.pay_url = QLineEdit(p.payment_url)
            self.terms = QLineEdit(p.terms)
            self.note = QLineEdit(p.payment_note)
            lay.addLayout(hbox(Field("Sales tax", self.tax), Field("Tax region", self.jur)))
            lay.addLayout(hbox(Field("Payment service", self.provider, "e.g. PayPal"), Field("Payment link", self.pay_url)))
            lay.addWidget(Field("Payment terms", self.terms, "e.g. Due on receipt"))
            lay.addWidget(Field("Note on invoices", self.note))
        lay.addStretch(1)
        outer.addWidget(scroll(body), 1)
        self.status = label("", "hint")
        outer.addLayout(hbox(self.status, None))
        self.dirty = False
        for w in body.findChildren(QLineEdit) + body.findChildren(QPlainTextEdit):
            w.textChanged.connect(self.mark)

    def mark(self, *_):
        self.dirty = True
        self.status.setText("Unsaved changes")

    def leave(self) -> bool:
        if self.dirty and confirm(self, "Unsaved changes", "Leave without saving your changes?", "Leave"):
            self.window.refresh("business")
            return True
        return not self.dirty

    def save(self):
        from decimal import Decimal
        p = self.ws.profile
        p.name = self.name.text().strip() or p.name
        p.legal_name = self.legal.text().strip()
        p.email = self.email.text().strip()
        p.phone = self.phone.text().strip()
        p.website = self.website.text().strip()
        p.hours = self.hours.text().strip()
        p.address = self.address.toPlainText().strip()
        p.social = {k: w.text().strip() for k, w in self.social.items() if w.text().strip()}
        if self.ws.enabled("documents"):
            p.tax_rate = Decimal(str(round(self.tax.value() / 100, 5))) if self.tax.value() else None
            p.tax_jurisdiction = self.jur.text().strip()
            p.payment_provider = self.provider.text().strip()
            p.payment_url = self.pay_url.text().strip()
            p.terms = self.terms.text().strip()
            p.payment_note = self.note.text().strip()
        self.ws.save()
        self.dirty = False
        self.status.setText("Saved")
        QTimer.singleShot(2500, lambda: self.status.setText(""))
