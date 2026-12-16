# Building it

`scripts/build.sh` (Linux, macOS) and `scripts/build.ps1` (Windows) both
drive packaging/app.spec, configured by packaging/build_common.py. Each
uses `$PYTHON`, else the active virtual environment, else `python3` on PATH,
checks that it has everything in requirements-dev.txt (`--deps` / `-Deps`
installs it), builds one executable, runs `--version`
against it and names the result `Proprietor-<version>-<platform>`.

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

On Linux the tarball holds the executable, a .desktop file, the icon and
install.sh (installs into ~/.local).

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
