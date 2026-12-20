"""Onde ficam os arquivos do bot, rodando pelo Python ou pelo "carsex.exe".

DADOS: a pasta do bot, onde ele guarda o que cria (vendas.csv, sessoes.csv,
registro.txt, gravacao, depuracao). No .exe, é a pasta em que o .exe está.

RECURSOS: os arquivos que vêm com o bot (a fonte do jogo, os textos do /pc e o
ícone). Pelo Python, na mesma pasta; no .exe, dentro dele (o PyInstaller os
descompacta numa pasta temporária a cada vez que ele abre).

VERSAO: a versão para quem baixa o bot (as releases do GitHub). O painel a mostra.
"""

import sys
from pathlib import Path

EXE = bool(getattr(sys, "frozen", False))
DADOS = (Path(sys.executable).resolve().parent if EXE
         else Path(__file__).resolve().parent)
RECURSOS = Path(getattr(sys, "_MEIPASS", DADOS))
# a cada versão nova para os amigos: subir aqui, anotar no CHANGELOG.md e publicar a
# release com o carsex.zip (veja o README.md)
VERSAO = "v5.3"
