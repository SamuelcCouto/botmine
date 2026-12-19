"""Teste NO JOGO DE VERDADE: liga pelo painel, acompanha venda, /pc e coleta, e desliga.

ATENÇÃO: vende de verdade no /sts, como o botão Ligar. Antes, deixe o jogo pronto
como para usar o bot (Minecraft maximizado no monitor 1920x1080, F3+P, personagem de
frente para as 4 pastures) e o painel de verdade fechado.

uso, na pasta do bot:  python testes\\teste_painel_jogo.py

O bot espera ao ligar o tempo escolhido no painel para voltar a agir (sem escolher, 1
min). Desliga quando vê a primeira coleta (ou depois de 260 s)
e mostra se o personagem voltou à altura normal (soltou o Shift) e se ficou sem menu
aberto. As fotos da
janela ficam em testes\\saida.
"""
import ctypes
import sys
import time
import tkinter as tk
from ctypes import wintypes
from pathlib import Path

PASTA = Path(__file__).resolve().parent.parent
SAIDA = Path(__file__).resolve().parent / "saida"
SAIDA.mkdir(exist_ok=True)
sys.path.insert(0, str(PASTA))
ctypes.windll.user32.SetProcessDPIAware()
real = sys.__stdout__

import captura  # noqa: E402
import fundo  # noqa: E402
import painel  # noqa: E402
import visao  # noqa: E402

# tudo o que o bot escreve, guardado aqui também: a janela some ao fechar
escrito = []
_escrever = painel.Saida.write
def _escrever_e_guardar(self, texto):
    escrito.append(texto)
    return _escrever(self, texto)
painel.Saida.write = _escrever_e_guardar

if not fundo._janela():
    sys.exit("Não achei a janela do Minecraft: abra o jogo antes deste teste.")
retangulo = wintypes.RECT()
ctypes.windll.user32.GetWindowRect(fundo._janela(), ctypes.byref(retangulo))
raiz = tk.Tk()
p = painel.Painel(raiz)
raiz.geometry(f"660x520+{retangulo.left + 40}+{retangulo.bottom - 600}")
inicio = time.time()
dados = {}


def relatar(texto):
    real.write(f"{time.strftime('%H:%M:%S')} {texto}\n")
    real.flush()


def foto_painel(nome):
    raiz.update()
    captura.capturar(int(raiz.wm_frame(), 16)).save(SAIDA / f"{nome}.png")


def altura_dos_ninhos():
    ninhos = visao.achar_ninhos(captura.capturar(fundo._janela()))
    return round(sum(n["y"] for n in ninhos) / len(ninhos)) if len(ninhos) == 4 else None


def texto():
    return "".join(escrito)


def acompanhar():
    t = texto()
    if time.time() - inicio > 260:
        relatar("FALHOU: passou de 260 s")
        p.fechar()
        return
    # a primeira rodada: com ovo, desliga no meio dela (andando agachado); sem, logo depois
    if "ovos nas pastures: [" in t or dados.get("rodadas"):
        com_ovo = "ovos nas pastures: [" in t
        raiz.after(1500 if com_ovo else 0, lambda: desligar(com_ovo))
        return
    if p.bot and p.bot.motivo_parada:
        relatar(f"PAROU SOZINHO: {p.bot.motivo_parada}")
        p.fechar()
        return
    raiz.after(300, acompanhar)


def desligar(com_ovo):
    dados["altura_andando"] = altura_dos_ninhos()
    foto_painel("painel_jogo_ligado")
    relatar(f"Desligar ({'no meio da coleta, andando agachado' if com_ovo else 'parado'}); "
            f"estado: {p.situacao.cget('text')!r}")
    pedido = time.time()
    p.desligar()

    def checar():
        if p.rodando():
            raiz.after(100, checar)
            return
        dados["parou_em"] = round(time.time() - pedido, 1)
        raiz.after(1200, depois)
    checar()


def depois():
    dados["altura_parado"] = altura_dos_ninhos()
    dados["sem_menu"] = visao.mira_visivel(captura.capturar(fundo._janela()))
    foto_painel("painel_jogo_desligado")
    dados["situacao"] = p.situacao.cget("text")
    p.fechar()


def ligar():
    relatar("Ligar")
    p.ligar()
    rodada = p.bot.rodada

    def contada():
        try:
            return rodada()
        finally:
            dados["rodadas"] = dados.get("rodadas", 0) + 1
    p.bot.rodada = contada
    acompanhar()


raiz.after(1500, ligar)
raiz.mainloop()
relatar("REGISTRO:\n" + texto())
relatar(f"resultado: {dados}")
