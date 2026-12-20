"""Lê a dica do /sts comparando pixels com a fonte do Minecraft.

Cada pixel da fonte vale `escala` pixels da tela (a escala da interface: 4 na
tela de referência). A comparação é exata: o que não bater volta como None e
não é vendido.

A fonte depende dos pacotes de recursos do jogo, e o bot conhece duas: a do jogo
do dono (ascii.png) e a original do Minecraft (ascii_original.png). Um texto está
inteiro numa ou na outra: a dica toda é lida com a fonte em que o nome "Magikarp"
bate.
"""

from functools import lru_cache

from PIL import Image

import lugares

ESCALA = 4  # a escala da tela de referência; o vendedor passa a da tela atual
AMARELO_OURO = (255, 170, 0)
AMARELO = (255, 255, 85)
BRANCO = (255, 255, 255)
VERMELHO = (255, 85, 85)
VERDE_ESCURO = (0, 170, 0)  # a linha "HA: Não" (habilidade oculta)

# as fontes que o bot conhece, pelo nome do arquivo
FONTES = {nome: Image.open(lugares.RECURSOS / nome).convert("RGBA")
          for nome in ("ascii.png", "ascii_original.png")}


@lru_cache(maxsize=None)
def _glifo(letra, fonte):
    """(avanço em pixels de fonte, 8 linhas de bits) de um caractere na `fonte`, uma
    das FONTES."""
    if letra == " ":
        return 4, (0,) * 8
    cod = ord(letra)
    x0, y0 = (cod % 16) * 8, (cod // 16) * 8
    linhas, largura = [], 0
    for y in range(8):
        bits = 0
        for x in range(8):
            if FONTES[fonte].getpixel((x0 + x, y0 + y))[3] > 0:
                bits |= 1 << x
                largura = max(largura, x + 1)
        linhas.append(bits)
    return largura + 1, tuple(linhas)


def _ampliar(bits, largura, escala):
    bloco = (1 << escala) - 1
    return sum(bloco << (x * escala) for x in range(largura) if bits >> x & 1)


def _desenhar(texto, escala, fonte):
    """(largura em pixels de tela, linhas de bits) sem itálico."""
    linhas, pena = [0] * (8 * escala), 0
    for letra in texto:
        avanco, glifo = _glifo(letra, fonte)
        for r in range(8 * escala):
            linhas[r] |= _ampliar(glifo[r // escala], avanco, escala) << (pena * escala)
        pena += avanco
    return pena * escala, linhas


def _inclinacao(r, escala):
    """Deslocamento horizontal do itálico do Minecraft na linha r.

    O itálico inclina 1 pixel para cada 4 de altura, em qualquer escala; no topo
    da letra o deslocamento é de 2 pixels de fonte.
    """
    return int(2 * escala - (r + 0.5) / 4 + 0.5)  # sempre >= 0


def mascara(imagem, cor):
    """Uma linha de bits por linha da imagem: 1 onde o pixel tem a cor."""
    largura, altura = imagem.size
    dados = imagem.convert("RGB").tobytes()
    linhas = []
    for y in range(altura):
        bits, base = 0, y * largura * 3
        for x in range(largura):
            i = base + x * 3
            if (abs(dados[i] - cor[0]) <= 8 and abs(dados[i + 1] - cor[1]) <= 8
                    and abs(dados[i + 2] - cor[2]) <= 8):
                bits |= 1 << x
        linhas.append(bits)
    return linhas


def _achar(masc, texto, italico, escala, fonte):
    """Posição (x, y) do texto na máscara, ou None."""
    largura, modelo = _desenhar(texto, escala, fonte)
    desvio = [_inclinacao(r, escala) if italico else 0 for r in range(len(modelo))]
    # a última coluna é o espaço entre letras; no itálico a próxima a invade
    cheio = (1 << (largura - escala)) - 1
    topo = next(r for r, bits in enumerate(modelo) if bits)
    for y in range(len(masc) - len(modelo) + 1):
        linha = masc[y + topo]
        if not linha:
            continue
        primeiro = (linha & -linha).bit_length() - 1
        ultimo = linha.bit_length()
        for x in range(max(0, primeiro - largura - 2 * escala), ultimo):
            if all((masc[y + r] >> (x + desvio[r])) & cheio == bits & cheio
                   for r, bits in enumerate(modelo)):
                return x, y
    return None


def _ler_apos(masc, prefixo, salto, alfabeto, escala, fonte):
    """Lê os caracteres do `alfabeto` depois de um prefixo em itálico.

    `salto` é a distância, em pixels de fonte, entre o fim do prefixo e o texto
    (usado para pular letras acentuadas).
    """
    posicao = _achar(masc, prefixo, True, escala, fonte)
    if posicao is None:
        return None
    x, y = posicao
    reto = [masc[y + r] >> (x + _inclinacao(r, escala)) for r in range(8 * escala)]
    pena = _desenhar(prefixo, escala, fonte)[0] + salto * escala
    lido = ""
    while True:
        for letra in alfabeto:
            largura, modelo = _desenhar(letra, escala, fonte)
            # a última coluna de cada célula é o espaço entre letras
            cheio = (1 << largura) - 1
            if all((reto[r] >> pena) & cheio == modelo[r] for r in range(8 * escala)):
                lido += letra
                pena += largura
                break
        else:
            return lido


class _Amostra:
    """Uma máscara do chat lida pixel de fonte a pixel de fonte, no meio de cada um.

    O texto do chat tem `escala` pixels da tela por pixel de fonte, que pode não ser
    inteira (veja no_chat). Sem saber onde a grade dos pixels de fonte começa, tenta a
    cada 1/3 de pixel de fonte (as 3 fases): um desses pontos fica a 1/6 de pixel de
    fonte do certo, perto o bastante do meio.
    """

    def __init__(self, masc, largura, escala):
        self.masc = masc
        passo = escala / 3
        self.colunas = {}  # por fase horizontal: os x da tela no meio de cada pixel de fonte
        for fase in range(3):
            x0 = fase * passo
            self.colunas[fase] = [int(x0 + (i + 0.5) * escala)
                                  for i in range(int((largura - x0) / escala))]
        self.lidas = {}

    def linha(self, y, fase):
        """A linha y da tela, um bit por pixel de fonte."""
        chave = (y, fase)
        if chave not in self.lidas:
            linha = self.masc[y] if 0 <= y < len(self.masc) else 0
            bits = 0
            if linha:
                for i, x in enumerate(self.colunas[fase]):
                    if linha >> x & 1:
                        bits |= 1 << i
            self.lidas[chave] = bits
        return self.lidas[chave]

    def linhas(self, linhas_y, fase):
        return [self.linha(y, fase) for y in linhas_y]


def _grades(masc, escala):
    """As grades em que cada linha de texto da máscara pode estar desenhada, de cima
    para baixo: (topo da faixa, os 8 y da tela no meio de cada linha de fonte, fase)."""
    passo = escala / 3
    y = 0
    while y < len(masc):
        if not masc[y]:
            y += 1
            continue
        topo = y
        while y < len(masc) and masc[y]:
            y += 1
        if y - topo < 5 * escala:  # baixo demais para uma linha de texto
            continue
        # o topo da linha de fonte 0 pode estar acima da faixa (letras só a partir da
        # linha 1 ou 2) ou abaixo dela (acentos sobem 3 pixels de fonte acima do topo)
        k = 0
        while True:
            oy = topo - 2 * escala + k * passo
            if oy > y - 5 * escala:
                break
            k += 1
            linhas_y = [int(oy + (j + 0.5) * escala) for j in range(8)]
            for fase in range(3):
                yield topo, linhas_y, fase


def no_chat(imagem, textos, escala):
    """True se o chat mostra todos os `textos` (só letras sem acento).

    Cada texto precisa estar inteiro numa linha, mas não precisam estar na mesma: com
    o chat estreito, uma mensagem comprida quebra em duas linhas.
    `imagem` é o pedaço da tela com o chat; `escala`, os pixels da tela por pixel de
    fonte no chat: a escala da interface vezes o tamanho do texto do chat (chatScale,
    nas opções), que pode não ser inteira (4 x 0,8187 = 3,27 no jogo do dono). Então,
    em vez de comparar a imagem com a fonte ampliada, lê cada linha pixel de fonte a
    pixel de fonte (veja _Amostra) e compara com a fonte na escala 1.
    """
    masc = mascara(imagem, BRANCO)
    amostra = _Amostra(masc, imagem.size[0], escala)
    faltam = list(textos)
    for _, linhas_y, fase in _grades(masc, escala):
        linhas = amostra.linhas(linhas_y, fase)
        faltam = [texto for texto in faltam
                  if not any(_achar(linhas, texto, False, 1, fonte) for fonte in FONTES)]
        if not faltam:
            return True
    return False


def _ler_linha(linhas, pena, alfabeto, fonte, espacos=False):
    """Os caracteres do `alfabeto` a partir do pixel de fonte `pena` (escala 1). Com
    `espacos`, lê também um espaço entre os caracteres (como em "6h 2min 28s")."""
    lido = ""
    while True:
        for letra in alfabeto:
            largura, modelo = _desenhar(letra, 1, fonte)
            # a última coluna de cada célula é o espaço entre letras
            cheio = (1 << largura) - 1
            if all((linhas[r] >> pena) & cheio == modelo[r] for r in range(8)):
                lido += letra
                pena += largura
                break
        else:
            if not (espacos and lido and not lido.endswith(" ")):
                return lido.rstrip()
            # um espaço (a célula vazia), se vier outro caractere depois dele
            largura = _desenhar(" ", 1, fonte)[0]
            cheio = (1 << largura) - 1
            if any((linhas[r] >> pena) & cheio for r in range(8)):
                return lido
            lido += " "
            pena += largura


def ler_no_chat(imagem, rotulo, cor_rotulo, cor_valor, alfabeto, escala, espacos=False):
    """O valor depois de um rótulo no chat, como "Moedas: 2.798.178,2": o texto (só os
    caracteres do `alfabeto`, na `cor_valor`) que vem depois do `rotulo` (na
    `cor_rotulo`) e de um espaço. Com o rótulo em mais de uma linha, vale a mais de
    baixo (a mensagem mais nova). None se não achar. `escala` como em no_chat."""
    largura = imagem.size[0]
    m_rotulo, m_valor = mascara(imagem, cor_rotulo), mascara(imagem, cor_valor)
    a_rotulo, a_valor = _Amostra(m_rotulo, largura, escala), _Amostra(m_valor, largura, escala)
    achado = None  # (topo da faixa, valor)
    for topo, linhas_y, fase in _grades(m_rotulo, escala):
        if achado and achado[0] == topo:
            continue  # esta linha já foi lida
        linhas = a_rotulo.linhas(linhas_y, fase)
        for fonte in FONTES:
            posicao = _achar(linhas, rotulo, False, 1, fonte)
            if posicao is None:
                continue
            pena = posicao[0] + _desenhar(rotulo + " ", 1, fonte)[0]
            lido = _ler_linha(a_valor.linhas(linhas_y, fase), pena, alfabeto, fonte,
                              espacos)
            if lido:
                achado = (topo, lido)
                break
    return achado[1] if achado else None


def ler_dica(imagem, escala=ESCALA):
    """Dados da dica na imagem. Campos não reconhecidos ficam None/False."""
    ouro, vermelho = mascara(imagem, AMARELO_OURO), mascara(imagem, VERMELHO)
    # a fonte do jogo: aquela em que o nome bate (None: não é Magikarp, ou a fonte do
    # jogo é outra)
    fonte = next((f for f in FONTES if _achar(ouro, "Magikarp", False, escala, f)), None)
    dados = {
        "vazio": any(_achar(vermelho, "Slot vazio", False, escala, f) for f in FONTES),
        "magikarp": fonte is not None,
        "shiny": None, "ha": None, "ivs": None, "preco": None,
    }
    if not dados["magikarp"]:
        return dados

    amarelo = mascara(imagem, AMARELO)
    if _achar(amarelo, "Shiny: N", True, escala, fonte):
        dados["shiny"] = False
    elif _achar(amarelo, "Shiny: S", True, escala, fonte):
        dados["shiny"] = True

    # HA: a habilidade oculta ("HA: Não" ou "HA: Sim"), em verde escuro
    verde = mascara(imagem, VERDE_ESCURO)
    if _achar(verde, "HA: N", True, escala, fonte):
        dados["ha"] = False
    elif _achar(verde, "HA: S", True, escala, fonte):
        dados["ha"] = True

    ivs = _ler_apos(ouro, "IVs: ", 0, "0123456789%", escala, fonte)
    if ivs and ivs.endswith("%") and ivs[:-1].isdigit() and int(ivs[:-1]) <= 100:
        dados["ivs"] = int(ivs[:-1])

    # "ço: " ocupa 18 pixels de fonte
    preco = _ler_apos(mascara(imagem, BRANCO), "Pre", 18, "0123456789.", escala, fonte)
    if preco and preco.endswith(".00") and preco[:-3].isdigit():
        dados["preco"] = int(preco[:-3])
    return dados
