"""Lê a imagem do jogo: ninhos das pastures (palha), ovos e se há menu aberto.

Telas fora do jogo (o menu de pausa, a de desconectado...) são reconhecidas pelo
texto branco dos botões, com a fonte do jogo, como a dica do /sts.

As medidas do mundo valem para a tela de referência (veja tela.py); em outra
tela, a imagem é analisada na proporção dela, e as mesmas medidas continuam
valendo.
"""

import itertools
import math

from PIL import Image, ImageChops

import leitor
import tela

PASSO = 4  # analisa 1 pixel a cada 4, o suficiente para blocos e bem mais rápido
MIN_CELULAS = 25  # tamanho mínimo de uma mancha de palha para ser um ninho
# os 4 ninhos, vistos das pastures: cada um no máximo 2,5 vezes mais largo que alto (as
# palavras do chat e as tábuas são compridas e baixas), um a um bloco do outro (até 2,5
# vezes a largura de um ninho), numa fileira quase deitada (no máximo 1 para cada 2)
NINHO_COMPRIDO = 2.5
VAO_LARGO = 2.5
FILEIRA_INCLINADA = 0.5
# pontos de ovo para dizer que há um no ninho. De longe, com a viga na frente, só a ponta
# dele aparece, com 6 ou 7 pontos; num ninho vazio não há nenhum
PONTOS_DE_OVO = 4
# o ninho da mira (na tela de referência): no máximo esta largura, com o centro até esta
# distância da mira na horizontal (depois de alinhar, ele fica a 20 px dela)
NINHO_LARGO = 300
PERTO_DA_MIRA = 60
# as manchas cor de palha que parecem ninho e entram na busca da fileira. Perto de uma
# ponta, à noite, as tábuas e a lanterna também ficam cor de palha e passavam à frente
# dos ninhos entre as 8 maiores manchas da imagem
MANCHAS_NA_FILEIRA = 12
# o ovo é procurado só em cima do corpo do ninho: as colunas da mancha com pelo menos
# esta fração da coluna mais cheia. As bordas da mancha (a moldura da pasture, o PC ou o
# bloco branco ao lado) não contam: com luz, o branco ao lado passava por ovo
CORPO_DO_NINHO = 0.35
# palha mais escura que esta fração da palha clara da mancha é madeira (veja _separar)
PALHA_ESCURA = 0.65
# um pedaço de ninho enche pelo menos isto do retângulo em volta dele; o texto laranja do
# chat, de traços finos, se parte em pedaços do tamanho de ninhos, mas vazados (até 0,35)
ENCHIMENTO = 0.4


def escala_gui(largura, altura):
    """A escala da interface, calculada como o Minecraft calcula."""
    return tela.medidas(largura, altura).escala


