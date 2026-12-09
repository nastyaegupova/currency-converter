"""Top-level launcher for the BNM Currency Converter desktop application."""

from __future__ import annotations

from pathlib import Path
import sys
import threading
import tkinter as tk
from typing import Callable

from currency_converter.gui import CurrencyConverterApp
from currency_converter.service import CurrencyConverterService

DEFAULT_CACHE_PATH = Path(__file__).resolve().parent / "rates_cache.json"


def run_in_background(target: Callable[[], None]) -> None:
    """Run blocking service work off the Tkinter UI event loop."""
    thread = threading.Thread(target=target, daemon=True)
    thread.start()


def main() -> int:
    """Launch the BNM Currency Converter GUI."""
    root = tk.Tk()
    service = CurrencyConverterService(cache_path=DEFAULT_CACHE_PATH)
    CurrencyConverterApp(root, service, run_async=run_in_background)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
