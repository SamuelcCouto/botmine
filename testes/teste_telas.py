"""Testa o bot em outras telas, com imagens do seu jogo redesenhadas (nada vai para o Minecraft).

uso, na pasta do bot:  python testes\\teste_telas.py

As imagens são da tela de referência (área do jogo 1920x1009, interface 4, FOV
110): os menus em testes\\amostras e o mundo nas amostra_*.png da pasta do bot.
Aqui elas são redesenhadas como o jogo as desenharia em outras telas e escalas de
interface, e o bot tem de ler nelas o mesmo que lê na referência:
- menus (/sts e /pc): cada pixel da tela nova pega o pixel da referência no
  mesmo ponto da interface, com o menu centralizado na tela nova;
- mundo: a cena ampliada ou reduzida a partir da mira, como numa tela mais alta
  ou mais baixa com o mesmo FOV (numa tela proporcionalmente mais larga que a de
  referência, que mostra dos lados o que as imagens não têm, o mundo fica sem
  teste);
- letras em itálico da dica do /sts: o redesenho não serve para elas (o jogo
  inclina as letras de um jeito em cada escala), então elas são desenhadas letra
  por letra, em cada escala, nas duas fontes que o bot conhece: a do jogo do dono e a
  original do Minecraft;
- a mensagem do /sts desativado no chat: desenhada como o jogo a desenha, em cada
  tela e em alguns tamanhos do texto do chat (o do dono é 81,87%, e então cada
  pixel da fonte vale 3,27 pixels da tela), nas duas fontes. A imagem de verdade é a
  chat_sts_desativado.png, de testes\\amostras;
- a resposta do /carteira no chat (as moedas): a imagem de verdade (carteira_chat.png,
  de testes\\amostras, só o pedaço do chat) e desenhada em cada tela, tamanho do texto
  do chat e fonte;
- outra máquina de verdade (outra_maquina_*.png, de testes\\amostras): o /sts e os
  ninhos em outra tela, com a interface em 2 e a fonte original do Minecraft;
- as mensagens laranja e amarelas do servidor (a resposta do /home breed, os avisos de
  reinício), cor de palha: desenhadas como o jogo, com o chat cheio, não podem formar
  uma fileira de ninhos;
- o spawn e a luz laranja do fim de tarde, de verdade (spawn_*.png e
  pastures_luz_laranja.png, de testes\\amostras, com os apelidos e o minimapa tapados):
  no spawn, nenhuma fileira; nas pastures, os ovos, que a luz laranja deixa menos azuis.

A prova final continua sendo o jogo de verdade numa tela de outro tamanho.
"""
import atexit
import math
import shutil
import sys
import tempfile
import time
from pathlib import Path

PASTA = Path(__file__).resolve().parent.parent
AMOSTRAS = Path(__file__).resolve().parent / "amostras"
sys.path.insert(0, str(PASTA))

from PIL import Image, ImageDraw  # noqa: E402

import carteira  # noqa: E402
import reinicio  # noqa: E402
import leitor  # noqa: E402
import gravador  # noqa: E402
import pc  # noqa: E402
import tela  # noqa: E402
import vendedor  # noqa: E402
import visao  # noqa: E402
from regras import pode_vender  # noqa: E402
gravador.usar_pasta(Path(__file__).resolve().parent / "saida" / "gravacao_teste")

# as opções do jogo de mentira, sem ler as do seu jogo: interface automática, FOV 110
opcoes = {}
tela.opcoes = lambda agora=False: opcoes

# o jogo de mentira: a imagem redesenhada; nada de mouse, teclas ou espera
atual = {}
vendedor.fundo.ver = lambda: atual["imagem"]
vendedor.fundo.tamanho = lambda: atual["imagem"].size
vendedor.apontar = lambda x, y: None
vendedor.fundo.seu_mouse = lambda: (0, 0, False)  # o seu mouse parado, longe do jogo
time.sleep = lambda s: None
temporaria = Path(tempfile.mkdtemp(prefix="carsex_"))
atexit.register(shutil.rmtree, temporaria, True)
vendedor.DEPURACAO = temporaria  # imagens de dica não reconhecida

# área do jogo, escala da interface escolhida (0 = automática), descrição
TELAS = [
    (1920, 1009, 0, "monitor 1920x1080 maximizado (a referência)"),
    (1920, 1009, 3, "monitor 1920x1080, interface 3"),
    (1920, 1057, 3, "a tela do amigo que reportou o PC em português (19/12): 1920x1057, interface 3"),
    (1920, 1009, 2, "monitor 1920x1080, interface 2"),
    (2560, 1369, 0, "monitor 2560x1440 maximizado"),
    (3840, 2089, 0, "monitor 4K maximizado"),
    (2560, 1009, 0, "monitor ultrawide 2560x1080 maximizado"),
    (1600, 829, 0, "monitor 1600x900 maximizado"),
    (1366, 697, 0, "notebook 1366x768 maximizado"),
    (1280, 649, 0, "monitor 1280x720 maximizado"),
    (1280, 953, 0, "monitor 1280x1024 (5:4) maximizado"),
    (1920, 1129, 0, "monitor 1920x1200 (16:10) maximizado"),
    (1440, 829, 0, "notebook 1440x900 (16:10) maximizado"),
    # com a escala do Windows maior, a barra de tarefas e a de título crescem
    (1920, 981, 0, "notebook 1920x1080 com o Windows em 125%"),
    (1920, 962, 0, "notebook 1920x1080 com o Windows em 150%"),
    (1024, 697, 0, "janela de 1024x720"),
    (700, 505, 0, "janela estreita de 700x505"),
]
# telas em que o bot não serve, com o começo do aviso que ele dá
RECUSADAS = [
    (600, 400, 0, "a janela do Minecraft está pequena demais"),
    (1300, 1009, 0, "o /pc não cabe na tela"),
    (1920, 1009, 1, "a escala da interface do jogo está em 1"),
]
PONTOS_STS = [(x, vendedor.Y_PARTY) for x in vendedor.X_PARTY.values()] + [vendedor.ESCOLHIDO]

