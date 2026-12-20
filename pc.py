"""Traz Magikarps das Box 1, 2 e 3 do PC para os slots vazios do time.

O bot só mexe nas caixas chamadas "Box 1", "Box 2" e "Box 3" (as três primeiras do
PC, com os nomes de fábrica; com o jogo em português, "Pasta 1", "Pasta 2" e "Pasta 3"):
pega da Box 1 e passa para a 2 e a 3 quando a anterior acaba. Ao abrir o PC, ele lê o título da caixa e passa pelas setas até achar a que
quer, no máximo 53 vezes; sem achar, nada muda de lugar e o bot para, avisando que a
configuração das boxes está incorreta. Na primeira vez em cada ligada, confere que as
três existem. O PC abre na caixa em que ficou da última vez: se for uma de outro nome
(uma das suas), o bot tenta primeiro a seta da direita, porque o PC dá a volta e a
última caixa fica logo antes da Box 1.

O PC abre pelo /pc (que pode precisar de VIP no servidor) ou, quando ele não
funciona, pelo bloco de PC ao lado das pastures: o coletor.py anda até ele e clica
com o botão direito, que abre a mesma tela.

Shift + clique esquerdo num Pokémon da caixa manda ele para um slot vazio do
time. Shiny fica na caixa (o ícone dele é dourado). O PC não mostra os IVs: um
Magikarp 100% que vier para o time fica nele, porque o /sts não o vende (a não ser com
a opção do painel de vender também os 100%).

As posições foram medidas na tela de referência (área do jogo 1920x1009,
interface 4) e tela.py as converte para a tela atual.

Os textos do PC ("Party", "Box 1", "Release") mudam com o idioma do jogo. O bot conhece
o inglês (ref_*.png, tirados do jogo) e o português (ref_*_pt.png: "Equipe", "Pasta 1",
"Soltar", desenhados com a fonte do PC, a Unifont em negrito, do mesmo jeito que o
Cobblemon: o mesmo desenho dá os ref_*.png em inglês pixel a pixel).
"""

import math
import time
from functools import lru_cache

from PIL import Image

import fundo
import lugares
import tela

# centros dos 30 espaços da caixa (6 colunas x 5 linhas), em ordem
CAIXA = [(678 + 108 * c, 298 + 108 * r) for r in range(5) for c in range(6)]
# slots do time no painel da direita; o 1 é o Litwick e nunca é mexido
TIME = {1: (1421, 288), 2: (1545, 319), 3: (1421, 410),
        4: (1545, 441), 5: (1421, 533), 6: (1545, 565)}
SETA_ESQUERDA = (742, 174)  # vai para a caixa anterior
SETA_DIREITA = (1156, 174)  # vai para a próxima caixa
CAIXAS = (1, 2, 3)  # as únicas em que o bot mexe: "Box 1", "Box 2" e "Box 3"
MAX_PASSADAS = 53   # quantas vezes, no máximo, passa de caixa procurando uma delas
# numa caixa de outro nome, quantas vezes tenta primeiro a seta da direita (o PC dá a
# volta: a última caixa fica logo antes da Box 1)
SONDAR = 3
# logo depois da venda, o time no PC pode demorar uns segundos a mostrar vazio o slot
# vendido: o bot espera até isso
ESPERAR_VAGA = 6
CONFIGURACAO = ("a configuração das boxes está incorreta: não achei a caixa \"Box {n}\" no PC "
                "(passei de caixa {p} vezes). Confira se o seu PC tem as caixas \"Box 1\", "
                "\"Box 2\" e \"Box 3\" (com o jogo em português, \"Pasta 1\", \"Pasta 2\" "
                "e \"Pasta 3\"), com esses nomes, e ligue o bot de novo")
LONGE = (1900, 600)  # fora do PC, para o cursor não ficar em cima de nada

