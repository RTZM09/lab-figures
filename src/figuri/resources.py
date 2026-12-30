import sys
from pathlib import Path


def resource(name: str) -> Path:
    """Fisier livrat cu aplicatia, si din surse, si din .exe (PyInstaller)."""
    base = Path(getattr(sys, "_MEIPASS", "")) / "figuri" if hasattr(sys, "_MEIPASS") else Path(__file__).parent
    return base / "resurse" / name
