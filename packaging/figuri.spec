# pyinstaller packaging/figuri.spec
from pathlib import Path
root = Path(SPECPATH).parent
a = Analysis(
    [str(root / "src" / "figuri" / "__main__.py")],
    pathex=[str(root / "src")],
    datas=[(str(root / "src" / "figuri" / "resurse"), "figuri/resurse")],
    hiddenimports=["figuri.ui.window", "openpyxl", "matplotlib.backends.backend_pdf", "matplotlib.backends.backend_svg"],
    excludes=["tkinter", "scipy", "pytest", "IPython"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, name="Figuri-OD600", console=False, upx=False)