def centro_da_mira(largura, altura):
    """Centro da mira (a cruz), em pixels da área do jogo."""
    escala = escala_gui(largura, altura)
    gui_largura, gui_altura = -(-largura // escala), -(-altura // escala)
    # a cruz é desenhada num quadrado de 15x15 da interface; o centro é o pixel 7
    x = escala * ((gui_largura - 15) // 2 + 7) + escala // 2
    y = escala * ((gui_altura - 15) // 2 + 7) + escala // 2
    return x, y


def mira_visivel(imagem):
    """True quando nenhum menu está aberto.

    No mundo, a mira aparece com as cores invertidas do que está atrás dela.
    Um menu cobre a mira ou deixa o fundo borrado. Num fundo cinza médio, a mira
    invertida fica da cor dele e some: aí dá False mesmo sem menu (veja
    fundo.limpar_tela, que resolve isso com o menu de pausa).
    """
    erro, contraste = medir_mira(imagem)
    return erro < 60 and contraste > 40


def medir_mira(imagem):
    """(erro, contraste) da mira: o erro mede se os pixels da cruz são o inverso do
    fundo; o contraste, se a cruz se destaca dele."""
    imagem = imagem.convert("RGB")
    px = imagem.load()
    escala = escala_gui(*imagem.size)
    cx, cy = centro_da_mira(*imagem.size)
    lado = 2 * escala  # vizinhos fora da cruz, dos dois lados do braço
    erros, contrastes = [], []
    for k in (-3, -2, 2, 3):
        for x, y, dx, dy in ((cx + k * escala, cy, 0, lado),    # braço horizontal
                             (cx, cy + k * escala, lado, 0)):   # braço vertical
            ponto = px[x, y]
            fundo = [(a + b) / 2 for a, b in zip(px[x - dx, y - dy], px[x + dx, y + dy])]
            erros.append(sum(abs(c + f - 255) for c, f in zip(ponto, fundo)) / 3)
            contrastes.append(sum(abs(c - f) for c, f in zip(ponto, fundo)) / 3)
    return sum(erros) / len(erros), sum(contrastes) / len(contrastes)


# telas que não são o jogo, pelo texto de um botão no meio da tela (inglês ou português)
TEXTOS_DE_TELA = {
    "pausa": ("Back to Game", "Voltar ao jogo"),
    "desconectado": ("Back to Server List",),
    "morte": ("Respawn", "Renascer"),
    "inicio": ("Multiplayer", "Multijogador", "Join Server"),
}
_INVERTE_BITS = bytes(int(f"{i:08b}"[::-1], 2) for i in range(256))
_modelos = {}


def _brancos_da_interface(imagem):
    """(largura, linhas de bits) dos pixels brancos, um bit por pixel da interface.

    O texto da interface cai na grade dela (cada pixel da interface vale `escala`
    pixels da tela): basta olhar o centro de cada quadradinho da grade.
    """
    escala = escala_gui(*imagem.size)
    largura, altura = imagem.width // escala, imagem.height // escala
    grade = imagem.convert("RGB").crop((0, 0, largura * escala, altura * escala))
    grade = grade.resize((largura, altura), Image.NEAREST)
    r, g, b = (banda.point(lambda v: 255 if v >= 245 else 0) for banda in grade.split())
    branco = ImageChops.multiply(ImageChops.multiply(r, g), b)
    dados = branco.convert("1", dither=Image.Dither.NONE).tobytes()
    passo = (largura + 7) // 8
    linhas = [int.from_bytes(dados[i * passo:(i + 1) * passo].translate(_INVERTE_BITS),
                             "little") for i in range(altura)]
    return largura, linhas


def _texto_no_meio(largura_tela, brancos, texto, fonte):
    """True se o texto aparece branco e centralizado na horizontal (num botão), na
    `fonte`, uma das leitor.FONTES."""
    if (texto, fonte) not in _modelos:
        _modelos[texto, fonte] = leitor._desenhar(texto, 1, fonte)
    largura, modelo = _modelos[texto, fonte]
    cheio = (1 << (largura - 1)) - 1  # a última coluna é o espaço depois da letra
    meio = largura_tela // 2 - largura // 2
    for y in range(len(brancos) - len(modelo) + 1):
        if not brancos[y]:
            continue
        for x in range(max(0, meio - 3), meio + 4):
            if all((brancos[y + r] >> x) & cheio == bits & cheio
                   for r, bits in enumerate(modelo)):
                return True
    return False


def qual_tela(imagem):
    """A tela fora do jogo que está aberta: "pausa", "desconectado", "morte" ou
    "inicio" (tela inicial ou lista de servidores). None no jogo e nos menus dele
    (chat, /sts, /pc, pasture)."""
    largura, brancos = _brancos_da_interface(imagem)
    for nome, textos in TEXTOS_DE_TELA.items():
        if any(_texto_no_meio(largura, brancos, texto, fonte)
               for texto in textos for fonte in leitor.FONTES):
            return nome
    return None


def chat_aberto(imagem):
    """True se o campo de escrever do chat está aberto (você escrevendo, por exemplo).

    O jogo pinta uma faixa de preto meio transparente no pé da tela, de 2 a 14 pixels de
    interface acima da borda de baixo, de ponta a ponta (2 de margem de cada lado): na
    borda de cima dela, cada pixel fica com a metade do brilho do que está logo acima.
    Sem o chat, isso não acontece ao longo da tela toda: nas imagens reais sem o chat
    (mais de mil, da caixa-preta), a borda bate em no máximo 9% dos pontos; com ele, em
    68% ou mais (a imagem reduzida borra a borda). Vale a de cima ou a de baixo."""
    largura, altura = imagem.size
    t = tela.medidas(largura, altura)
    e = t.escala
    cima, baixo = (t.gui[1] - 14) * e, (t.gui[1] - 2) * e
    if cima < 1 or baixo >= altura:
        return False
    px = imagem.load()

    def borda(y_claro, y_escuro):
        bate = contados = 0
        for x in range(2 * e + 2, (t.gui[0] - 2) * e - 2, max(3, largura // 160)):
            claro, escuro = px[x, y_claro][:3], px[x, y_escuro][:3]
            if max(claro) < 40:
                continue  # escuro demais para ver a metade
            contados += 1
            bate += all(abs(b - a * 0.5) <= max(6, a * 0.08) for a, b in zip(claro, escuro))
        return contados >= 30 and bate >= 0.5 * contados

    return borda(cima - 1, cima) or borda(baixo, baixo - 1)


def imagem_vazia(imagem):
    """True se a imagem tem uma cor só (preta, por exemplo): não é o jogo."""
    amostra = imagem.convert("L").resize((64, 32), Image.NEAREST)
    claro, escuro = amostra.getextrema()[1], amostra.getextrema()[0]
    return claro - escuro <= 4


def _palha(p):
    """Amarelo ou laranja da palha: de dia, à noite ou com luz de lanterna.

    Compara proporções, não brilho. Com lanterna a palha fica laranja e sem azul.
    """
    r, g, b = p
    return r > 40 and 0.45 * r <= g <= r and (g - b) > 0.4 * r


def _ovo(p, brilho_palha, azul_palha):
    """O ovo é bem mais claro que a palha do ninho e tem bem mais azul que ela.

    O azul conta em proporção à cor mais forte do ponto, e comparado com o da palha do
    mesmo ninho, porque a luz muda os dois: de dia, a palha tem 0,2 e o ovo, 0,7 ou mais;
    numa luz bem laranja, a palha fica com 0 e o ovo, com menos de 0,4.
    """
    return sum(p) / 3 > 1.3 * brilho_palha and p[2] >= (azul_palha + 0.2) * max(p)


def _no_rodape(x, y, largura, altura):
    """True se o ponto da área do jogo está na barra de itens ou nas barras em cima dela
    (experiência, vida, fome, armadura): 182x49 pixels de interface, no meio da base.

    Os pernis da fome são cor de palha, e os espaços vazios da barra de itens também
    podem ficar, com o chão aparecendo através deles: os dois já passaram por ninhos.
    """
    escala = escala_gui(largura, altura)
    return abs(x - largura / 2) <= 91 * escala and y >= altura - 49 * escala


def _juntar(marcadas, w, h, celulas=None):
    """Os grupos de células marcadas (`marcadas[y][x]`), com vizinhos até 2 células: o
    ovo e a mira cortam a palha em pedaços. Com `celulas`, só olha essas."""
    visto = [[False] * w for _ in range(h)]
    for x, y in celulas if celulas is not None else ((x, y) for y in range(h) for x in range(w)):
        if not marcadas[y][x] or visto[y][x]:
            continue
        pilha, grupo = [(x, y)], []
        visto[y][x] = True
        while pilha:
            cx, cy = pilha.pop()
            grupo.append((cx, cy))
            for nx, ny in ((cx + i, cy + j) for i in range(-2, 3) for j in range(-2, 3)):
                if 0 <= nx < w and 0 <= ny < h and marcadas[ny][nx] and not visto[ny][nx]:
                    visto[ny][nx] = True
                    pilha.append((nx, ny))
        yield grupo


def _na_borda(celulas, w, h):
    """True se a mancha encosta na borda da imagem: é chão, parede ou algo cortado."""
    return any(x in (0, w - 1) or y in (0, h - 1) for x, y in celulas)


def _separar(celulas, pixels, w, h):
    """A mancha em pedaços, quando ela emenda ninhos vizinhos; senão, [celulas].

    O teste da palha compara proporções, e a madeira escura entre duas pastures (de dia)
    ou a moldura numa luz bem laranja (à noite) passam por ela e emendam os ninhos:
    agachado, de perto, o ninho da mira sumia numa mancha larga demais. A palha de
    verdade é a mais clara da mancha e bem amarela: só com ela, os ninhos se separam.
    Uma mancha que encosta na borda da imagem fica inteira (e de fora, veja _manchas):
    é chão ou parede, e os pedaços dela já passaram por uma fileira de ninhos. E só valem
    os pedaços cheios (ENCHIMENTO): as linhas de texto laranja do chat também se partem.
    """
    if len(celulas) < 2 * MIN_CELULAS or _na_borda(celulas, w, h):
        return [celulas]
    claros = sorted(max(pixels[x, y]) for x, y in celulas)
    referencia = claros[len(claros) * 3 // 4]
    firmes = [[False] * w for _ in range(h)]
    for x, y in celulas:
        r, g, b = pixels[x, y]
        firmes[y][x] = g >= 0.5 * r and max(r, g, b) >= PALHA_ESCURA * referencia
    pedacos = [p for p in _juntar(firmes, w, h, celulas)
               if len(p) >= MIN_CELULAS and len(p) >= ENCHIMENTO * _area(p)]
    if (len(pedacos) >= 2 and sum(map(len, pedacos)) >= 0.4 * len(celulas)
            and all(_formato(p)[0] <= 0.7 * _formato(celulas)[0] for p in pedacos)):
        return pedacos
    return [celulas]


def _manchas(imagem):
    """As manchas de palha da imagem, da maior para a menor: (pixels, passo, mira, manchas).

    `pixels` é a imagem reduzida (1 pixel a cada `passo` da área do jogo), `mira` o
    centro da mira nela e cada mancha a lista das células (x, y) dela. As do rodapé
    (barra de itens, vida, fome) ficam de fora.
    """
    # 1 pixel a cada PASSO na tela de referência; em outra tela, na mesma proporção
    passo = PASSO * tela.medidas(imagem.width, imagem.height).mundo
    pequena = imagem.convert("RGB").resize(
        (int(imagem.width / passo), int(imagem.height / passo)), resample=0)
    w, h = pequena.size
    pixels = pequena.load()
    eh_palha = [[_palha(pixels[x, y]) for x in range(w)] for y in range(h)]

    manchas = []
    for celulas in _juntar(eh_palha, w, h):
        for parte in _separar(celulas, pixels, w, h):
            if len(parte) >= MIN_CELULAS and not _na_borda(parte, w, h) and not _no_rodape(
                    *(v * passo for v in _centro(parte)), imagem.width, imagem.height):
                manchas.append(parte)

    manchas.sort(key=len, reverse=True)
    mira = tuple(v // passo for v in centro_da_mira(imagem.width, imagem.height))
    return pixels, passo, mira, manchas


def _ninho(pixels, passo, mira, celulas):
    """O ninho de uma mancha de palha: {"x", "y"} e "ovo" (bool)."""
    mira_x, mira_y = mira
    xs = [c[0] for c in celulas]
    ys = [c[1] for c in celulas]
    esq, dir_, topo, base = min(xs), max(xs), min(ys), max(ys)
    alto = base - topo + 1
    # a cor média da palha deste ninho, na luz em que ele está
    palha = [sum(pixels[x, y][cor] for x, y in celulas) / len(celulas) for cor in range(3)]
    brilho, azul = sum(palha) / 3, palha[2] / max(palha)
    # o ovo fica em cima da palha: procura um pouco acima dela e só sobre o corpo do
    # ninho (veja CORPO_DO_NINHO). A mira (cruz clara) não conta como ovo
    por_coluna = {}
    for x in xs:
        por_coluna[x] = por_coluna.get(x, 0) + 1
    corpo = [x for x, n in por_coluna.items() if n >= CORPO_DO_NINHO * max(por_coluna.values())]
    pontos = sum(_ovo(pixels[x, y], brilho, azul)
                 for y in range(max(0, topo - alto // 2), base + 1)
                 for x in range(min(corpo), max(corpo) + 1)
                 if not _na_cruz(x, y, mira_x, mira_y))
    return {
        "x": (sum(xs) / len(xs) + 0.5) * passo,
        "y": (sum(ys) / len(ys) + 0.5) * passo,
        "largura": (dir_ - esq + 1) * passo,
        "ovo": pontos >= PONTOS_DE_OVO,
    }


def _na_cruz(x, y, mira_x, mira_y):
    """True se a célula (x, y) pode estar num braço da mira (a cruz clara, que não é ovo).
    Só os braços: o ovo no ninho da mira fica bem atrás do centro dela."""
    return ((abs(x - mira_x) <= 1 and abs(y - mira_y) <= 6)
            or (abs(y - mira_y) <= 1 and abs(x - mira_x) <= 6))


def achar_ninhos(imagem):
    """Ninhos visíveis, da esquerda para a direita: os 4 da fileira, ou [] sem ela.

    Cada ninho: {"x", "y"} (centro, em pixels da área do jogo), "largura" e "ovo" (bool).
    """
    pixels, passo, mira, manchas = _manchas(imagem)
    manchas = [m for m in manchas if _parece_ninho(m, mira, imagem.height / passo)]
    return [_ninho(pixels, passo, mira, celulas)
            for celulas in _fileira(manchas[:MANCHAS_NA_FILEIRA])]


def ninho_perto(imagem, x, janela, largura):
    """O ninho com o centro mais perto de `x` (até `janela` pixels dele), sem precisar ver
    os outros 3, ou None. Serve para seguir um ninho já visto na fileira enquanto o
    personagem anda: perto de uma ponta, o painel do time ou a mão cobrem o da outra.

    Só conta uma mancha do tamanho de um ninho: no máximo 1,6 vez a `largura` dele
    (duas pastures vizinhas, emendadas pela moldura cor de palha, não passam).
    """
    pixels, passo, mira, manchas = _manchas(imagem)
    melhor = None
    for celulas in manchas:
        if not _parece_ninho(celulas, mira, imagem.height / passo):
            continue
        centro = (_centro(celulas)[0] + 0.5) * passo
        if (_formato(celulas)[0] * passo <= 1.6 * largura and abs(centro - x) <= janela
                and (melhor is None or abs(centro - x) < abs(melhor[0] - x))):
            melhor = (centro, celulas)
    return None if melhor is None else _ninho(pixels, passo, mira, melhor[1])


def ninho_na_mira(imagem):
    """O ninho em que a mira está ({"x", "y", "ovo"}), ou None se ela não está num.

    Não precisa ver os outros 3: com a mira num ninho da ponta, a mão do personagem
    ou o painel do time podem cobrir o da outra ponta.
    """
    pixels, passo, mira, manchas = _manchas(imagem)
    melhor = None
    for celulas in manchas:
        xs = [c[0] for c in celulas]
        x, y = _centro(celulas)
        # do tamanho de um ninho (não um chão ou parede cor de palha), com o formato de
        # um e o centro perto da mira, também na altura (agachado, o chão cor de palha
        # logo abaixo dela já passou por ninho): o mais perto dela
        distancia = math.hypot(x - mira[0], y - mira[1])
        if (max(xs) - min(xs) <= NINHO_LARGO / PASSO
                and abs(x - mira[0]) <= PERTO_DA_MIRA / PASSO
                and abs(y - mira[1]) <= 1.5 * PERTO_DA_MIRA / PASSO
                and _parece_ninho(celulas, mira, imagem.height / passo)
                and (melhor is None or distancia < melhor[0])):
            melhor = (distancia, celulas)
    return None if melhor is None else _ninho(pixels, passo, mira, melhor[1])


def _centro(celulas):
    return (sum(c[0] for c in celulas) / len(celulas),
            sum(c[1] for c in celulas) / len(celulas))


def _area(celulas):
    """A área do retângulo em volta da mancha, em células."""
    largura, altura = _formato(celulas)
    return largura * altura


def _formato(celulas):
    """(largura, altura) da mancha, em células."""
    xs = [c[0] for c in celulas]
    ys = [c[1] for c in celulas]
    return max(xs) - min(xs) + 1, max(ys) - min(ys) + 1


def _parece_ninho(celulas, mira, altura):
    """True se a mancha pode ser um ninho visto das pastures (`altura`: a da imagem, em
    células).

    Na altura da mira: o bot só anda para os lados, então ela tem de cair no ninho. E
    não comprida e baixa: a resposta do /home breed no chat ("Teleportando para a home
    breed...") é laranja, e 4 palavras dela já passaram pelos 4 ninhos, com o bot ainda
    no spawn.
    """
    largura, alta = _formato(celulas)
    return (abs(_centro(celulas)[1] - mira[1]) <= altura / 4
            and largura <= NINHO_COMPRIDO * alta)


def _fileira(manchas):
    """Entre as manchas, as 4 que formam uma fileira regular, em ordem.

    As pastures ficam lado a lado: os centros quase alinhados, numa reta mais deitada
    que em pé, com distâncias parecidas entre vizinhos (de um bloco) e tamanhos
    parecidos. Sem fileira, devolve [].
    """
    melhor, melhor_nota = [], None
    for grupo in itertools.combinations(manchas, 4):
        tamanhos = [len(m) for m in grupo]
        if max(tamanhos) > 6 * min(tamanhos):
            continue
        centros = [_centro(m) for m in grupo]
        mx = sum(c[0] for c in centros) / 4
        my = sum(c[1] for c in centros) / 4
        sxx = sum((c[0] - mx) ** 2 for c in centros)
        syy = sum((c[1] - my) ** 2 for c in centros)
        sxy = sum((c[0] - mx) * (c[1] - my) for c in centros)
        angulo = 0.5 * math.atan2(2 * sxy, sxx - syy)
        ux, uy = math.cos(angulo), math.sin(angulo)  # ux >= 0: da esquerda para a direita
        if abs(uy) > FILEIRA_INCLINADA * ux:
            continue
        ordem = sorted(range(4), key=lambda i: (centros[i][0] - mx) * ux + (centros[i][1] - my) * uy)
        ao_longo = [(centros[i][0] - mx) * ux + (centros[i][1] - my) * uy for i in ordem]
        vaos = [b - a for a, b in zip(ao_longo, ao_longo[1:])]
        if min(vaos) <= 0 or max(vaos) > 2 * min(vaos):
            continue
        if sum(vaos) / 3 > VAO_LARGO * max(_formato(m)[0] for m in grupo):
            continue
        # os ninhos ficam numa reta; uma lanterna junto com 3 ninhos sai dela
        desvio = max(abs((c[0] - mx) * uy - (c[1] - my) * ux) for c in centros)
        if desvio > 0.12 * (sum(vaos) / 3):
            continue
        nota = max(vaos) / min(vaos) + desvio / (sum(vaos) / 3)
        if melhor_nota is None or nota < melhor_nota:
            melhor, melhor_nota = [grupo[i] for i in ordem], nota
    return melhor
