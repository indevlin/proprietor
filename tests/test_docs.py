"""The documentation's commands are real, its links lead somewhere, and its recipe adds up."""

import re
import shlex
from pathlib import Path

import pytest
import yaml

from pressroom import debuglog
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
            words = debuglog.take(shlex.split(line, comments=True)[1:], 'PROPRIETOR')[0]  # the window, with --debug alone
            if not words:
                continue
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


def test_the_wiki_gets_every_page(tmp_path):
    import subprocess
    import sys

    subprocess.run([sys.executable, ROOT / 'scripts' / 'sync_wiki.py', ROOT, tmp_path], check=True)
    home, side = ((tmp_path / f'{n}.md').read_text(encoding='utf-8') for n in ('Home', '_Sidebar'))
    assert 'https://raw.githubusercontent.com/indevlin/' in home and '](Getting-started)' in home and '[Release notes](Release-Notes)' in side
    assert len(list(tmp_path.glob('*.md'))) == len(list((ROOT / 'docs').glob('*.md'))) + 3


def test_every_command_and_option_is_documented():
    import argparse

    text = '\n'.join(p.read_text(encoding='utf-8') for p in PAGES)

    def walk(ap, path=()):
        yield path, [s for a in ap._actions for s in a.option_strings if s.startswith('--') and s not in ('--help', '--version')]
        for a in ap._actions:
            if isinstance(a, argparse._SubParsersAction):
                for name, sub in a.choices.items():
                    yield from walk(sub, (*path, name))

    missing = []
    for path, options in walk(build_parser()):
        if path and ' '.join(path) not in text:
            missing.append(' '.join(path))
        missing += [f'{" ".join(path)} {o}'.strip() for o in options if o not in text]
    assert missing == []
