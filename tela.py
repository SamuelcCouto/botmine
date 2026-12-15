"""Medidas da tela do jogo, para o bot funcionar em qualquer monitor.

Tudo o que o bot sabe de posições foi medido numa tela de referência: área do
jogo 1920x1009 (janela maximizada num monitor 1920x1080, escala do Windows em
100%), interface automática (escala 4) e FOV 110. Este módulo converte essas
medidas para a tela atual, do jeito que o Minecraft desenha:

- Menus (o /sts e o /pc): a interface é desenhada numa grade de "pixels de
  interface", cada um com `escala` pixels da tela, e cada menu fica no centro.
  Um ponto de menu vira: pixels de interface na referência, mais o quanto o
  menu andou com o centro, vezes a escala atual.
- Mundo 3D (ninhos e ovos): o tamanho das coisas na tela acompanha a altura da
  área do jogo e o FOV (campo de visão). `mundo` diz quantas vezes maiores que
  na referência elas aparecem.

Na tela de referência, todas as conversões devolvem exatamente as medidas
originais. A escala da interface e o FOV vêm do options.txt do jogo (só leitura);
sem ele, valem a interface automática e o FOV 110.
"""

import math
import time
from functools import lru_cache
from pathlib import Path

PERFIS = Path.home() / "AppData/Roaming/ModrinthApp/profiles"
OPCOES = PERFIS / "Planeta Cobblemon/options.txt"
# se o perfil do jogo tiver outro nome: pastas de perfis de outros lançadores
OUTROS_PERFIS = [
    PERFIS,
    Path.home() / "curseforge/minecraft/Instances",
    Path.home() / "AppData/Roaming/PrismLauncher/instances",
]
MINECRAFT = Path.home() / "AppData/Roaming/.minecraft/options.txt"  # o lançador oficial

REF_LARGURA, REF_ALTURA = 1920, 1009  # área do jogo na tela de referência
REF_ESCALA = 4                        # a interface automática nessa área
REF_FOV = 110                         # campo de visão ("Quake Pro")

# tamanho, em pixels de interface, dos menus que o bot usa (o jogo os centraliza)
STS = (176, 168)  # o /sts: um baú de 3 linhas, com o inventário embaixo
PC = (349, 205)   # o /pc do Cobblemon

_lidas = {"quando": -1e9, "opcoes": {}}
# a pasta do jogo aberto, tirada da linha de comando dele (o fundo.py preenche)
pasta_do_jogo = None


def arquivo_opcoes():
    """O options.txt do jogo: o do perfil "Planeta Cobblemon" do Modrinth; se ele
    tiver outro nome, o do perfil com "cobblemon" no nome aberto por último; e,
    sem nenhum desses, o do lançador oficial. None se não achar nenhum.

    Com o jogo aberto, vale antes de tudo o da pasta dele, qualquer que seja o launcher.
    """
    if pasta_do_jogo and (pasta_do_jogo / "options.txt").exists():
        return pasta_do_jogo / "options.txt"
    if OPCOES.exists():
        return OPCOES
    achados = []
    for pasta in OUTROS_PERFIS:
        for modelo in ("*/options.txt", "*/.minecraft/options.txt", "*/minecraft/options.txt"):
            try:
                achados += [(p.stat().st_mtime, p) for p in pasta.glob(modelo)
                            if "cobblemon" in p.relative_to(pasta).parts[0].lower()]
            except OSError:
                pass
    if achados:
        return max(achados)[1]
    return MINECRAFT if MINECRAFT.exists() else None


def opcoes(agora=False):
    """As opções do jogo (só lê o options.txt; relê a cada 10 s ou se agora=True)."""
    if agora or time.time() - _lidas["quando"] > 10:
        arquivo = arquivo_opcoes()
        try:
            linhas = arquivo.read_text(encoding="utf-8").splitlines() if arquivo else []
        except OSError:
            linhas = []
        _lidas["opcoes"] = dict(linha.split(":", 1) for linha in linhas if ":" in linha)
        _lidas["quando"] = time.time()
    return _lidas["opcoes"]


def _numero(texto, padrao):
    try:
        return float(texto)
    except (TypeError, ValueError):
        return padrao


def escala_gui(largura, altura, escolhida=0, unicode=False):
    """A escala da interface, calculada como o Minecraft calcula (0 = automática)."""
    escala = 1
    while (escala != escolhida and escala < largura and escala < altura
           and largura // (escala + 1) >= 320 and altura // (escala + 1) >= 240):
        escala += 1
    if unicode and escala % 2:
        escala += 1
    return escala


def _focal(altura, fov):
    """Pixels da tela por unidade de largura no mundo, a uma unidade da câmera."""
    return altura / 2 / math.tan(math.radians(fov) / 2)


class Tela:
    """As medidas de uma área do jogo de `largura` x `altura` pixels."""

    def __init__(self, largura, altura, escolhida=0, unicode=False, fov=REF_FOV):
        self.largura, self.altura = largura, altura
        self.escolhida = escolhida
        self.escala = escala_gui(largura, altura, escolhida, unicode)
        # a grade da interface: pixels da tela divididos pela escala, arredondando para cima
        self.gui = (-(-largura // self.escala), -(-altura // self.escala))
        self.mundo = _focal(altura, fov) / _focal(REF_ALTURA, REF_FOV)

    def desvio(self, menu):
        """Quantos pixels de interface o menu andou em relação à referência."""
        largura, altura = menu
        referencia = (-(-REF_LARGURA // REF_ESCALA), -(-REF_ALTURA // REF_ESCALA))
        return ((self.gui[0] - largura) // 2 - (referencia[0] - largura) // 2,
                (self.gui[1] - altura) // 2 - (referencia[1] - altura) // 2)

    def no_menu(self, x, y, menu):
        """O ponto (x, y), medido no menu na tela de referência, nesta tela."""
        dx, dy = self.desvio(menu)
        return (math.floor((x / REF_ESCALA + dx) * self.escala),
                math.floor((y / REF_ESCALA + dy) * self.escala))

    def pixels(self, distancia):
        """Uma distância de menu, medida em pixels na referência, nesta tela."""
        return math.floor(distancia * self.escala / REF_ESCALA)

    def problema(self):
        """Por que esta tela não serve para o bot, ou None se serve."""
        if self.escala < 2:
            if self.escolhida == 1:
                return ("a escala da interface do jogo está em 1: escolha outra "
                        "(Options > Video Settings > GUI Scale)")
            return "a janela do Minecraft está pequena demais: deixe-a maximizada"
        if self.gui[0] < PC[0] or self.gui[1] < PC[1]:
            return ("o /pc não cabe na tela com esta escala de interface: escolha uma "
                    "menor no jogo (Options > Video Settings > GUI Scale)")
        return None


def medidas(largura, altura):
    """As medidas da área do jogo atual, com a interface e o FOV do options.txt."""
    o = opcoes()
    escolhida = int(_numero(o.get("guiScale"), 0))
    unicode = o.get("forceUnicodeFont") == "true"
    # o options.txt guarda o FOV de -1 (30) a 1 (110)
    fov = 70 + 40 * _numero(o.get("fov"), (REF_FOV - 70) / 40)
    return _medidas(largura, altura, escolhida, unicode, fov)


@lru_cache(maxsize=16)
def _medidas(largura, altura, escolhida, unicode, fov):
    return Tela(largura, altura, escolhida, unicode, fov)
