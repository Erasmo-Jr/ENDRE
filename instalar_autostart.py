"""Faz o ENDRE iniciar com o Windows, minimizado (ver core/autostart.py)."""

from core import autostart

if __name__ == "__main__":
    autostart.definir(True)
    print("Pronto: o ENDRE vai iniciar com o Windows, minimizado.")
