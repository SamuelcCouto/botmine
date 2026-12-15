"""Dois cliques aqui abrem o painel do carsex (Ligar / Desligar)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import painel

    painel.main()
except Exception:  # sem terminal, o erro aparece numa janela
    import ctypes
    import traceback

    ctypes.windll.user32.MessageBoxW(None, traceback.format_exc(), "carsex: erro", 0x10)