falhas = []


def conferir(certo, texto):
    if not certo:
        falhas.append(texto)
        print("  FALHOU:", texto)


def medidas(largura, altura, escolhida):
    opcoes.clear()
    if escolhida:
        opcoes["guiScale"] = str(escolhida)
    return tela.medidas(largura, altura)


# ---- redesenho das imagens ----

def _amostrar(imagem, xs, ys):
    """Imagem nova: o pixel (i, j) é o pixel (xs[i], ys[j]) da imagem (fora dela, preto)."""
    largura, altura = imagem.size
    colunas = Image.new("RGB", (len(xs), altura))
    for i, x in enumerate(xs):
        if 0 <= x < largura:
            colunas.paste(imagem.crop((x, 0, x + 1, altura)), (i, 0))
    nova = Image.new("RGB", (len(xs), len(ys)))
    for j, y in enumerate(ys):
        if 0 <= y < altura:
            nova.paste(colunas.crop((0, y, len(xs), y + 1)), (0, j))
    return nova


def menu_em(imagem, t, menu):
    """O menu da imagem de referência como o jogo o desenharia na tela t."""
    dx, dy = t.desvio(menu)
    xs = [math.floor(((i + 0.5) / t.escala - dx) * tela.REF_ESCALA) for i in range(t.largura)]
    ys = [math.floor(((j + 0.5) / t.escala - dy) * tela.REF_ESCALA) for j in range(t.altura)]
    return _amostrar(imagem, xs, ys)


def mira(t):
    """O centro da mira na tela t (o centro do pixel do meio da cruz)."""
    x, y = visao.centro_da_mira(t.largura, t.altura)
    return x + 0.5, y + 0.5


def mapa_do_mundo(t):
    """De que pixel da referência vem cada coluna e cada linha da tela t, com o mesmo FOV.

    A cena é ampliada ou reduzida a partir da mira: o jogo a desenha uns pixels
    fora do centro, e quantos depende da tela (o arredondamento da interface).
    None se a tela t mostra o que a imagem não tem: uma tela proporcionalmente
    mais larga que a de referência mostra mais dos lados.
    """
    k = t.mundo
    (rx, ry), (nx, ny) = MIRA_REF, mira(t)
    xs = [math.floor((i + 0.5 - nx) / k + rx) for i in range(t.largura)]
    ys = [math.floor((j + 0.5 - ny) / k + ry) for j in range(t.altura)]
    fora = max(-min(xs), max(xs) - (tela.REF_LARGURA - 1),
               -min(ys), max(ys) - (tela.REF_ALTURA - 1))
    if fora > 8:
        return None
    # a mira fora do centro deixa umas poucas linhas para fora: repete a da borda
    return ([min(max(x, 0), tela.REF_LARGURA - 1) for x in xs],
            [min(max(y, 0), tela.REF_ALTURA - 1) for y in ys])


def desenhar(px, texto, gx, gy, cor, italico, s, fonte):
    """Desenha o texto como o jogo, a partir do ponto (gx, gy) da interface, na escala s.

    Cada pixel da fonte é um quadrado de 1x1 da interface. No itálico, a letra
    inclina: 1 pixel de fonte para a direita no topo e 1 para a esquerda na base.
    Um pixel da tela é pintado se o centro dele cai num pixel da letra.
    """
    pena = 0
    for letra in texto:
        avanco, linhas = leitor._glifo(letra, fonte)
        for py in range(gy * s, (gy + 8) * s):
            y = (py + 0.5) / s - gy  # altura dentro da letra, em pixels de fonte
            bits = linhas[int(y)]
            desvio = 1 - 0.25 * y if italico else 0
            for px_ in range((gx + pena - 2) * s, (gx + pena + 10) * s):
                u = (px_ + 0.5) / s - gx - pena - desvio
                if bits and 0 <= u < 8 and bits >> int(u) & 1:
                    px[px_, py] = cor
        pena += avanco


CHAT_DONO = 0.8186619718309859  # o tamanho do texto do chat no jogo do dono (81,87%)
TAMANHOS_DO_CHAT = (1.0, CHAT_DONO, 0.6)  # 100% é o padrão do jogo
CHAT_DESATIVADO = ["Your party was full! Magikarp has been added to Your PC.",
                   "O comando /sts está desativado no momento."]
