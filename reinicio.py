"""O reinício do servidor: o /uar tempo e o registro, para descobrir se há um padrão.

O servidor responde no chat (achado pelo dono em 20/12/2026):

    Tempo até o próximo restart: 6h 2min 28s      (verde)
    Tempo desde o último restart: 1h 25min 49s    (amarelo)

O bot manda o /uar tempo de tempos em tempos (nunca com você jogando), mais vezes
perto do reinício, e anota cada leitura em reinicios.csv, junto com o que acontece em
volta dele: o /sts desativado e a ida para o spawn. Com alguns dias anotados dá para
ver se o servidor reinicia sempre nos mesmos horários (estimativa()) e quanto antes o
/sts é desativado.
"""

import csv
import re
import time
from datetime import datetime

import fundo
import leitor
import lugares
import vendedor

COMANDO = "/uar tempo"
ROTULO = "restart:"  # sem os acentos de "até o próximo" e "último", que a fonte do bot não lê
VERDE = (85, 255, 85)      # "Tempo até o próximo restart: ..."
AMARELO = (255, 255, 85)   # "Tempo desde o último restart: ..."
ALFABETO = "0123456789hmins"
CADA = 30 * 60             # longe do reinício, uma leitura a cada 30 min
PERTO = 30 * 60            # a menos disso do reinício...
CADA_PERTO = 5 * 60        # ... a cada 5 min
DE_NOVO = 5 * 60           # sem conseguir ler: tenta de novo depois disso
FALHAS_SEGUIDAS = 3        # sem ler tantas vezes seguidas, só a cada CADA
DEPOIS = 10 * 60           # passado o reinício, a próxima leitura (o servidor volta)
RESPOSTA = 4               # segundos esperando a resposta no chat
ARQUIVO = lugares.DADOS / "reinicios.csv"
COLUNAS = ["quando", "evento", "proximo_reinicio", "ultimo_reinicio"]
JUNTOS = 10 * 60           # reinícios anotados a menos disso são o mesmo
FORMATO = "%d/%m/%Y %H:%M:%S"


def segundos(texto):
    """ "6h 2min 28s" -> 21748; None se não estiver nesse formato."""
    if not texto or not re.fullmatch(r"(\d+h)? ?(\d+min)? ?(\d+s)?", texto.strip()):
        return None
    total = 0
    for numero, unidade in re.findall(r"(\d+)(h|min|s)", texto):
        total += int(numero) * {"h": 3600, "min": 60, "s": 1}[unidade]
    return total if re.search(r"\d", texto) else None


def duracao(segundos_):
    """21748 -> "6h 2min" (como o painel e o registro mostram)."""
    horas, resto = divmod(int(segundos_), 3600)
    minutos = resto // 60
    if horas:
        return f"{horas}h {minutos}min" if minutos else f"{horas}h"
    return f"{minutos}min" if minutos else f"{int(segundos_)}s"


def ler(imagem):
    """(segundos até o próximo reinício, segundos desde o último) da resposta do /uar
    tempo no chat, ou None. O "desde" pode faltar (None)."""
    chat = vendedor.recorte_do_chat(imagem)
    if chat is None:
        return None
    falta = segundos(leitor.ler_no_chat(chat[0], ROTULO, VERDE, VERDE, ALFABETO, chat[1],
                                        espacos=True))
    if falta is None:
        return None
    desde = segundos(leitor.ler_no_chat(chat[0], ROTULO, AMARELO, AMARELO, ALFABETO,
                                        chat[1], espacos=True))
    return falta, desde


def consultar(esperar=time.sleep):
    """Manda o /uar tempo e lê a resposta: (falta, desde) ou None. Como o /carteira."""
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
        lido = ler(fundo.ver())
        if lido is not None or time.time() >= fim:
            if lido is None:
                fundo.limpar_tela()  # se o chat ficou aberto
            return lido


def _texto(momento):
    return datetime.fromtimestamp(momento).strftime(FORMATO) if momento else ""


def _momento(texto):
    try:
        return datetime.strptime(texto, FORMATO).timestamp()
    except (TypeError, ValueError):
        return None


def anotar(evento, proximo=None, ultimo=None, quando=None, arquivo=None):
    """Uma linha em reinicios.csv: "uar" (a leitura do /uar tempo, com as horas do
    próximo e do último reinício), "sts desativado" ou "spawn" (o que o bot viu)."""
    arquivo = arquivo or ARQUIVO
    novo = not arquivo.exists()
    try:
        with arquivo.open("a", newline="", encoding="utf-8") as f:
            escritor = csv.writer(f)
            if novo:
                escritor.writerow(COLUNAS)
            escritor.writerow([_texto(quando or time.time()), evento, _texto(proximo),
                               _texto(ultimo)])
    except OSError as erro:  # o OneDrive segurando o arquivo: perde só esta linha
        print(f"  não consegui anotar em {arquivo.name}: {erro}")


def linhas(arquivo=None):
    """As linhas de reinicios.csv: [(quando, evento, próximo, último)], em segundos."""
    arquivo = arquivo or ARQUIVO
    try:
        with arquivo.open(newline="", encoding="utf-8") as f:
            leitor_csv = csv.reader(f)
            next(leitor_csv, None)
            return [(_momento(l[0]), l[1], _momento(l[2]), _momento(l[3]))
                    for l in leitor_csv if len(l) >= 4 and _momento(l[0])]
    except OSError:
        return []


def reinicios(arquivo=None):
    """Os reinícios que as leituras mostram (o "último" de cada uma e o "próximo" que já
    passou), sem repetir: a média dos que ficam a menos de JUNTOS um do outro."""
    agora = time.time()
    vistos = []
    for _, evento, proximo, ultimo in linhas(arquivo):
        if evento != "uar":
            continue
        vistos += [m for m in (ultimo, proximo) if m and m < agora]
    grupos = []
    for momento in sorted(vistos):
        if grupos and momento - grupos[-1][-1] < JUNTOS:
            grupos[-1].append(momento)
        else:
            grupos.append([momento])
    return [sum(g) / len(g) for g in grupos]


def estimativa(arquivo=None):
    """O que os reinícios anotados mostram, em uma linha (ou None sem nenhum): os
    horários e o intervalo entre eles, para ver se há um padrão."""
    vistos = reinicios(arquivo)
    if not vistos:
        return None
    horarios = ", ".join(datetime.fromtimestamp(m).strftime("%d/%m %H:%M") for m in vistos[-6:])
    texto = f"{len(vistos)} reinício(s) anotado(s): {horarios}"
    if len(vistos) >= 2:
        intervalos = [b - a for a, b in zip(vistos, vistos[1:])]
        menor, maior = min(intervalos), max(intervalos)
        texto += f"; de um a outro, {duracao(menor)}"
        if maior - menor > 15 * 60:
            texto += f" a {duracao(maior)} (sem um intervalo fixo, por enquanto)"
        else:
            texto += " (parece fixo)"
    return texto


def proximo_previsto(arquivo=None):
    """A hora do próximo reinício pela leitura mais nova do /uar tempo que ainda não
    passou, ou None."""
    agora = time.time()
    futuros = [proximo for _, evento, proximo, _ in linhas(arquivo)
               if evento == "uar" and proximo and proximo > agora]
    return futuros[-1] if futuros else None
