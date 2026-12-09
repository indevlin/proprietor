"""The Brand page: colours with a live sample, fonts, logos, and checks."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QVBoxLayout, QWidget)

from ...gui.widgets import Field, Header, button, card, hbox, label, scroll
from . import load
from .model import CORE_COLORS, DEFAULTS, Brand, problems


class Swatch(QPushButton):
    def __init__(self, value: str, on_change):
        super().__init__()
        self.setFixedSize(46, 30)
        self.setCursor(Qt.PointingHandCursor)
        self.on_change = on_change
        self.value = value
        self.clicked.connect(self._pick)
        self._paint()

    def _paint(self):
        self.setStyleSheet(f"background:{self.value};border:1px solid #9aa39d;border-radius:6px;")

    def _pick(self):
        c = QColorDialog.getColor(QColor(self.value), self, "Choose a colour")
        if c.isValid():
            self.set(c.name())
            self.on_change()

    def set(self, value: str):
        self.value = value
        self._paint()


class BrandPanel(QWidget):
    def __init__(self, ws, window):
        super().__init__()
        self.ws = ws
        self.window = window
        self.brand = load(ws) or Brand(name=ws.profile.name, colors=dict(DEFAULTS), path=ws.brand_dir / "brand.toml")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 24, 28, 20)
        self.save_btn = button("Save", "save", "primary", on_click=self.save)
        outer.addWidget(Header("Brand", "Your colours, type and logos. The website, invoices and printed pieces all use them.",
                               self.save_btn))
        body = QWidget()
        lay = QHBoxLayout(body)
        lay.setSpacing(20)
        left = QVBoxLayout()
        right = QVBoxLayout()
        lay.addLayout(left, 3)
        lay.addLayout(right, 2)

        self.swatches: dict[str, Swatch] = {}
        self.hexes: dict[str, QLineEdit] = {}
        left.addWidget(label("Colours", "section"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        keys = list(CORE_COLORS) + [k for k in self.brand.colors if k not in CORE_COLORS]
        for row, key in enumerate(keys):
            value = self.brand.colors.get(key) or DEFAULTS.get(key, "#000000")
            sw = Swatch(value, self._changed)
            hx = QLineEdit(value)
            hx.setMaximumWidth(110)
            hx.editingFinished.connect(lambda k=key: self._hex(k))
            self.swatches[key], self.hexes[key] = sw, hx
            grid.addWidget(sw, row, 0)
            grid.addWidget(hx, row, 1)
            grid.addWidget(label(CORE_COLORS.get(key, key.replace("-", " ").capitalize())), row, 2)
        left.addLayout(grid)
        self.dark = QCheckBox("Switch to dark colours when the visitor's device is in dark mode")
        self.dark.setChecked(self.brand.dark_enabled)
        self.dark.setEnabled(bool(self.brand.dark))
        if not self.brand.dark:
            self.dark.setToolTip("No dark palette yet: add [colors.dark] to brand.toml")
        left.addWidget(self.dark)

        left.addWidget(label("Type", "section"))
        self.f_primary = QLineEdit(self.brand.fonts.get("primary", ""))
        self.f_mono = QLineEdit(self.brand.fonts.get("mono", ""))
        left.addWidget(Field("Text and headings", self.f_primary, "A font list, first choice first"))
        left.addWidget(Field("Numbers and code", self.f_mono))
        faces = ", ".join(sorted({f.family for f in self.brand.faces})) or "none — system fonts are used"
        left.addWidget(label(f"Font files included: {faces}", "hint", wrap=True))
        left.addStretch(1)

        right.addWidget(label("Sample", "section"))
        from PySide6.QtWidgets import QFrame
        self.sample = QFrame()
        self.sample.setObjectName("sample")
        sl = QVBoxLayout(self.sample)
        sl.setContentsMargins(16, 16, 16, 16)
        sl.setSpacing(10)
        self.s_head = QLabel(self.brand.name or ws.profile.name)
        self.s_head.setAlignment(Qt.AlignCenter)
        self.s_body = QLabel()
        self.s_body.setWordWrap(True)
        self.s_body.setTextFormat(Qt.RichText)
        self.s_button = QLabel("Button")
        self.s_badge = QLabel("New release")
        sl.addWidget(self.s_head)
        sl.addWidget(self.s_body)
        row = QHBoxLayout()
        row.addWidget(self.s_button)
        row.addWidget(self.s_badge)
        row.addStretch(1)
        sl.addLayout(row)
        right.addWidget(self.sample)
        right.addWidget(label("Logos", "section"))
        logos = QHBoxLayout()
        for role in ("mark", "lockup"):
            p = self.brand.logo_path(role)
            box = QVBoxLayout()
            img = QLabel()
            img.setFixedSize(150, 90)
            img.setAlignment(Qt.AlignCenter)
            img.setStyleSheet("background:#fff;border:1px solid #d8ddd8;border-radius:8px;")
            if p is not None:
                pm = QPixmap(str(p))
                if not pm.isNull():
                    img.setPixmap(pm.scaled(140, 80, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            else:
                img.setText("None yet")
            box.addWidget(img)
            box.addWidget(label({"mark": "Mark (icons)", "lockup": "Logo with name"}[role], "hint"))
            logos.addLayout(box)
        logos.addStretch(1)
        right.addLayout(logos)
        right.addWidget(label("Logo files live in the brand/logo folder.", "hint"))
        right.addWidget(label("Checks", "section"))
        self.checks = label("", "hint", wrap=True)
        right.addWidget(self.checks)
        right.addStretch(1)
        outer.addWidget(scroll(body), 1)
        self.status = label("", "hint")
        outer.addLayout(hbox(self.status, None))
        self._changed()

    def _hex(self, key):
        v = self.hexes[key].text().strip()
        if QColor(v).isValid():
            self.swatches[key].set(QColor(v).name())
            self._changed()

    def _collect(self) -> Brand:
        b = self.brand
        for k, sw in self.swatches.items():
            if k in b.colors or k in CORE_COLORS:
                b.colors[k] = sw.value
        b.dark_enabled = self.dark.isChecked()
        b.fonts["primary"] = self.f_primary.text().strip()
        b.fonts["mono"] = self.f_mono.text().strip()
        return b

    def _changed(self):
        for k, sw in self.swatches.items():
            self.hexes[k].setText(sw.value)
        c = {k: sw.value for k, sw in self.swatches.items()}
        font = self.f_primary.text().replace('"', "'") if hasattr(self, "f_primary") else "sans-serif"
        on_accent = c.get("on-accent", c["color2"])
        self.sample.setStyleSheet(f"QFrame#sample{{background:{c['color1']};border:1px solid {c['color3']};border-radius:10px;}}"
                                  f"QFrame#sample QLabel{{font-family:{font};color:{c['color2']};background:transparent;}}")
        self.s_head.setStyleSheet(f"background:{c['paper']};color:{c['color4']};font-size:15pt;padding:8px;border-radius:6px;font-family:{font};")
        self.s_body.setText(f"Body text reads like this, with <a style='color:{c['color4']}' href='#'>a link</a> "
                            f"and <span style='color:{c['muted']}'>quieter notes</span>.")
        self.s_button.setStyleSheet(f"background:{c['color4']};color:{c['color1']};padding:6px 12px;border-radius:6px;font-weight:600;font-family:{font};")
        self.s_badge.setStyleSheet(f"background:{c['accent']};color:{on_accent};padding:3px 9px;border-radius:5px;font-size:9pt;font-family:{font};")
        issues = problems(self._collect())
        self.checks.setText("All readable." if not issues else "• " + "\n• ".join(issues))

    def save(self):
        b = self._collect()
        b.save(self.ws.brand_dir / "brand.toml")
        b.write_css()
        self.status.setText("Saved. The website and new documents use it from now on.")
        QTimer.singleShot(3500, lambda: self.status.setText(""))