CHAT_OUTRO = ["Your party was full! Magikarp has been added to Your PC.",
              "O comando /pc está desativado no momento."]
BRANCO_DO_CHAT = (251, 251, 251)
LARANJA, AMARELO = (251, 168, 0), (251, 251, 84)  # o §6 e o §e, como o chat os desenha
# o chat cheio no spawn, depois de reiniciar: cada linha é cor de palha para o bot
CHAT_DO_REINICIO = [("Teleportando para a home breed...", LARANJA),
                    ("[Sistema] Treinadores foram desativados para preparar para reinicio.",
                     LARANJA),
                    ("Voce precisa esperar 3 segundos para teleportar de novo.", AMARELO),
                    ("Teleportando para a home breed...", LARANJA),
                    ("O comando /home esta desativado no momento.", AMARELO),
                    ("Teleportando para a home breed...", LARANJA),
                    ("Bem-vindo ao Planeta Cobblemon! Use /warp para explorar.", AMARELO),
                    ("Teleportando para a home breed...", LARANJA),
                    ("a a a a a a a a a a a a a a a a", LARANJA),
                    ("Teleportando para a home breed...", LARANJA)]
# a resposta do /carteira: o rótulo e o valor em cores diferentes, como o servidor manda
CARTEIRA_VALOR = "1.234.567,8"
CHAT_CARTEIRA = ["Carteira:",
                 [("Moedas: ", carteira.COR_ROTULO), (CARTEIRA_VALOR, carteira.COR_VALOR)],
                 [("Pontos: ", (221, 81, 0)), ("56", (221, 81, 0))],
                 [("Almas: ", (140, 6, 206)), ("115", (140, 6, 206))],
                 [("Estrelas: ", (241, 176, 1)), ("0", (241, 176, 1))],
                 [("Coroas: ", (0, 181, 208)), ("0", (0, 181, 208))]]
# a resposta do /uar tempo (sem os acentos, que a fonte do teste não desenha; o bot lê
# depois de "restart:")
CHAT_UAR = [[("Tempo ate o proximo restart: 6h 2min 28s", reinicio.VERDE)],
            [("Tempo desde o ultimo restart: 1h 25min 49s", reinicio.AMARELO)]]
# o spawn de verdade: armaduras douradas e a barra de fome numa diagonal, e uma linha
# laranja do servidor no chat, que a visão de antes via como 4 ninhos
SPAWN = ("spawn_armaduras.png", "spawn_chat_do_servidor.png")


def glifo_do_chat(letra, fonte):
    """(avanço, pixels acesos) de uma letra; o "á" não está na fonte: "a" com acento.

    O acento sobe acima do topo das letras, como os acentos do jogo.
    """
    avanco, linhas = leitor._glifo("a" if letra == "á" else letra, fonte)
    acesos = {(x, y) for y, bits in enumerate(linhas) for x in range(8) if bits >> x & 1}
    return avanco, acesos | ({(3, -2), (2, -1)} if letra == "á" else set())


