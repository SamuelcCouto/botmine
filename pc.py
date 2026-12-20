"""Traz Magikarps das caixas ativas do PC para os slots vazios do time e guarda na
caixa de guardar os Magikarps que ficam (100%, shiny, HA).

O PC tem 50 caixas, "Box 1" a "Box 50" de fábrica ("Pasta 1" a "Pasta 50" com o jogo em
português). No painel (Configurações > Nomear boxes), cada jogador diz o nome de cada
uma no jogo dele (vazio: o de fábrica), de quais o bot pega os Magikarps para vender
(as ativas; de começo, as Box 1 a 3) e em qual guarda os que ficam (de começo, nenhuma):
veja Caixas. O bot pega da primeira ativa e passa para a seguinte quando ela acaba.

O bot reconhece a caixa pelo título: desenha cada nome com a fonte do PC (a Unifont em
negrito, unifont_latin.txt) e compara com a tela. Ao abrir o PC, passa pelas setas até
achar a que quer, no máximo 53 vezes (o PC dá a volta: depois da Box 50 vem a Box 1);
sem achar, nada muda de lugar e o bot para, avisando que a configuração das boxes está
incorreta. Na primeira vez em cada ligada, confere que as caixas existem.

O PC abre pelo /pc (que pode precisar de VIP no servidor) ou, quando ele não
funciona, pelo bloco de PC ao lado das pastures: o coletor.py anda até ele e clica
com o botão direito, que abre a mesma tela.

Para trazer um Pokémon da caixa para o time, o bot clica nele (ele fica "segurado" no
cursor) e num slot vazio do time. Até a v5.3 era shift + clique, mas com o Minecraft em
foco (você jogando) o jogo solta sozinho o shift falso, porque o shift de verdade não
está apertado (a GLFW confere o teclado de verdade a cada quadro), e o shift+clique
virava um clique comum. Shiny fica na caixa (o ícone dele é dourado). O PC não mostra os IVs nem o HA: um
Magikarp 100% ou HA que vier para o time fica nele, porque o /sts não o vende (a não ser
os 100%, com a opção do painel de vender também os 100%). Com o time cheio deles, o bot
os leva para a caixa de guardar: clica no Pokémon do time (ele fica "segurado" no
cursor) e num espaço vazio da caixa.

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

from PIL import Image, ImageChops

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
N_CAIXAS = 50       # as caixas do PC no servidor
MAX_PASSADAS = 53   # quantas vezes, no máximo, passa de caixa procurando uma delas
# logo depois da venda, o time no PC pode demorar uns segundos a mostrar vazio o slot
# vendido: o bot espera até isso
ESPERAR_VAGA = 6
CONFIGURACAO = ("a configuração das boxes está incorreta: não achei a caixa {nome} no PC "
                "(passei de caixa {p} vezes). Confira em Configurações > Nomear boxes se o "
                "nome está igual ao do jogo (vazio: o de fábrica, \"Box {n}\" ou, com o jogo "
                "em português, \"Pasta {n}\") e ligue o bot de novo")
LONGE = (1900, 600)  # fora do PC, para o cursor não ficar em cima de nada

# textos brancos do PC (outra fonte): região e imagem de referência
TEXTOS = {
    "party": (1406, 146, 1492, 174),     # título do painel do time
    "box1": (898, 162, 988, 186),        # o título da caixa: "Box 1" (só nos testes; o
    "box2": (898, 162, 988, 186),        # bot desenha o título com unifont_latin.txt)
    "box3": (898, 162, 988, 186),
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

# o título da caixa desenhado como os ref_*.png: 2 pixels de margem à esquerda e à
# direita e 26 de altura: a letra (32 pixels de altura: 16 da fonte) começa 6 pixels
# acima (as 3 primeiras linhas da fonte nunca têm tinta). Conferido com o título
# "Magikarp 100" de um print do dono: igual pixel a pixel
MARGEM_TITULO, TOPO_TITULO, ALTURA_TITULO = 2, -6, 26
Y_TITULO = 162  # o topo do título, na tela de referência


class Caixas:
    """As caixas do PC que o bot usa, como escolhidas no painel.

    nomes: {número: o nome da caixa no jogo}; sem nome, o de fábrica ("Box 7" ou, com o
    jogo em português, "Pasta 7"). ativas: de onde o bot pega os Magikarps para vender,
    nessa ordem. guardar: a caixa em que guarda os Magikarps que ficam (100%, shiny, HA),
    ou None; ela nunca é ativa (o bot traria de volta o que guardou).
    """

    def __init__(self, nomes=None, ativas=(1, 2, 3), guardar=None):
        self.nomes = {int(n): str(s).strip() for n, s in (nomes or {}).items()
                      if str(s).strip() and 1 <= int(n) <= N_CAIXAS}
        self.guardar = int(guardar) if guardar and 1 <= int(guardar) <= N_CAIXAS else None
        self.ativas = sorted({int(n) for n in ativas if 1 <= int(n) <= N_CAIXAS}
                             - {self.guardar})

    def textos(self, n):
        """Os títulos que a caixa `n` pode ter no jogo."""
        nome = self.nomes.get(n)
        return (nome,) if nome else (f"Box {n}", f"Pasta {n}")

    def nome(self, n):
        return f"\"{self.nomes[n]}\"" if n in self.nomes else f"Box {n}"

    def descricao(self):
        """As ativas, para o registro: "Box 1, Box 2 e Box 3"."""
        nomes = [self.nome(n) for n in self.ativas]
        if not nomes:
            return "nenhuma caixa"
        return nomes[0] if len(nomes) == 1 else ", ".join(nomes[:-1]) + " e " + nomes[-1]

    def todas(self):
        """As caixas que o bot usa: as ativas e a de guardar."""
        return self.ativas + ([self.guardar] if self.guardar else [])

    def __eq__(self, outra):
        return isinstance(outra, Caixas) and (self.nomes, self.ativas, self.guardar) == (
            outra.nomes, outra.ativas, outra.guardar)


PADRAO = Caixas()


@lru_cache(maxsize=None)
def _glifos():
    """{código da letra: os 16 pixels de altura, em hexadecimal} (o formato .hex da
    Unifont)."""
    glifos = {}
    for linha in (lugares.RECURSOS / "unifont_latin.txt").read_text(encoding="utf-8").splitlines():
        if linha and not linha.startswith("#"):
            codigo, dados = linha.split(":")
            glifos[int(codigo, 16)] = dados
    return glifos


def letras_desconhecidas(texto):
    """As letras do texto que o bot não sabe desenhar (fora do latim)."""
    return sorted({letra for letra in texto if ord(letra) not in _glifos()})


@lru_cache(maxsize=256)
def _desenho_do_titulo(texto):
    """O título de caixa `texto` como o PC o desenha na tela de referência, no formato
    dos ref_*.png (linhas de True/False); None se tiver letra que o bot não conhece.

    Cada letra fica recortada nas colunas que usa (largura w), desenhada duas vezes, a
    segunda 1 pixel de fonte à direita (o negrito), e avança 2*(w//2) + 3 pixels de
    fonte; o espaço avança 10. Cada pixel da fonte vale 2x2 na tela de referência."""
    pontos, pena = set(), 0
    for letra in texto:
        dados = _glifos().get(ord(letra))
        if dados is None:
            return None
        largura = len(dados) // 4  # 8 ou 16 colunas
        passo = largura // 4
        linhas = [int(dados[r * passo:(r + 1) * passo], 16) for r in range(16)]
        colunas = [x for x in range(largura)
                   if any(bits >> (largura - 1 - x) & 1 for bits in linhas)]
        if not colunas:
            pena += 10
            continue
        a, b = colunas[0], colunas[-1]
        for y, bits in enumerate(linhas):
            for x in range(a, b + 1):
                if bits >> (largura - 1 - x) & 1:
                    pontos |= {(pena + x - a, y), (pena + x - a + 1, y)}
        pena += 2 * ((b - a + 1) // 2) + 3
    if not pontos:
        return None
    largura = 2 * (max(x for x, _ in pontos) + 1) + 2 * MARGEM_TITULO
    desenho = [[False] * largura for _ in range(ALTURA_TITULO)]
    for x, y in pontos:
        for j in (0, 1):
            linha = 2 * y + j + TOPO_TITULO
            if 0 <= linha < ALTURA_TITULO:
                desenho[linha][MARGEM_TITULO + 2 * x] = True
                desenho[linha][MARGEM_TITULO + 2 * x + 1] = True
    return desenho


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


@lru_cache(maxsize=64)
def _referencia(nome):
    """A imagem de referência do texto, como linhas de True/False. "titulo:Box 4": o
    título de caixa desenhado (_desenho_do_titulo)."""
    if nome.startswith("titulo:"):
        return _desenho_do_titulo(nome[len("titulo:"):])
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


# quantos Magikarps cada caixa de pegar tinha da última vez que o bot a viu ({caixa:
# quantos}): o painel mostra a soma e até quando eles dão para vender
estoque = {}


def contar(imagem):
    """Quantos Magikarps a caixa aberta tem para trazer: os espaços com o ícone vermelho
    (os shiny, dourados, ficam na caixa). Uma conta aproximada: outro Pokémon vermelho
    também conta."""
    return sum(1 for i in range(len(CAIXA)) if ocupado(imagem, i) and not shiny(imagem, i))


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


# a faixa do título, entre as setas: cabe um nome comprido ("Diversos", "Box 37")
FAIXA_DO_TITULO = (790, 160, 1110, 190)
_ultima_caixa = {}  # o título -> a posição em que bateu da última vez


def _tinta_do_titulo(imagem):
    """(esquerda, largura) dos pixels brancos do título da caixa, em pixels da tela de
    referência; None sem título."""
    x0, y0, x1, y1 = FAIXA_DO_TITULO
    (a, b), (c, d) = no_pc((x0, y0), imagem), no_pc((x1, y1), imagem)
    canais = imagem.crop((a, b, c, d)).convert("RGB").split()
    branco = canais[0].point(lambda v: 255 if abs(v - BRANCO[0]) <= 2 else 0)
    for canal, valor in zip(canais[1:], BRANCO[1:]):
        branco = ImageChops.darker(branco, canal.point(
            lambda v, valor=valor: 255 if abs(v - valor) <= 2 else 0))
    caixa = branco.getbbox()
    if caixa is None:
        return None
    t = tela.medidas(*imagem.size)
    dx = t.desvio(tela.PC)[0]
    esquerda = ((a + caixa[0]) / t.escala - dx) * tela.REF_ESCALA
    return esquerda, (caixa[2] - caixa[0]) * tela.REF_ESCALA / t.escala


def caixa_atual(imagem, caixas=None):
    """O número da caixa aberta no PC (1 a 50), pelo título, entre as `caixas` (as do
    painel); None se o título não for o de nenhuma delas."""
    caixas = caixas or PADRAO
    tinta = _tinta_do_titulo(imagem)
    if tinta is None:
        return None
    esquerda, largura = tinta
    t = tela.medidas(*imagem.size)
    desvio = t.desvio(tela.PC)
    # quanto a medida pode errar, em pixels da tela de referência
    folga = max(2, math.ceil(2 * tela.REF_ESCALA / t.escala))
    candidatos = []
    for n in range(1, N_CAIXAS + 1):
        for texto in caixas.textos(n):
            desenho = _desenho_do_titulo(texto)
            if desenho is None:
                continue
            inicio, tamanho = _tinta(desenho)
            if abs(tamanho - largura) <= folga + 1:
                candidatos.append((n, texto, inicio))
    for n, texto, inicio in candidatos:
        base = round(esquerda) - inicio
        posicoes = [base + d for d in sorted(range(-folga, folga + 1), key=abs)]
        if texto in _ultima_caixa and _ultima_caixa[texto] in posicoes:
            posicoes.remove(_ultima_caixa[texto])
            posicoes.insert(0, _ultima_caixa[texto])
        for x in posicoes:
            if _bate(imagem, _modelo("titulo:" + texto, x, Y_TITULO, t.escala, *desvio)):
                _ultima_caixa[texto] = x
                return n
    return None


def _titulo(imagem):
    """Os pixels brancos do título da caixa ("Box 1", "breed"...), para ver se ele mudou."""
    x0, y0, x1, y1 = FAIXA_DO_TITULO
    (a, b), (c, d) = no_pc((x0, y0), imagem), no_pc((x1, y1), imagem)
    return imagem.crop((a, b, c, d)).point(lambda v: 255 if v >= 250 else 0).tobytes()


def _sentido(atual, alvo):
    """A seta do caminho mais curto de uma caixa a outra (o PC dá a volta)."""
    direita = (alvo - atual) % N_CAIXAS
    return SETA_DIREITA if direita <= N_CAIXAS - direita else SETA_ESQUERDA


def ir_para(alvo, imagem, caixas=None):
    """Passa de caixa pelas setas até a caixa número `alvo` e devolve a imagem com ela
    aberta (None se o PC fechou no caminho).

    Sabendo em que caixa está, vai pelo caminho mais curto (o PC dá a volta: depois da
    Box 50 vem a Box 1). Numa caixa que não reconhece (de um nome que não está no
    painel), vai para a direita. Se passar do ponto (as caixas fora de ordem) ou se a
    seta parar de mudar a caixa (a ponta de um PC que não dá a volta), passa a varrer:
    segue num sentido só, voltando pelo outro na ponta. Sem achar a caixa em
    MAX_PASSADAS passadas, para o bot (Parada).
    """
    caixas = caixas or PADRAO
    seta, sem_mudar, varrendo = None, 0, False
    for passadas in range(MAX_PASSADAS + 1):
        atual = caixa_atual(imagem, caixas)
        if atual == alvo:
            return imagem
        if passadas == MAX_PASSADAS:
            break
        if not varrendo and atual is not None:
            sentido = _sentido(atual, alvo)
            if seta is not None and sentido != seta:
                varrendo = True  # passou do ponto: as caixas não estão em ordem
            else:
                seta = sentido
        elif seta is None:
            seta = SETA_DIREITA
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
            sem_mudar, varrendo = 0, True
    print(f"  não achei a caixa {caixas.nome(alvo)} em {MAX_PASSADAS} passadas de caixa")
    raise fundo.Parada(CONFIGURACAO.format(nome=caixas.nome(alvo), n=alvo, p=MAX_PASSADAS))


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


def reabastecer(abrir, conferir=False, vagas=(), caixas=None, guardar=()):
    """Preenche os slots vazios do time com Magikarps das caixas ativas, nessa ordem (a
    seguinte só quando a anterior acaba).

    `abrir()` abre o PC e devolve a imagem com ele aberto (None se não conseguiu). Com
    `conferir`, antes de mexer em qualquer Pokémon, passa pelas caixas para ver se
    existem. `vagas`: os slots que o /sts acabou de ver vazios ou de vender; o bot
    espera o time no PC mostrá-los vazios. `guardar`: os slots do time com Magikarps que
    ficam (100%, shiny, HA), que o bot leva antes para a caixa de guardar. Devolve
    quantos Magikarps trouxe, ou None se o PC não abriu.
    """
    caixas = caixas or PADRAO
    if not fundo.limpar_tela():
        return None
    imagem = abrir()
    if imagem is None:
        return None
    trazidos = 0
    try:
        if conferir:
            for caixa in caixas.todas():
                imagem = ir_para(caixa, imagem, caixas)
                if imagem is None:
                    return trazidos
                if caixa in caixas.ativas:
                    estoque[caixa] = contar(imagem)
            print("  conferi as caixas: " + ", ".join(caixas.nome(n) for n in caixas.todas())
                  + " estão no PC")
        if guardar and caixas.guardar:
            imagem = ir_para(caixas.guardar, imagem, caixas)
            if imagem is None:
                return trazidos
            guardados = _guardar(guardar)
            print(f"  guardei {guardados} Magikarp(s) na {caixas.nome(caixas.guardar)}")
        if vagas:
            _esperar_vaga(vagas)
        for i, caixa in enumerate(caixas.ativas):
            if i > 0 or guardar:
                imagem = _ver()
                if not vagas_no_time(imagem):
                    break
            imagem = ir_para(caixa, imagem, caixas)
            if imagem is None:
                break
            quantos, certo = _trazer()
            trazidos += quantos
            estoque[caixa] = contar(_ver())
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


def livre(imagem, indice):
    """True se o espaço da caixa está vazio: só o fundo, de uma cor (com qualquer
    Pokémon, aparecem o fundo mais escuro, o "Lv." e o ícone)."""
    px = imagem.load()
    t = tela.medidas(*imagem.size)
    x, y = no_pc(CAIXA[indice], imagem)
    cores = {px[x + t.pixels(dx), y + t.pixels(dy)][:3]
             for dx in range(-45, 46, 3) for dy in range(-45, 46, 3)}
    return len(cores) <= 2


def _guardar(slots):
    """Leva os Magikarps dos `slots` do time para espaços vazios da caixa aberta (a de
    guardar). Clica no Pokémon do time, que fica "segurado" no cursor (aparece o botão
    Release), e num espaço vazio da caixa. Devolve quantos guardou."""
    imagem = _ver()
    guardados = 0
    for slot in slots:
        if slot == 1 or slot in vagas_no_time(imagem):
            continue  # o Litwick nunca; um slot vazio não tem o que levar
        espaco = next((i for i in range(len(CAIXA)) if livre(imagem, i)), None)
        if espaco is None:
            print("  a caixa de guardar está cheia")
            return guardados
        x, y = no_pc(TIME[slot], imagem)
        fundo.mover(x - 2, y)
        time.sleep(0.05)
        fundo.mover(x, y)
        time.sleep(0.5)
        if not _texto(fundo.ver().convert("RGB"), "magikarp"):
            print(f"  o slot {slot} do time não mostrou um Magikarp: fica no time")
            continue
        fundo.clicar_esquerdo(x, y)
        time.sleep(0.8)
        imagem = _ver()
        if not _texto(imagem, "release"):
            print(f"  o Magikarp do slot {slot} não ficou no cursor: fica no time")
            return guardados
        fundo.clicar_esquerdo(*no_pc(CAIXA[espaco], imagem))
        time.sleep(0.8)
        imagem = _ver()
        if _texto(imagem, "release"):
            # ainda no cursor: devolve ao slot do time, que ficou vazio
            fundo.clicar_esquerdo(x, y)
            time.sleep(0.8)
            print(f"  o Magikarp do slot {slot} não foi para a caixa; devolvido ao time")
            return guardados
        if livre(imagem, espaco) or slot not in vagas_no_time(imagem):
            print(f"  o Magikarp do slot {slot} não foi para a caixa")
            return guardados
        guardados += 1
    return guardados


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
        vaga = min(vagas)
        fundo.clicar_esquerdo(x, y)  # pega: fica "segurado" no cursor
        time.sleep(0.8)
        imagem = _ver()
        if not _texto(imagem, "release"):
            print("  o Magikarp não ficou no cursor: fica na caixa")
            return trazidos, False
        fundo.clicar_esquerdo(*no_pc(TIME[vaga], imagem))  # solta no slot vazio do time
        time.sleep(0.8)
        imagem = _ver()
        if _texto(imagem, "release"):
            # ainda no cursor: devolve para o mesmo espaço da caixa
            fundo.clicar_esquerdo(x, y)
            time.sleep(0.8)
            print("  o Magikarp não foi para o time; devolvido à caixa")
            return trazidos, False
        if ocupado(imagem, indice) or vaga in vagas_no_time(imagem):
            print("  o Magikarp não foi para o time")
            return trazidos, False
        trazidos += 1
        vagas = vagas_no_time(imagem)
    return trazidos, True