# textos brancos do PC (outra fonte): região e imagem de referência
TEXTOS = {
    "party": (1406, 146, 1492, 174),     # título do painel do time
    "box1": (898, 162, 988, 186),        # o título da caixa: "Box 1"
    "box2": (898, 162, 988, 186),        # "Box 2"
    "box3": (898, 162, 988, 186),        # "Box 3"
    "magikarp": (306, 144, 446, 174),    # nome no painel da esquerda
    "release": (1430, 716, 1552, 742),   # botão que aparece ao segurar um Pokémon
}
BRANCO = (252, 252, 252)
# os idiomas do jogo que o bot conhece: o sufixo dos ref_*.png (o "Magikarp" é igual nos dois)
IDIOMAS = ("", "_pt")
# em outro idioma o texto tem outra largura: o bot não sabe se o PC o alinha pela
# esquerda, pelo centro ou pela direita, e confere os três, com até este tanto de
# pixels da tela de referência para cada lado
FOLGA_IDIOMA = 2
_ultimo = {}  # texto -> a posição em que ele bateu da última vez (o idioma do jogo)


def _medidas(imagem=None):
    """As medidas da tela atual (a da imagem, se houver uma)."""
    return tela.medidas(*(imagem.size if imagem is not None else fundo.tamanho()))


def no_pc(ponto, imagem=None):
    """Um ponto do PC, medido na tela de referência, na tela atual."""
    return _medidas(imagem).no_menu(*ponto, tela.PC)


