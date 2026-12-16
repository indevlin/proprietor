"""The documentation's commands are real, its links lead somewhere, and its recipe adds up."""

import re
import shlex
from pathlib import Path

import pytest
import yaml

from pressroom.admin.cli import parser as site_parser
from proprietor.cli import build_parser
from proprietor.gui.recipe import costed
from proprietor.records.totals import compute

ROOT = Path(__file__).resolve().parent.parent
PAGES = [ROOT / 'README.md', *sorted((ROOT / 'docs').glob('*.md'))]


@pytest.mark.parametrize('page', PAGES, ids=lambda p: p.name)
def test_commands_parse(page):
    for block in re.findall(r'^```sh\n(.*?)^```', page.read_text(encoding='utf-8'), re.M | re.S):
        for line in block.splitlines():
            if not line.startswith('proprietor '):
                continue
            words = shlex.split(line, comments=True)[1:]
            try:
                args = build_parser().parse_args(words)
                if args.command == 'site' and args.words:
                    site_parser('x', True).parse_args(args.words)
            except SystemExit:
                pytest.fail(f'{page.name}: {line}')


@pytest.mark.parametrize('page', PAGES, ids=lambda p: p.name)
def test_links_lead_somewhere(page):
    text = re.sub(r'```.*?```', '', page.read_text(encoding='utf-8'), flags=re.S)
    for link in re.findall(r'\]\(([^)#:]+)(?:#[^)]*)?\)', text):
        assert (page.parent / link).exists(), link


def test_the_index_has_every_page():
    linked = set(re.findall(r'\]\(([\w-]+\.md)\)', (ROOT / 'docs/index.md').read_text()))
    assert linked == {p.name for p in (ROOT / 'docs').glob('*.md')} - {'index.md'}


def test_the_recipe_adds_up():
    [block] = re.findall(r'^```yaml\n(.*?)^```', (ROOT / 'docs/orders.md').read_text(), re.M | re.S)
    t = compute(costed(yaml.safe_load(block)))
    walnut = 4 * (0.5 * 3 * 10) / 144 * 14.50 * 1.4
    assert abs(float(t.grand_total.amount) - 2 * (walnut + 2 * 6 * 1.2 + 2.5 * 45)) < 0.01
