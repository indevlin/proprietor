# Building it

`scripts/build.sh` (Linux, macOS) and `scripts/build.ps1` (Windows) build one
executable, run `--version` against it, and put it in `dist/`:

| | |
|---|---|
| `Proprietor-VERSION-linux`, `-windows.exe`, `-macos.app` | the application |
| `Proprietor-VERSION-PLATFORM.tar.gz` or `.zip` | the same with its licences; on Linux also a menu entry, the icon and `install.sh` |
| `Proprietor-VERSION-PLATFORM.sha256` | checksums of both |

| Option | |
|---|---|
| `--deps`, `-Deps` | installs requirements-dev.txt first |
| `--check`, `-Check` | runs the tests first |
| `--clean`, `-Clean` | empties `build/` and `dist/` first |
| `--no-archive`, `-NoArchive` | the executable alone |
| `--install`, `-Install` | installs it for you as well: `~/.local/bin` on Linux, `~/Applications` on macOS, `%LOCALAPPDATA%\Programs` on Windows |
| `--prefix DIR`, `-Prefix DIR` | another folder to install in |

Python is `$PYTHON`, else the active virtual environment, else `python3` on PATH.
`packaging/about.py` has what is particular to this application, and
`packaging/build_common.py` what goes in the executable.

Native libraries for WeasyPrint come from the build machine:

| Platform | Install |
|---|---|
| Arch | `sudo pacman -S pango gdk-pixbuf2` |
| Debian/Ubuntu | `sudo apt-get install libpango-1.0-0 libpangocairo-1.0-0 libgdk-pixbuf-2.0-0` |
| macOS | `brew install pango gdk-pixbuf libffi` |
| Windows | MSYS2, then `pacman -S mingw-w64-x86_64-pango mingw-w64-x86_64-gdk-pixbuf2`, with `C:\msys64\mingw64\bin` on PATH |

Qt is LGPL v3 and dynamically linked; put its licence texts in licenses/
before distributing a binary. QtWebEngine and QtPdf are excluded to keep
builds small.

The website engine is the submodule vendor/pressroom; run `git submodule update
--init` before building. Its templates, themes and icons go into the executable
under pressroom/.

## Building on a server

The website engine is private, and so is the address in `.gitmodules`, so a hosted runner
can't follow the submodule. Check the same commit out of the mirror as a second step, with a
read-only deploy key:

```yaml
- uses: actions/checkout@v4
- id: pin
  run: echo "sha=$(git rev-parse HEAD:vendor/pressroom)" >> "$GITHUB_OUTPUT"
- uses: actions/checkout@v4
  with:
    repository: indevlin/pressroom
    path: vendor/pressroom
    ref: ${{ steps.pin.outputs.sha }}
    ssh-key: ${{ secrets.PRESSROOM_DEPLOY_KEY }}
```
