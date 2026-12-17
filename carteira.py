"""Quanto o jogador tem na carteira: o /carteira do servidor.

O servidor responde no chat:

    Carteira:
    Moedas: 2.798.178,2
    Pontos: 56
    ...

O bot lê a linha "Moedas:" (o rótulo num amarelo escuro e o valor num amarelo claro)
com as fontes que ele conhece (leitor.py). É o primeiro comando de cada ligada, e
depois a cada CADA segundos: a diferença para a primeira leitura é o quanto rendeu,
de verdade, em vez da soma das vendas anotadas.
"""

import re
import time

import fundo
import leitor
import vendedor

COMANDO = "/carteira"
ROTULO = "Moedas:"
COR_ROTULO = (223, 167, 18)
COR_VALOR = (241, 215, 71)
CADA = 5 * 60          # segundos entre uma leitura e a próxima
DE_NOVO = 60           # sem conseguir ler: tenta de novo depois disso
FALHAS_SEGUIDAS = 3    # sem ler tantas vezes seguidas, passa a tentar só a cada DESISTINDO
DESISTINDO = 15 * 60
RESPOSTA = 4           # segundos esperando a resposta no chat
FORMATO = re.compile(r"\d{1,3}(\.\d{3})*(,\d+)?")


def numero(texto):
    """ "2.798.178,2" -> 2798178.2; None se não estiver nesse formato."""
    if not texto or not FORMATO.fullmatch(texto):
        return None
    return float(texto.replace(".", "").replace(",", "."))


def texto(valor):
    """2798178.2 -> "2.798.178,2" (como o servidor escreve; sem a vírgula se for inteiro)."""
    inteiro, fracao = f"{valor:,.1f}".split(".")
    inteiro = inteiro.replace(",", ".")
    return inteiro if fracao == "0" else f"{inteiro},{fracao}"


def ler(imagem):
    """As moedas que o chat mostra na resposta do /carteira (a mais nova), ou None."""
    chat = vendedor.recorte_do_chat(imagem)
    if chat is None:
        return None
    return numero(leitor.ler_no_chat(chat[0], ROTULO, COR_ROTULO, COR_VALOR,
                                     "0123456789.,", chat[1]))


def consultar(esperar=time.sleep):
    """Manda o /carteira e lê a resposta. As moedas, ou None se não leu.

    A resposta fica uns 10 s no chat fechado: uma de outro /carteira só estaria lá se
    alguém o mandou há pouco, e então mostra o mesmo valor.
    """
    if not fundo.limpar_tela():
        raise fundo.Parada(fundo.MENU_PRESO)
    fundo.tecla("t")
    time.sleep(0.6)
    fundo.escrever(COMANDO)
    time.sleep(0.3)
    fundo.tecla("enter")
    fim = time.time() + RESPOSTA
    while True:
        esperar(0.5)
        imagem = fundo.ver()
        moedas = ler(imagem)
        if moedas is not None or time.time() >= fim:
            if moedas is None:
                fundo.limpar_tela()  # se o chat ficou aberto
            return moedas