def chat_desenhado(t, cs, linhas, mundo=(40, 90, 40), fonte="ascii.png"):
    """O chat como o jogo o desenha, com as linhas da mais antiga à mais nova. Cada
    linha é um texto (branco) ou (texto, cor).

    Uma linha também pode ser uma lista de pedaços (texto, cor), um depois do outro.

    O texto do chat tem o tamanho da interface vezes cs (o "Chat Text Size", chatScale
    nas opções): um pixel de fonte vale t.escala * cs pixels da tela, quase nunca um
    número inteiro, e um pixel da tela é pintado se o centro dele cai no pixel de
    fonte. A linha mais nova fica 40 pixels de interface acima da base da tela; cada
    linha tem 9 pixels de fonte de altura, fundo escurecido, o texto a 4 pixels de
    fonte da borda e a sombra 1 pixel abaixo e à direita.
    """
    imagem = Image.new("RGB", (t.largura, t.altura), mundo)
    desenho = ImageDraw.Draw(imagem)
    s = t.escala * cs
    base = math.floor((t.gui[1] - 40) / cs)  # a base da linha mais nova, em pixels de fonte

    def pintar(u0, v0, u1, v1, cor):
        """O retângulo [u0, u1) x [v0, v1), em pixels de fonte do chat."""
        desenho.rectangle((math.ceil(u0 * s - 0.5), math.ceil(v0 * s - 0.5),
                           math.ceil(u1 * s - 0.5) - 1, math.ceil(v1 * s - 0.5) - 1), fill=cor)

    for r, linha in enumerate(reversed(linhas)):
        if isinstance(linha, str):
            pedacos = [(linha, BRANCO_DO_CHAT)]
        else:
            pedacos = [linha] if isinstance(linha, tuple) else linha
        topo = base - 9 * (r + 1)
        pintar(0, topo, 4 + math.ceil(320 / cs) + 8, topo + 9, tuple(c // 2 for c in mundo))
        # a sombra (a cor do texto a 1/4), e o texto
        for desvio in (1, 0):
            pena = 4
            for texto, tinta in pedacos:
                cor = tuple(c // 4 for c in tinta) if desvio else tinta
                for letra in texto:
                    avanco, acesos = glifo_do_chat(letra, fonte)
                    for x, y in acesos:
                        u, v = pena + x + desvio, topo + 1 + y + desvio
                        pintar(u, v, u + 1, v + 1, cor)
                    pena += avanco
    return imagem


def dica(ivs, preco, shiny="N", ha="N"):
    """As linhas da dica de um Magikarp que o bot lê: [[(texto, cor, itálico, espaço depois)]]."""
    return [[("Magikarp", leitor.AMARELO_OURO, False, 0)],
            [(f"Shiny: {shiny}", leitor.AMARELO, True, 0)],
            [(f"HA: {ha}", leitor.VERDE_ESCURO, True, 0)],
            [(f"IVs: {ivs}%", leitor.AMARELO_OURO, True, 0)],
            [("Pre", leitor.BRANCO, True, 18), (f"{preco}.00", leitor.BRANCO, True, 0)]]


def dica_desenhada(s, linhas, fonte):
    """Uma dica como a do /sts, com essas linhas, na escala s."""
    imagem = Image.new("RGB", (140 * s, (8 + 10 * len(linhas)) * s), (16, 0, 16))
    px = imagem.load()
    for i, partes in enumerate(linhas):
        gx = 4
        for texto, cor, italico, depois in partes:
            desenhar(px, texto, gx, 4 + 10 * i, cor, italico, s, fonte)
            gx += sum(leitor._glifo(c, fonte)[0] for c in texto) + depois
    return imagem


# ---- o que o bot lê ----

def vira(t, x):
    """True se, no ponto x, a dica pode sair à esquerda do cursor (tela estreita)."""
    return x // t.escala + 12 + 140 > t.gui[0]


def ler_sts(imagem):
    atual["imagem"] = imagem
    t = tela.medidas(*imagem.size)
    dicas = []
    for p in PONTOS_STS:
        x, y = vendedor.no_sts(p)
        d = vendedor.dica_em(x, y)
        # numa tela estreita, o recorte pega os dois lados do cursor; na imagem
        # copiada do jogo há a dica de outro slot, que no jogo não estaria lá
        # (só aparece a dica do slot apontado): esse ponto não conta
        dicas.append("vira" if vira(t, x) else (d["vazio"], d["magikarp"]))
    # o itálico não sai igual no redesenho: aqui só valem "Magikarp" e "Slot vazio"
    return {"tela_sts": vendedor.tela_sts(imagem), "dicas": dicas}


# a caixa pelo título desenhado com a fonte do PC (Box 1 a 50, e a "Magikarp 100" de um
# print do dono, em pc_caixa_nomeada*.png)
CAIXAS_DO_TESTE = pc.Caixas({4: "Magikarp 100"})


def ler_pc(imagem):
    atual["imagem"] = imagem
    return {
        "caixa": pc.caixa_atual(imagem, CAIXAS_DO_TESTE),
        "livres": [pc.livre(imagem, i) for i in range(len(pc.CAIXA))],
        "textos": {nome: pc._texto(imagem, nome) for nome in pc.TEXTOS},
        "ocupados": [pc.ocupado(imagem, i) for i in range(len(pc.CAIXA))],
        "shiny": [pc.shiny(imagem, i) for i in range(len(pc.CAIXA))],
        "vagas": pc.vagas_no_time(imagem),
    }


def casa_do_sts(t, x, y):
    """A casa (coluna, altura) do /sts em que o ponto cai, como o jogo confere o mouse."""
    gx, gy = x / t.escala, y / t.escala
    esquerda, topo = (t.gui[0] - tela.STS[0]) // 2, (t.gui[1] - tela.STS[1]) // 2
    # 3 linhas do baú, 3 do inventário e a barra de baixo
    for linha in (18, 36, 54, 85, 103, 121, 143):
        for coluna in range(9):
            cx, cy = esquerda + 8 + 18 * coluna, topo + linha
            if cx - 1 <= gx < cx + 17 and cy - 1 <= gy < cy + 17:
                return coluna, linha
    return None


def no_menu_relativo(t, x, y, menu):
    """O ponto em pixels de interface, contado do canto do menu."""
    esquerda, topo = ((g - m) // 2 for g, m in zip(t.gui, menu))
    return x / t.escala - esquerda, y / t.escala - topo


# ---- referência ----

REF = medidas(tela.REF_LARGURA, tela.REF_ALTURA, 0)
MIRA_REF = mira(REF)
# carteira_chat.png e uar_tempo_chat.png são só um pedaço do chat: ficam para os testes
# da carteira e do reinício
imagens = {p.name: Image.open(p).convert("RGB") for p in sorted(AMOSTRAS.glob("*.png"))
           if p.name not in ("carteira_chat.png", "uar_tempo_chat.png")}
# o mundo: as amostras da pasta do bot; as fotos do monitor inteiro (1920x1080) têm a
# área do jogo embaixo da barra de título
for nome, arquivo in (("mundo_noite", "amostra_lanterna.png"), ("mundo_dia1", "amostra_mundo.png"),
                      ("mundo_dia2", "amostra_mundo2.png"), ("mundo_dia3", "amostra_mundo3.png")):
    imagem = Image.open(PASTA / arquivo).convert("RGB")
    if imagem.size != (tela.REF_LARGURA, tela.REF_ALTURA):
        imagem = imagem.crop((0, 23, tela.REF_LARGURA, 23 + tela.REF_ALTURA))
    imagens[nome] = imagem
imagens["mundo_tarde"] = imagens["pastures_luz_laranja.png"]
ref_sts = {n: ler_sts(i) for n, i in imagens.items() if n.startswith("sts")}
ref_pc = {n: ler_pc(i) for n, i in imagens.items() if n.startswith("pc")}
conferir({n: r["caixa"] for n, r in ref_pc.items() if r["textos"]["party"]} == {
    "pc_box1.png": 1, "pc_box2.png": 2, "pc_box3.png": 3, "pc_caixa_nomeada.png": 4,
    "pc_caixa_nomeada_time_cheio.png": 4, "pc_magikarp.png": 1, "pc_time_cheio.png": 1,
    "pc_box1_pt.png": 1, "pc_box2_pt.png": 2, "pc_box3_pt.png": 3, "pc_magikarp_pt.png": 1,
    "pc_time_cheio_pt.png": 1},
    f"referência: as caixas {[(n, r['caixa']) for n, r in ref_pc.items()]}")
ref_mundo = {n: visao.achar_ninhos(i) for n, i in imagens.items() if n.startswith("mundo")}
conferir(all(len(ninhos) == 4 for ninhos in ref_mundo.values()), "referência: ninhos")
conferir([n["ovo"] for n in ref_mundo["mundo_tarde"]] == [False, True, True, True],
         f"referência: os ovos na luz laranja {ref_mundo['mundo_tarde']}")
for arquivo in SPAWN:
    conferir(visao.achar_ninhos(imagens[arquivo]) == [], f"referência: viu ninhos em {arquivo}")
for fonte in leitor.FONTES:
    achados = visao.achar_ninhos(chat_desenhado(REF, CHAT_DONO, CHAT_DO_REINICIO, fonte=fonte))
    conferir(not achados, f"referência, chat laranja cheio, {fonte}: viu ninhos {achados}")
conferir(any(any(m for _, m in r["dicas"]) for r in ref_sts.values()), "referência: dicas")
conferir(any(r["textos"]["magikarp"] for r in ref_pc.values()), "referência: /pc")

# a mensagem do /sts desativado: a imagem de verdade, no chat do dono, e nenhuma outra
opcoes["chatScale"] = str(CHAT_DONO)
inicio = time.perf_counter()
conferir(vendedor.sts_desativado(imagens["chat_sts_desativado.png"]),
         "referência: não viu o /sts desativado na imagem de verdade")
demora = time.perf_counter() - inicio
outras = [n for n, i in imagens.items()
          if n != "chat_sts_desativado.png" and vendedor.sts_desativado(i)]
conferir(not outras, f"referência: viu o /sts desativado em {outras}")
# uma mensagem comprida quebra em duas linhas num chat estreito
conferir(vendedor.sts_desativado(chat_desenhado(REF, CHAT_DONO, CHAT_DESATIVADO[:1] + [
    "O comando /sts está", "desativado no momento."])), "chat estreito: a mensagem em duas linhas")
# o mundo branco atrás do chat (neve, céu): o bot lê só as letras, com o fundo delas
inicio_branco = time.perf_counter()
for fonte in leitor.FONTES:
    conferir(vendedor.sts_desativado(chat_desenhado(REF, CHAT_DONO, CHAT_DESATIVADO,
                                                    (255, 255, 255), fonte)),
             f"mundo branco atrás do chat, {fonte}: não viu o /sts desativado")
    conferir(not vendedor.sts_desativado(chat_desenhado(REF, CHAT_DONO, CHAT_OUTRO,
                                                        (255, 255, 255), fonte)),
             f"mundo branco atrás do chat, {fonte}: viu o /sts desativado numa mensagem do /pc")
print(f"/sts desativado no chat: lido em {demora:.2f} s na imagem de verdade e em "
      f"{(time.perf_counter() - inicio_branco) / 2 / len(leitor.FONTES):.2f} s com o mundo "
      "branco atrás")

# a resposta do /carteira: a imagem de verdade (só o pedaço do chat), e nenhuma outra
real = Image.open(AMOSTRAS / "carteira_chat.png").convert("RGB")
lido = leitor.ler_no_chat(real, carteira.ROTULO, carteira.COR_ROTULO, carteira.COR_VALOR,
                          "0123456789.,", 4 * CHAT_DONO)
conferir(lido == "2.798.178,2", f"referência: leu a carteira de verdade como {lido!r}")
conferir(carteira.numero(lido) == 2798178.2 and carteira.texto(2798178.2) == "2.798.178,2"
         and carteira.texto(5) == "5" and carteira.numero("12,3,4") is None,
         "referência: as contas da carteira")
outras = [n for n, i in imagens.items() if carteira.ler(i) is not None]
conferir(not outras, f"referência: leu uma carteira em {outras}")
# duas respostas no chat: vale a mais nova (a de baixo)
duas = chat_desenhado(REF, CHAT_DONO, [[("Moedas: ", carteira.COR_ROTULO),
                                        ("9.999", carteira.COR_VALOR)]] + CHAT_CARTEIRA)
conferir(carteira.ler(duas) == 1234567.8, f"referência: leu {carteira.ler(duas)} com duas "
         "respostas do /carteira no chat")
print(f"carteira no chat: leu {lido} na imagem de verdade")

# a resposta do /uar tempo: o print de verdade do dono (o chat em 4 x 0,8187), e
# nenhuma outra imagem
real = Image.open(AMOSTRAS / "uar_tempo_chat.png").convert("RGB")
falta = leitor.ler_no_chat(real, reinicio.ROTULO, reinicio.VERDE, reinicio.VERDE,
                           reinicio.ALFABETO, 4 * 0.8187, espacos=True)
desde = leitor.ler_no_chat(real, reinicio.ROTULO, reinicio.AMARELO, reinicio.AMARELO,
                           reinicio.ALFABETO, 4 * 0.8187, espacos=True)
conferir((falta, desde) == ("6h 2min 28s", "1h 25min 49s")
         and reinicio.segundos(falta) == 6 * 3600 + 2 * 60 + 28
         and reinicio.segundos("45s") == 45 and reinicio.segundos("2h") == 7200
         and reinicio.segundos("abc") is None and reinicio.duracao(21748) == "6h 2min",
         f"referência: leu o /uar tempo de verdade como {falta!r} e {desde!r}")
outras = [n for n, i in imagens.items() if reinicio.ler(i) is not None]
conferir(not outras, f"referência: leu um /uar tempo em {outras}")
opcoes.pop("chatScale")

# o seu mouse passando por cima do jogo durante a leitura da dica: lê de novo; sem
# parar de mexer, desiste (em vez de arriscar ler a dica de outro slot)
import itertools  # noqa: E402
atual["imagem"] = imagens[next(n for n in imagens if n.startswith("sts"))]
x_slot, y_slot = vendedor.no_sts(PONTOS_STS[1])
certa = vendedor.dica_em(x_slot, y_slot)
leituras = []
ver_original = vendedor.fundo.ver
def _ver_contando():
    leituras.append(1)
    return ver_original()
vendedor.fundo.ver = _ver_contando
passos = iter([(0, 0, False), (300, 200, True)] + [(300, 200, True)] * 30)
vendedor.fundo.seu_mouse = lambda: next(passos)
conferir(vendedor.dica_em(x_slot, y_slot) == certa and len(leituras) == 2,
         f"o mouse passou uma vez: {len(leituras)} leituras")
contador = itertools.count()
vendedor.fundo.seu_mouse = lambda: (next(contador), 0, True)
leituras.clear()
try:
    vendedor.dica_em(x_slot, y_slot)
    conferir(False, "o mouse sem parar em cima do jogo: devia desistir da leitura")
except vendedor.fundo.Indisponivel as erro:
    conferir(str(erro) == vendedor.fundo.SEU_MOUSE and len(leituras) == 5,
             f"o mouse sem parar: {erro}, {len(leituras)} leituras")
contador = itertools.count()
vendedor.fundo.seu_mouse = lambda: (next(contador), 0, False)  # mexendo em outra janela
leituras.clear()
conferir(vendedor.dica_em(x_slot, y_slot) == certa and len(leituras) == 1,
         f"o mouse em outra janela: {len(leituras)} leituras")
vendedor.fundo.ver = ver_original
vendedor.fundo.seu_mouse = lambda: (0, 0, False)
print("dica com o seu mouse passando pelo jogo: lê de novo; sem parar, desiste; "
      "em outra janela, não atrapalha")

# ---- outra máquina de verdade (14/12/2026) ----

# área 1920x1051, interface 2 e a fonte original do Minecraft: o bot abria o /sts e não
# reconhecia nenhum Magikarp. As imagens são da gravação dela, só com o que interessa (o
# chat e o resto foram apagados)
medidas(1920, 1051, 2)
for nome, slot, ivs in (("outra_maquina_97.png", 5, 97), ("outra_maquina_82.png", 6, 82)):
    atual["imagem"] = imagens[nome]
    conferir(vendedor.tela_sts(imagens[nome]), f"{nome}: não viu o /sts aberto")
    lida = vendedor.dica_em(*vendedor.no_sts((vendedor.X_PARTY[slot], vendedor.Y_PARTY)))
    conferir(lida == {"vazio": False, "magikarp": True, "shiny": False, "ha": False, "ivs": ivs,
                      "preco": 8517} and pode_vender(slot, "Magikarp", lida["ivs"], lida["shiny"],
                                                     ha=lida["ha"]),
             f"{nome}: {lida}")
    print(f"outra máquina, slot {slot}: ivs {lida['ivs']}%, {lida['preco']}")
# com a interface em 2, os espaços vazios da barra de itens, com o chão atrás, ficavam cor
# de palha: 4 deles, bem alinhados, passavam pelos ninhos (só a pasture 1 tem ovo)
ninhos = visao.achar_ninhos(imagens["outra_maquina_mundo.png"])
conferir([n["ovo"] for n in ninhos] == [True, False, False, False]
         and all(abs(n["x"] - x) <= 8 and abs(n["y"] - y) <= 8 for n, (x, y)
                 in zip(ninhos, ((567, 642), (792, 619), (997, 617), (1214, 627)))),
         f"outra máquina: ninhos {ninhos}")
print(f"outra máquina, ninhos em x = {[round(n['x']) for n in ninhos]}, "
      f"ovo na pasture {[i + 1 for i, n in enumerate(ninhos) if n['ovo']]}")
opcoes.clear()

# ---- as telas ----

print("Letras da dica desenhadas em cada escala da interface:")
for fonte in leitor.FONTES:
    for s in (2, 3, 4, 5, 6, 8):
        antes = len(falhas)
        # todos os algarismos, nos IVs e no preço; o último é um que o bot guarda
        # e o HA ("HA: Não" ou "HA: Sim", em verde escuro)
        for ivs, preco, shiny, ha in ((10, 23456, "N", "N"), (23, 17890, "N", "S"),
                                      (45, 10017, "N", "N"), (67, 9999, "N", "N"),
                                      (89, 8517, "N", "S"), (100, 12345, "S", "N")):
            lida = leitor.ler_dica(dica_desenhada(s, dica(ivs, preco, shiny, ha), fonte), s)
            conferir(lida == {"vazio": False, "magikarp": True, "shiny": shiny == "S",
                              "ha": ha == "S", "ivs": ivs, "preco": preco},
                     f"{fonte}, escala {s}: {lida}")
        vazio = [[("Slot vazio", leitor.VERMELHO, False, 0)]]
        lida = leitor.ler_dica(dica_desenhada(s, vazio, fonte), s)
        conferir(lida["vazio"] and not lida["magikarp"], f"{fonte}, escala {s}, vazio: {lida}")
        print(f"  {fonte}, escala {s}: " + ("ok" if len(falhas) == antes else "com falhas"))

# numa fonte que o bot não conhece (aqui, a original com um pixel a mais no "g"), ele não
# reconhece o Magikarp, e não o vende
leitor.FONTES["outra"] = leitor.FONTES["ascii_original.png"].copy()
leitor.FONTES["outra"].putpixel((ord("g") % 16 * 8, ord("g") // 16 * 8 + 1), (255, 255, 255, 255))
desconhecida = dica_desenhada(4, dica(88, 10017), "outra")
del leitor.FONTES["outra"]
lida = leitor.ler_dica(desconhecida, 4)
conferir(not lida["magikarp"] and lida["ivs"] is None, f"numa fonte desconhecida: {lida}")

for largura, altura, escolhida, nome in TELAS:
    inicio = time.perf_counter()
    t = medidas(largura, altura, escolhida)
    print(f"\n{nome}: área {largura}x{altura}, interface {t.escala}, "
          f"mundo {t.mundo:.2f}x o da referência")
    conferir(t.problema() is None, f"{nome}: o bot recusou a tela ({t.problema()})")
    antes = len(falhas)

    # posições: a mesma casa do /sts e o mesmo ponto do /pc que na referência
    atual["imagem"] = Image.new("RGB", (largura, altura))
    for ponto in PONTOS_STS + [vendedor.CONFIRMAR, vendedor.PARADO]:
        nova = vendedor.no_sts(ponto)
        conferir(casa_do_sts(REF, *ponto) == casa_do_sts(t, *nova) is not None,
                 f"{nome}: o ponto {ponto} do /sts foi para {nova}, fora da casa dele")
    for ponto in vendedor.BARRAS_VERDES:
        nova = t.no_menu(*ponto, tela.STS)
        a, b = no_menu_relativo(REF, *ponto, tela.STS), no_menu_relativo(t, *nova, tela.STS)
        conferir(all(-1 / t.escala < n - r <= 1e-9 for r, n in zip(a, b)),
                 f"{nome}: a barra verde {ponto} foi para {nova}")
    for ponto in pc.CAIXA + list(pc.TIME.values()) + [pc.SETA_ESQUERDA]:
        nova = pc.no_pc(ponto, atual["imagem"])
        a, b = no_menu_relativo(REF, *ponto, tela.PC), no_menu_relativo(t, *nova, tela.PC)
        conferir(all(-1 / t.escala < n - r <= 1e-9 for r, n in zip(a, b)),
                 f"{nome}: o ponto {ponto} do /pc foi para {nova}")
    x, y = pc._longe(t)
    esquerda, topo = ((g - m) // 2 for g, m in zip(t.gui, tela.PC))
    dentro = (esquerda <= x / t.escala < esquerda + tela.PC[0]
              and topo <= y / t.escala < topo + tela.PC[1])
    conferir(0 <= x < largura and 0 <= y < altura and not dentro,
             f"{nome}: o ponto de descanso do /pc ({x}, {y}) caiu no PC ou fora da tela")

    # menus redesenhados: o bot tem de ler o mesmo que na referência
    for arquivo, esperado in ref_sts.items():
        lido = ler_sts(menu_em(imagens[arquivo], t, tela.STS))
        esperado = dict(esperado, dicas=["vira" if n == "vira" else r for r, n
                                         in zip(esperado["dicas"], lido["dicas"])])
        conferir(lido == esperado, f"{nome}, {arquivo}: leu {lido}, na referência {esperado}")
    for arquivo, esperado in ref_pc.items():
        lido = ler_pc(menu_em(imagens[arquivo], t, tela.PC))
        conferir(lido == esperado, f"{nome}, {arquivo}: leu {lido}, na referência {esperado}")

    # o chat: a mensagem do /sts desativado em cada tamanho do texto do chat
    for cs in TAMANHOS_DO_CHAT:
        opcoes["chatScale"] = str(cs)
        if t.escala * cs < vendedor.MENOR_LETRA:
            # o bot avisa ao ligar que não lê um chat assim
            conferir(vendedor.aviso_do_chat(t.escala) is not None,
                     f"{nome}, chat em {cs:.0%}: devia avisar que o texto está pequeno")
            print(f"  chat em {cs:.0%} sem teste: letras de {t.escala * cs:.1f} pixel "
                  "(o bot avisa ao ligar)")
            continue
        conferir(vendedor.aviso_do_chat(t.escala) is None,
                 f"{nome}, chat em {cs:.0%}: avisou sem motivo ({vendedor.aviso_do_chat(t.escala)})")
        for fonte in leitor.FONTES:
            conferir(vendedor.sts_desativado(chat_desenhado(t, cs, CHAT_DESATIVADO, fonte=fonte)),
                     f"{nome}, chat em {cs:.0%}, {fonte}: não viu o /sts desativado")
            conferir(not vendedor.sts_desativado(chat_desenhado(t, cs, CHAT_OUTRO, fonte=fonte)),
                     f"{nome}, chat em {cs:.0%}, {fonte}: viu o /sts desativado numa mensagem "
                     "do /pc")
            lida = carteira.ler(chat_desenhado(t, cs, CHAT_CARTEIRA, (255, 255, 255), fonte))
            conferir(lida == carteira.numero(CARTEIRA_VALOR),
                     f"{nome}, chat em {cs:.0%}, {fonte}: leu a carteira como {lida}")
            lida = reinicio.ler(chat_desenhado(t, cs, CHAT_UAR, (255, 255, 255), fonte))
            conferir(lida == (21748, 5149),
                     f"{nome}, chat em {cs:.0%}, {fonte}: leu o /uar tempo como {lida}")
    opcoes.pop("chatScale", None)

    # mundo (a escala da interface não muda o mundo: só com a automática)
    mapa = None if escolhida else mapa_do_mundo(t)
    if not escolhida and mapa is None:
        print("  mundo sem teste: esta tela é mais larga que a de referência e mostra "
              "dos lados o que as imagens não têm")
    for arquivo, esperados in ref_mundo.items() if mapa else ():
        k = t.mundo
        (rx, ry), (nx, ny) = MIRA_REF, mira(t)
        onde = [((n["x"] - rx) * k + nx, (n["y"] - ry) * k + ny) for n in esperados]
        if not all(120 * k < x < largura - 120 * k for x, _ in onde):
            print(f"  {arquivo}: as 4 pastures não cabem nesta tela "
                  "(o personagem teria de ficar mais longe delas)")
            continue
        achados = visao.achar_ninhos(_amostrar(imagens[arquivo], *mapa))
        # o ninho embaixo da mira: a cruz corta a palha dele e o bot ignora a área
        # da mira, que cobre o ovo; a contagem de ovo dele fica no limite já na
        # referência e muda com qualquer pixel. Dele, só a posição, com mais folga.
        embaixo = [abs(n["x"] - rx) < 48 and abs(n["y"] - ry) < 48 for n in esperados]
        conferir(len(achados) == 4 and
                 all(e or a["ovo"] == r["ovo"] for a, r, e in zip(achados, esperados, embaixo)) and
                 all(abs(a["x"] - x) <= (24 if e else 8) * k and
                     abs(a["y"] - y) <= (24 if e else 8) * k
                     for a, (x, y), e in zip(achados, onde, embaixo)),
                 f"{nome}, {arquivo}: ninhos {achados}, esperados em {onde}")
    for arquivo in SPAWN if mapa else ():
        achados = visao.achar_ninhos(_amostrar(imagens[arquivo], *mapa))
        conferir(not achados, f"{nome}, {arquivo}: viu ninhos no spawn {achados}")

    # as mensagens laranja e amarelas do servidor, com o chat cheio: não são ninhos
    if t.escala * CHAT_DONO >= vendedor.MENOR_LETRA:
        for fonte in leitor.FONTES:
            for quantas in (1, len(CHAT_DO_REINICIO)):
                achados = visao.achar_ninhos(chat_desenhado(t, CHAT_DONO,
                                                            CHAT_DO_REINICIO[-quantas:],
                                                            fonte=fonte))
                conferir(not achados, f"{nome}, chat laranja com {quantas} linha(s), {fonte}: "
                         f"viu ninhos {achados}")
    print(f"  {'ok' if len(falhas) == antes else 'com falhas'} "
          f"({time.perf_counter() - inicio:.0f} s)")

print()
for largura, altura, escolhida, aviso in RECUSADAS:
    problema = medidas(largura, altura, escolhida).problema()
    conferir(problema is not None and problema.startswith(aviso),
             f"{largura}x{altura}: o aviso foi {problema!r}")
    print(f"área {largura}x{altura}: o bot avisa \"{problema}\"")

print("\nTUDO CERTO" if not falhas else f"\n{len(falhas)} FALHA(S)")
sys.exit(1 if falhas else 0)
