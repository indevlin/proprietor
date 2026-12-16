"""Recipe and costs: the section this application adds to the catalog's form."""

from __future__ import annotations

import yaml
from PySide6.QtWidgets import QDialog, QPlainTextEdit, QVBoxLayout

from pressroom.gui.extras import CatalogExtra
from pressroom.gui.widgets import button, hbox, label, warn

from ..records.models import Order, RecordError
from ..records.totals import compute


def costed(data: dict) -> Order:
    """Materials and lines as an order nobody has placed, to add up."""
    from ..records.models import Line, _as_mappings, _materials_from

    return Order(materials=_materials_from(data), lines=[Line.from_dict(x) for x in _as_mappings(data.get('lines'), 'lines')])


class CostsDialog(QDialog):
    """Materials, lines and time as YAML, added up before it is accepted."""

    def __init__(self, parent, data: dict, title: str = 'Recipe'):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(760, 620)
        self.result: dict | None = None
        lay = QVBoxLayout(self)
        lay.addWidget(label('Materials, parts and time for one of each line. Help > Orders and recipes shows the format. None of it appears on the website.', 'hint', wrap=True))
        self.text = QPlainTextEdit()
        self.text.setStyleSheet('font-family: monospace;')
        self.text.setPlainText(yaml.safe_dump({'materials': data.get('materials') or {}, 'lines': data.get('lines') or []}, sort_keys=False, allow_unicode=True))
        lay.addWidget(self.text, 1)
        self.said = label('', 'hint', wrap=True)
        self.text.textChanged.connect(self.add_up)
        lay.addWidget(self.said)
        lay.addLayout(hbox(None, button('Cancel', on_click=self.reject), button('Use this', 'check', 'primary', on_click=self.use)))
        self.add_up()

    def read(self) -> dict:
        data = yaml.safe_load(self.text.toPlainText()) or {}
        if not isinstance(data, dict):
            raise RecordError('expected materials: and lines:')
        return data

    def add_up(self) -> None:
        try:
            t = compute(costed(self.read()))
            self.said.setText(f'Comes to {t.grand_total.format("$")}, of which materials cost {(t.grand_total - t.margin).format("$")}')
        except Exception as exc:  # half-typed YAML, or a recipe that does not add up
            self.said.setText(str(exc).splitlines()[0])

    def use(self) -> None:
        try:
            data = self.read()
            compute(costed(data))
        except Exception as exc:
            warn(self, 'Not valid', str(exc))
            return
        self.result = data
        self.accept()


class RecipeSection(CatalogExtra):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.about = label('', 'hint', wrap=True)
        lay.addWidget(label('Recipe and costs', 'section'))
        lay.addWidget(self.about)
        lay.addLayout(hbox(button('Edit recipe…', 'edit', on_click=self.edit), None))
        self.data: dict = {}

    def suits(self, kind: str) -> bool:
        return kind == 'made-to-order'

    def load(self, item) -> None:
        self.data = {k: item.data.get(k) for k in ('materials', 'lines')}
        self.show_it()

    def save(self, item) -> None:
        for key, empty in (('materials', {}), ('lines', [])):
            if self.data.get(key) or key in item.data:
                item.data[key] = self.data.get(key) or empty

    def show_it(self) -> None:
        mats, lines = self.data.get('materials') or {}, self.data.get('lines') or []
        if not mats and not lines:
            self.about.setText('None yet. Without one, an order from this item has its listed price.')
            return
        try:
            t = compute(costed(self.data))
            total = f' It comes to {t.grand_total.format("$")}.'
        except Exception as exc:
            total = f' It does not add up: {str(exc).splitlines()[0]}'
        self.about.setText(f'{len(mats)} material(s), {len(lines)} line(s).{total} An order copies it as it is then.')

    def edit(self) -> None:
        dlg = CostsDialog(self, self.data)
        if dlg.exec() and dlg.result is not None:
            self.data = {k: dlg.result.get(k) for k in ('materials', 'lines')}
            self.show_it()
            self.changed.emit()
