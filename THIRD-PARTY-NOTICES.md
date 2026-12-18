# Third-party notices

Proprietor is under the [MIT License](LICENSE). It uses these, each under its own license,
and a built binary contains them.

| Component | License | Used for |
|---|---|---|
| [Pressroom](https://github.com/indevlin/pressroom) | MIT | the website, the catalog and the brand |
| WeasyPrint, pydyf, tinycss2, tinyhtml5, cssselect2, Pyphen | BSD 3-Clause; Pyphen also LGPL 2.1 or MPL 1.1 | PDF documents |
| Pango, HarfBuzz, GLib and what they need | LGPL 2.1 or later; HarfBuzz MIT | text in PDFs |
| fontTools, Brotli, Zopfli | MIT; Apache 2.0 | fonts in PDFs |
| PyYAML | MIT | records |
| Jinja2, MarkupSafe | BSD 3-Clause | templates |
| markdown-it-py, mdurl, mdit-py-plugins | MIT | Markdown |
| Pillow | MIT-CMU | pictures |
| Rich | MIT | help in the terminal |
| Pygments | BSD 2-Clause | a dependency of Rich |
| Textual and its dependencies | MIT | the terminal interface |
| Paramiko | LGPL 2.1 | SFTP |
| cryptography, bcrypt, PyNaCl | Apache 2.0 (cryptography also BSD) | a dependency of Paramiko |
| cffi | MIT | a dependency of WeasyPrint and cryptography |
| tzdata | Apache 2.0; the data is public domain | time zones |
| Qt for Python (PySide6, Shiboken) and Qt | LGPL 3 | the window |
| Python | PSF License | built binaries |

## Qt, Pango and Paramiko under the LGPL

Qt and Qt for Python are used unmodified, under the LGPL 3, and Pango, GLib
and Paramiko under the LGPL 2.1. The texts are in
[licenses/](licenses/), which is in every archive beside the binary.

Anyone may replace those libraries with their own build of them. The whole source of
Proprietor is public, `packaging/` has the build's instructions, and the libraries are
installed with pip, so `scripts/build.sh` makes the same binary with whichever version of
them is installed.
