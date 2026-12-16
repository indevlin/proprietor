"""Puts both sets of documentation, and the version files, inside the installed packages."""

import shutil
from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py

HERE = Path(__file__).resolve().parent


class WithDocs(build_py):
    def run(self):
        super().run()
        if not self.editable_mode:
            for name, root in (('proprietor', HERE), ('pressroom', HERE / 'vendor' / 'pressroom')):
                target = Path(self.build_lib) / name
                shutil.copytree(root / 'docs', target / 'docs', dirs_exist_ok=True)
                shutil.copy2(root / 'version', target / 'version')


setup(cmdclass={'build_py': WithDocs})