def _longe(t):
    """Fora do PC: perto da borda direita da tela, na altura de LONGE; numa tela
    estreita, em que o PC chegue até lá, na faixa acima dele."""
    margem = (tela.REF_LARGURA - LONGE[0]) // tela.REF_ESCALA
    x = t.gui[0] - margem
    esquerda, topo = ((g - m) // 2 for g, m in zip(t.gui, tela.PC))
    if x < esquerda + tela.PC[0]:
        return x * t.escala, topo // 2 * t.escala
    return x * t.escala, t.no_menu(*LONGE, tela.PC)[1]


@lru_cache(maxsize=16)
def _referencia(nome):
    """A imagem de referência do texto, como linhas de True/False."""
    imagem = Image.open(lugares.RECURSOS / f"ref_{nome}.png")
    pixels = imagem.load()
    return [[bool(pixels[x, y]) for x in range(imagem.width)] for y in range(imagem.height)]


def _tinta(referencia):
    """(primeira coluna com pixel branco, quantas colunas até a última)."""
    colunas = [x for x in range(len(referencia[0])) if any(linha[x] for linha in referencia)]
    return colunas[0], colunas[-1] - colunas[0] + 1


@lru_cache(maxsize=None)
def _posicoes(nome):
    """Onde procurar o texto `nome`, na tela de referência: [(arquivo, x, y)].

    Primeiro o inglês, no lugar medido; depois os outros idiomas, alinhados com ele
    pela esquerda, pelo centro e pela direita."""
    x0, y0 = TEXTOS[nome][:2]
    posicoes = [(nome, x0, y0)]
    esquerda, largura = _tinta(_referencia(nome))
    for sufixo in IDIOMAS[1:]:
        arquivo = nome + sufixo
        if not (lugares.RECURSOS / f"ref_{arquivo}.png").exists():
            continue
        esquerda_outro, largura_outro = _tinta(_referencia(arquivo))
        base = x0 + esquerda - esquerda_outro
        for alinhado in (base, base + (largura - largura_outro) // 2,
                         base + largura - largura_outro):
            for folga in range(-FOLGA_IDIOMA, FOLGA_IDIOMA + 1):
                if (arquivo, alinhado + folga, y0) not in posicoes:
                    posicoes.append((arquivo, alinhado + folga, y0))
    return posicoes


@lru_cache(maxsize=512)
def _modelo(arquivo, x0, y0, escala, dx, dy):
    """Onde e como o texto do ref_`arquivo`.png, com o canto em (x0, y0) na tela de
    referência, aparece na tela: (x, y, linhas).

    Cada pixel das linhas é True (branco), False (não) ou None: pixel que cai bem
    na divisa entre dois pixels da fonte, que pode sair de qualquer jeito e não
    conta.
    """
    referencia = _referencia(arquivo)
    x1 = x0 + len(referencia[0])
    y1 = y0 + len(referencia)
    if escala == tela.REF_ESCALA and dx == dy == 0:
        return x0, y0, referencia  # a tela de referência: a imagem como foi medida
    # cada pixel da fonte do PC tem meio pixel de interface (2x2 na referência)
    fonte = [linha[::2] for linha in referencia[::2]]
    gx = x0 / tela.REF_ESCALA + dx  # canto da região, em pixels de interface
    gy = y0 / tela.REF_ESCALA + dy
    nx0, ny0 = math.floor(gx * escala), math.floor(gy * escala)
    nx1 = math.ceil((x1 / tela.REF_ESCALA + dx) * escala)
    ny1 = math.ceil((y1 / tela.REF_ESCALA + dy) * escala)

    def celula(pixel, inicio, quantas):
        """Em que pixel da fonte cai o centro deste pixel da tela (None: na divisa)."""
        posicao = ((pixel + 0.5) / escala - inicio) * 2
        if abs(posicao - round(posicao)) < 1e-6 or not 0 <= posicao < quantas:
            return None
        return math.floor(posicao)

    linhas = []
    for y in range(ny0, ny1):
        i = celula(y, gy, len(fonte))
        linhas.append([None if i is None or (j := celula(x, gx, len(fonte[0]))) is None
                       else fonte[i][j] for x in range(nx0, nx1)])
    return nx0, ny0, linhas


def _texto(imagem, nome):
    """True se o texto de referência está no lugar dele (até 2% de diferença), em
    algum dos idiomas que o bot conhece."""
    t = tela.medidas(*imagem.size)
    desvio = t.desvio(tela.PC)
    posicoes = _posicoes(nome)
    if nome in _ultimo:
        posicoes = [_ultimo[nome]] + [p for p in posicoes if p != _ultimo[nome]]
    for posicao in posicoes:
        if _bate(imagem, _modelo(*posicao, t.escala, *desvio)):
            _ultimo[nome] = posicao
            return True
    return False


def _bate(imagem, onde):
    x0, y0, modelo = onde
    pixels = imagem.crop((x0, y0, x0 + len(modelo[0]), y0 + len(modelo))).load()
    diferentes = esperados = 0
    for y, linha in enumerate(modelo):
        for x, esperado in enumerate(linha):
            if esperado is None:
                continue
            esperados += esperado
            diferentes += (pixels[x, y] == BRANCO) != esperado
    return esperados > 0 and diferentes <= 0.02 * esperados


def _icone(imagem, x, y):
    """(vermelho, dourado): pixels do ícone de Magikarp num espaço da caixa."""
    px = imagem.load()
    t = tela.medidas(*imagem.size)
    vermelho = dourado = 0
    for dy in range(-25, 35, 2):
        for dx in range(-40, 40, 2):
            r, g, b = px[x + t.pixels(dx), y + t.pixels(dy)][:3]
            if r > 150 and g < 110 and b < 100:
                vermelho += 1
            elif r > 170 and g > 140 and b < 100:
                dourado += 1
    return vermelho, dourado


def ocupado(imagem, indice):
    return sum(_icone(imagem, *no_pc(CAIXA[indice], imagem))) > 40


def shiny(imagem, indice):
    """O Magikarp shiny é dourado em vez de vermelho."""
    vermelho, dourado = _icone(imagem, *no_pc(CAIXA[indice], imagem))
    return dourado > vermelho


def vagas_no_time(imagem):
    """Slots vazios do time (2 a 6): só fundo cinza, sem ícone nem texto."""
    px = imagem.load()
    t = tela.medidas(*imagem.size)
    vagas = []
    for slot in range(2, 7):
        x, y = t.no_menu(*TIME[slot], tela.PC)
        marcas = 0
        for dx in range(-35, 35, 3):
            for dy in range(-15, 35, 3):
                p = px[x + t.pixels(dx), y + t.pixels(dy)][:3]
                if max(p) - min(p) > 40 or sum(p) > 450:
                    marcas += 1
        if marcas < 10:
            vagas.append(slot)
    return vagas


def _ver():
    fundo.mover(*_longe(_medidas()))
    time.sleep(0.4)
    return fundo.ver().convert("RGB")


def aberto(imagem):
    """True se o PC está aberto na imagem (o título do painel do time aparece)."""
    return _texto(imagem, "party")


def esperar_abrir(segundos=4):
    """Espera o PC abrir. Devolve a imagem com ele aberto, ou None se não abriu."""
    fim = time.time() + segundos
    time.sleep(1.2)
    while True:
        imagem = _ver()
        if aberto(imagem):
            return imagem
        if time.time() >= fim:
            return None
        time.sleep(0.3)


def abrir_pelo_comando():
    """Abre o PC pelo /pc. Devolve a imagem com ele aberto, ou None se não abriu."""
    fundo.tecla("t")
    time.sleep(0.6)
    fundo.escrever("/pc")
    time.sleep(0.3)
    fundo.tecla("enter")
    return esperar_abrir()


def caixa_atual(imagem):
    """1, 2 ou 3 se o título da caixa for "Box 1", "Box 2" ou "Box 3"; None se for outro."""
    return next((n for n in CAIXAS if _texto(imagem, f"box{n}")), None)


# a faixa do título, entre as setas: cabe um nome comprido ("Diversos", "Box 37")
FAIXA_DO_TITULO = (790, 160, 1110, 190)


def _titulo(imagem):
    """Os pixels brancos do título da caixa ("Box 1", "breed"...), para ver se ele mudou."""
    x0, y0, x1, y1 = FAIXA_DO_TITULO
    (a, b), (c, d) = no_pc((x0, y0), imagem), no_pc((x1, y1), imagem)
    return imagem.crop((a, b, c, d)).point(lambda v: 255 if v >= 250 else 0).tobytes()


def ir_para(alvo, imagem):
    """Passa de caixa pelas setas até a "Box {alvo}" e devolve a imagem com ela aberta
    (None se o PC fechou no caminho).

    Sabendo em que caixa está (Box 1, 2 ou 3), vai direto para o lado da que quer. O PC
    pode abrir numa caixa de outro nome, a última que você usou: dela, tenta primeiro
    SONDAR vezes a seta da direita (o PC dá a volta, e a última caixa fica logo antes
    da Box 1) e, sem chegar a uma das três, vai para a esquerda (a Box 1 é a primeira
    do PC). Se passar do ponto (as caixas fora de ordem) ou se a seta parar de mudar a
    caixa (a ponta de um PC que não dá a volta), passa a varrer: segue num sentido só,
    voltando pelo outro na ponta. Sem achar a caixa em MAX_PASSADAS passadas, para o
    bot (Parada).
    """
    seta, sem_mudar, varrendo = None, 0, False
    sondando = caixa_atual(imagem) is None
    for passadas in range(MAX_PASSADAS + 1):
        atual = caixa_atual(imagem)
        if atual == alvo:
            return imagem
        if passadas == MAX_PASSADAS:
            break
        if sondando and (atual is not None or passadas >= SONDAR):
            sondando, seta = False, None  # daqui, o caminho de sempre
        if sondando:
            seta = SETA_DIREITA
        elif not varrendo and atual is not None:
            sentido = SETA_ESQUERDA if atual > alvo else SETA_DIREITA
            if seta is not None and sentido != seta:
                varrendo = True  # passou do ponto: as caixas não estão em ordem
            else:
                seta = sentido
        elif seta is None:
            seta = SETA_ESQUERDA
        antes = _titulo(imagem)
        fundo.clicar_esquerdo(*no_pc(seta))
        time.sleep(0.5)
        imagem = _ver()
        if not aberto(imagem):
            print("  o PC fechou enquanto eu passava de caixa")
            return None
        sem_mudar = sem_mudar + 1 if _titulo(imagem) == antes else 0
        if sem_mudar >= 2:
            # a ponta do PC: volta varrendo pelo outro lado
            seta = SETA_DIREITA if seta == SETA_ESQUERDA else SETA_ESQUERDA
            sem_mudar, varrendo, sondando = 0, True, False
    print(f"  não achei a Box {alvo} em {MAX_PASSADAS} passadas de caixa")
    raise fundo.Parada(CONFIGURACAO.format(n=alvo, p=MAX_PASSADAS))


def _fechar():
    """Fecha o PC e confere que voltou ao jogo; se você abriu o Minecraft, não mexe nele."""
    if fundo.motivo_para_esperar():
        return
    fundo.tecla("esc")
    time.sleep(0.8)
    fundo.limpar_tela()


def _esperar_vaga(esperadas):
    """Espera o time no PC mostrar vazios os slots `esperadas` (os que o /sts acabou de
    ver vazios ou de vender). Logo depois da venda, o time no PC pode demorar uns
    segundos a mudar; se não mudar em ESPERAR_VAGA segundos, segue assim mesmo."""
    fim = time.time() + ESPERAR_VAGA
    while True:
        vistas = vagas_no_time(_ver())
        if set(esperadas) <= set(vistas) or len(vistas) >= len(esperadas):
            return
        if time.time() >= fim:
            slots = ", ".join(str(s) for s in sorted(set(esperadas) - set(vistas)))
            print(f"  o time no PC ainda mostra ocupado o slot {slots} (o servidor demorou a "
                  f"atualizar o time): tento de novo depois da próxima venda")
            return
        time.sleep(0.5)


def reabastecer(abrir, conferir=False, vagas=()):
    """Preenche os slots vazios do time com Magikarps das Box 1, 2 e 3, nessa ordem (a
    2 e a 3 só quando a anterior acaba).

    `abrir()` abre o PC e devolve a imagem com ele aberto (None se não conseguiu). Com
    `conferir`, antes de mexer em qualquer Pokémon, passa pelas três caixas para ver se
    existem. `vagas`: os slots que o /sts acabou de ver vazios ou de vender; o bot
    espera o time no PC mostrá-los vazios. Devolve quantos Magikarps trouxe, ou None se
    o PC não abriu.
    """
    if not fundo.limpar_tela():
        return None
    imagem = abrir()
    if imagem is None:
        return None
    trazidos = 0
    try:
        if conferir:
            for caixa in CAIXAS:
                imagem = ir_para(caixa, imagem)
                if imagem is None:
                    return trazidos
            print("  conferi as caixas: Box 1, Box 2 e Box 3 estão no PC")
        if vagas:
            _esperar_vaga(vagas)
        for caixa in CAIXAS:
            if caixa > 1:
                imagem = _ver()
                if not vagas_no_time(imagem):
                    break
            imagem = ir_para(caixa, imagem)
            if imagem is None:
                break
            quantos, certo = _trazer()
            trazidos += quantos
            if not certo:
                break
    except fundo.Parada:
        try:
            _fechar()
        except (fundo.Indisponivel, fundo.Parada):
            pass
        raise
    _fechar()
    return trazidos


def _trazer():
    imagem = _ver()
    vagas = vagas_no_time(imagem)
    if not vagas:
        return 0, True
    trazidos = 0
    for indice in range(len(CAIXA)):
        if not vagas:
            break
        if not ocupado(imagem, indice):
            continue
        if shiny(imagem, indice):
            continue  # shiny nunca vai para o time
        x, y = no_pc(CAIXA[indice], imagem)
        fundo.mover(x - 2, y)
        time.sleep(0.05)
        fundo.mover(x, y)
        time.sleep(0.5)
        if not _texto(fundo.ver().convert("RGB"), "magikarp"):
            continue  # outro Pokémon: fica na caixa
        fundo.apertar("shift")
        time.sleep(0.15)
        fundo.clicar_esquerdo(x, y)
        time.sleep(0.15)
        fundo.soltar("shift")
        time.sleep(1.0)
        imagem = _ver()
        if _texto(imagem, "release"):
            # o Pokémon ficou "segurado" no cursor: devolve para o mesmo espaço
            fundo.clicar_esquerdo(x, y)
            time.sleep(0.8)
            print("  o Magikarp não foi para o time; devolvido à caixa")
            return trazidos, False
        if ocupado(imagem, indice):
            print("  o shift+clique não moveu o Magikarp")
            return trazidos, False
        trazidos += 1
        vagas = vagas_no_time(imagem)
    return trazidos, True
