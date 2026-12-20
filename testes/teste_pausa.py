"""Testes do menu de pausa, do /home breed e da caixa-preta, com um jogo de mentira.

1. O menu de pausa (e as telas de desconectado, morte e inicial) desenhado com cada
   fonte que o bot conhece, em várias telas e escalas, em inglês e em português, é
   reconhecido; nenhuma imagem real do jogo é confundida com ele.
2. limpar_tela: sem mira e sem menu, o Esc abre a pausa e outro Esc a fecha; a pausa
   que volta sozinha e as telas fora do jogo param o bot com o motivo certo. Uma tela
   que o Esc não fecha (o jogo carregando) faz o bot esperar e tentar de novo; ele só
   desiste depois de 5 min.
3. Sem ver as pastures, a rodada marca que o bot está fora delas (4 coisas cor de palha
   que se mexem não contam como as pastures); o /home breed vem na hora e depois de
   cada venda, nunca em seguida. Com o /sts desativado pelo servidor (antes de
   reiniciar), de volta do spawn o bot tenta vender na hora. Depois de 20 min sem ovo,
   ou vendo ovo sem pegar nenhum, usa o /home. O ninho que de perto estava sem ovo fica
   de fora um tempo.
4. A caixa-preta grava os eventos, as imagens e a pasta da parada.
5. O laço: o /carteira primeiro, o só vender, a olhada a cada 5 s que começa uma
   rodada ao ver ovo, e, fora das pastures, um /home por venda até voltar (depois de
   reiniciar, o /home demora a funcionar), sem nunca parar por isso.
6. O /sts enquanto você joga: só com a opção marcada, numa pausa sua (sem tecla nem
   clique), sem menu nem chat aberto, só com VIP: traz Magikarps pelo /pc; sem Magikarp
   para vender, aguarda e confere de novo de 5 em 5 min. A venda que você faz à mão (a
   confirmação do /sts aberta e fechada) o bot percebe e segue. Nunca o /carteira, a
   coleta nem o /home. O /sts que não abre (uma tecla sua no meio) não conta para parar
   o bot. O chat aberto (desenhado) é reconhecido, e nenhuma imagem real é confundida.
   Com você no jogo, limpar_tela não aperta Esc fora dos menus do bot.
7. O aviso na tela antes do /sts (com você jogando), a pausa (o bot não faz nada até
   retomar) e o "Testar configuração" (sem o jogo; e com tudo certo, sem vender nada).

Rode na pasta do bot: python testes\\teste_pausa.py
"""

import shutil
import sys
import threading
import time
import types
from pathlib import Path

PASTA = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PASTA))

from PIL import Image, ImageDraw, ImageFilter  # noqa: E402

import coletor  # noqa: E402
import reinicio  # noqa: E402
# o reinicios.csv dos testes, não o de verdade
reinicio.ARQUIVO = Path(__file__).resolve().parent / "saida" / "reinicios_teste.csv"
reinicio.ARQUIVO.parent.mkdir(exist_ok=True)
# a depuração dos testes: ao ligar, o bot apaga as imagens velhas da pasta dele
coletor.DEPURACAO = reinicio.ARQUIVO.parent / "depuracao_teste"
import fundo  # noqa: E402
import gravador  # noqa: E402
import leitor  # noqa: E402
import tela  # noqa: E402
import visao  # noqa: E402

SAIDA = PASTA / "testes" / "saida" / "pausa"
shutil.rmtree(SAIDA, ignore_errors=True)
SAIDA.mkdir(parents=True)
gravador.usar_pasta(SAIDA / "gravacao")
tela.opcoes = lambda agora=False: {}
falhas = []


def confere(condicao, texto):
    print(("  ok    " if condicao else "  FALHA ") + texto)
    if not condicao:
        falhas.append(texto)


# ----- 1. telas desenhadas com a fonte do jogo -----

def _texto_em(desenho, s, texto, x, y, fonte, cor=(255, 255, 255), sombra=(63, 63, 63)):
    """Desenha o texto como o jogo: cada pixel da fonte vira um quadrado de s x s."""
    _, linhas = leitor._desenhar(texto, 1, fonte)
    for deslocamento, tinta in ((1, sombra), (0, cor)):
        for r, bits in enumerate(linhas):
            for c in range(bits.bit_length()):
                if bits >> c & 1:
                    gx, gy = x + c + deslocamento, y + r + deslocamento
                    desenho.rectangle((gx * s, gy * s, gx * s + s - 1, gy * s + s - 1), fill=tinta)


def _botao(desenho, s, texto, x, y, largura, fonte):
    desenho.rectangle((x * s, y * s, (x + largura) * s - 1, (y + 20) * s - 1), fill=(0, 0, 0))
    desenho.rectangle(((x + 1) * s, (y + 1) * s, (x + largura - 1) * s - 1, (y + 19) * s - 1),
                      fill=(111, 111, 111))
    meio = (x + 2 + x + largura - 2) // 2
    _texto_em(desenho, s, texto, meio - leitor._desenhar(texto, 1, fonte)[0] // 2, y + 6, fonte)


FUNDO_JOGO = Image.open(PASTA / "amostra_lanterna.png").convert("RGB")


# os textos que mudam no jogo em português (o de desconectado o bot só conhece em inglês)
EM_PORTUGUES = {"Back to Game": "Voltar ao jogo", "Respawn": "Renascer",
                "Multiplayer": "Multijogador"}


def tela_desenhada(largura, altura, escolhida, nome, fonte="ascii.png", portugues=False):
    t = tela.Tela(largura, altura, escolhida)
    s, (gw, gh) = t.escala, t.gui
    imagem = FUNDO_JOGO.resize((largura, altura)).filter(ImageFilter.GaussianBlur(8))
    imagem = Image.eval(imagem, lambda v: v * 6 // 10)
    desenho = ImageDraw.Draw(imagem)

    def botao(texto, x, y, largura):
        texto = EM_PORTUGUES.get(texto, texto) if portugues else texto
        _botao(desenho, s, texto, x, y, largura, fonte)

    if nome == "pausa":  # o menu de pausa do 1.21.1: uma grade de 212 x 166, a 1/4 da altura
        x0, y0 = int(0.5 * (gw - 212)), int(0.25 * (gh - 166))
        botao("Back to Game", x0 + 4, y0 + 50, 204)
        linhas = [("Advancements", "Statistics"), ("Give Feedback", "Report Bugs"),
                  ("Options...", "Player Reporting")]
        for i, (esquerda, direita) in enumerate(linhas):
            y = y0 + 74 + 24 * i
            botao(esquerda, x0 + 4, y, 98)
            botao(direita, x0 + 110, y, 98)
        botao("Disconnect", x0 + 4, y0 + 146, 204)
    elif nome == "desconectado":
        _texto_em(desenho, s, "Connection Lost", gw // 2 - 37, gh // 2 - 30, fonte,
                  (170, 170, 170))
        botao("Back to Server List", gw // 2 - 100, gh // 2 + 10, 200)
    elif nome == "morte":
        botao("Respawn", gw // 2 - 100, gh // 4 + 72, 200)
        botao("Title Screen", gw // 2 - 100, gh // 4 + 96, 200)
    elif nome == "inicio":
        botao("Singleplayer", gw // 2 - 100, gh // 4 + 48, 200)
        botao("Multiplayer", gw // 2 - 100, gh // 4 + 72, 200)
    return imagem


print("1. telas fora do jogo")
TELAS = [(1920, 1009, 0), (1920, 1009, 3), (1920, 1009, 2), (2560, 1369, 0), (3840, 2089, 0),
         (1600, 829, 0), (1366, 697, 0), (1280, 649, 0), (1024, 697, 0), (700, 505, 0)]
for largura, altura, escolhida in TELAS:
    # no jogo, a escala escolhida vem do options.txt
    tela.opcoes = lambda agora=False, e=escolhida: {"guiScale": str(e)}
    for fonte in leitor.FONTES:
        for portugues in (False, True):
            vistas = []
            for nome in ("pausa", "desconectado", "morte", "inicio"):
                imagem = tela_desenhada(largura, altura, escolhida, nome, fonte, portugues)
                vistas.append(visao.qual_tela(imagem))
                if (largura, altura, escolhida) == (1920, 1009, 0):
                    imagem.save(SAIDA / f"{nome} {'pt' if portugues else 'en'} {fonte}")
            confere(vistas == ["pausa", "desconectado", "morte", "inicio"],
                    f"{largura}x{altura} interface {escolhida or 'auto'}, {fonte}, "
                    f"{'português' if portugues else 'inglês'}: {vistas}")

tela.opcoes = lambda agora=False: {}
REAL = PASTA / "testes" / "amostras" / "pausa_real.png"  # o menu de pausa do jogo (13/12/2026)
confere(visao.qual_tela(Image.open(REAL)) == "pausa", "o menu de pausa de verdade, do jogo")
reais = [p for p in sorted(PASTA.glob("amostra_*.png")) + sorted((PASTA / "testes" / "amostras")
         .glob("*.png")) + sorted((PASTA / "depuracao").glob("*.png")) if p != REAL]
confundidas = []
inicio = time.perf_counter()
for caminho in reais:
    imagem = Image.open(caminho)
    if imagem.width >= 640 and visao.qual_tela(imagem) is not None:
        confundidas.append(caminho.name)
media = (time.perf_counter() - inicio) / len(reais) * 1000
confere(not confundidas, f"{len(reais)} imagens reais do jogo, nenhuma confundida com outra "
        f"tela {confundidas or ''} ({media:.0f} ms por imagem)")
confere(visao.imagem_vazia(Image.new("RGB", (1920, 1009))), "imagem preta é vazia")
confere(not any(visao.imagem_vazia(Image.open(c)) for c in reais), "imagens reais não são vazias")


# ----- 2. limpar_tela com um jogo de mentira -----

print("2. limpar_tela")
SEM_MIRA = FUNDO_JOGO.copy()
cx, cy = visao.centro_da_mira(*SEM_MIRA.size)
ImageDraw.Draw(SEM_MIRA).rectangle((cx - 40, cy - 40, cx + 40, cy + 40), fill=(128, 128, 128))
COM_MIRA = FUNDO_JOGO
PAUSA = tela_desenhada(1920, 1009, 0, "pausa")
STS = Image.open(PASTA / "testes" / "amostras" / "sts_dica.png").convert("RGB")
FORA = {nome: tela_desenhada(1920, 1009, 0, nome) for nome in ("desconectado", "morte")}
# o jogo carregando o mundo (depois de um teleporte, ou com o servidor reiniciando)
CARREGANDO = Image.eval(FUNDO_JOGO.filter(ImageFilter.GaussianBlur(8)), lambda v: v // 3)
_texto_em(ImageDraw.Draw(CARREGANDO), 4, "Loading terrain...",
          240 - leitor._desenhar("Loading terrain...", 1, "ascii.png")[0] // 2, 122, "ascii.png")
confere(not visao.mira_visivel(SEM_MIRA) and visao.qual_tela(SEM_MIRA) is None,
        "jogo com a mira sumida no cinza: sem mira e sem pausa")


class JogoFalso:
    def __init__(self, estado, jogo=SEM_MIRA, pausa_volta=False):
        self.estado, self.jogo, self.pausa_volta, self.escs = estado, jogo, pausa_volta, 0

    def ver(self):
        return {"jogo": self.jogo, "pausa": PAUSA, "sts": STS,
                "carregando": CARREGANDO}.get(self.estado) or FORA[self.estado]

    def tecla(self, nome, segundos=0.05):
        assert nome == "esc"
        self.escs += 1
        if self.estado == "jogo":
            self.estado = "pausa"
        elif self.estado in ("pausa", "sts"):
            self.estado = "pausa" if self.pausa_volta and self.estado == "pausa" else "jogo"


originais = (fundo.ver, fundo.tecla, fundo.time)
fundo.time = types.SimpleNamespace(sleep=lambda s: None, time=time.time)


def limpar(jogo):
    fundo.ver, fundo.tecla = jogo.ver, jogo.tecla
    try:
        return fundo.limpar_tela(), jogo
    except fundo.Parada as parada:
        return str(parada), jogo


resultado, jogo = limpar(JogoFalso("jogo"))
confere(resultado is True and jogo.escs == 2 and jogo.estado == "jogo",
        f"sem mira e sem menu: Esc abre a pausa, Esc fecha ({jogo.escs} Esc, fim: {jogo.estado})")
resultado, jogo = limpar(JogoFalso("jogo", COM_MIRA))
confere(resultado is True and jogo.escs == 0, "com a mira à vista: nenhum Esc")
resultado, jogo = limpar(JogoFalso("pausa"))
confere(resultado is True and jogo.escs == 1 and jogo.estado == "jogo",
        f"menu de pausa aberto: 1 Esc fecha ({jogo.escs} Esc)")
resultado, jogo = limpar(JogoFalso("sts"))
confere(resultado is True and jogo.estado == "jogo" and jogo.escs <= 3,
        f"/sts aberto: fecha e confere pela pausa ({jogo.escs} Esc, fim: {jogo.estado})")
resultado, jogo = limpar(JogoFalso("sts", COM_MIRA))
confere(resultado is True and jogo.escs == 1, f"/sts aberto, mira à vista depois: {jogo.escs} Esc")
resultado, jogo = limpar(JogoFalso("pausa", pausa_volta=True))
confere(resultado == fundo.PAUSA_VOLTA, "a pausa volta sozinha: para e explica o F3+P")
for nome in ("desconectado", "morte"):
    resultado, jogo = limpar(JogoFalso(nome))
    confere(resultado == fundo.FORA_DO_JOGO[nome] and jogo.escs == 0,
            f"tela de {nome}: para sem apertar nada")

# uma tela que o Esc não fecha (o jogo carregando): espera e tenta de novo; só desiste
# depois de 5 min assim
confere(visao.qual_tela(CARREGANDO) is None and not visao.mira_visivel(CARREGANDO),
        "o jogo carregando: sem mira e sem nenhuma tela conhecida")
relogio = [10_000.0]
fundo.time = types.SimpleNamespace(sleep=lambda s: None, time=lambda: relogio[0])
fundo._presa_desde, fundo._presa_ate = None, 0.0


def tentar_limpar(jogo):
    fundo.ver, fundo.tecla = jogo.ver, jogo.tecla
    try:
        return fundo.limpar_tela()
    except fundo.Indisponivel as erro:
        return str(erro)
    except fundo.Parada as parada:
        return f"parou: {parada}"


jogo = JogoFalso("carregando")
inicio = relogio[0]
resultado = tentar_limpar(jogo)
confere(resultado == fundo.TELA_PRESA
        and fundo._presa_ate == relogio[0] + fundo.ESPERA_TELA_PRESA,
        f"o Esc não fecha a tela: espera {fundo.ESPERA_TELA_PRESA} s e tenta de novo, sem parar")
vezes = 1
while resultado == fundo.TELA_PRESA and vezes < 100:
    relogio[0] = fundo._presa_ate + 5  # o laço do bot tenta de novo logo depois da espera
    resultado = tentar_limpar(jogo)
    vezes += 1
confere(resultado is False and fundo.PACIENCIA <= relogio[0] - inicio < fundo.PACIENCIA + 30,
        f"sem fechar por {(relogio[0] - inicio) / 60:.1f} min ({vezes} tentativas): desiste "
        "(o bot para dizendo que um menu não fecha)")
jogo = JogoFalso("carregando")
relogio[0] += 3600
confere(tentar_limpar(jogo) == fundo.TELA_PRESA, "bem depois, os 5 min começam de novo")
jogo.estado, jogo.jogo = "jogo", COM_MIRA  # o mundo carregou
confere(tentar_limpar(jogo) is True and fundo._presa_desde is None,
        "o mundo carregou: a mira aparece e a conta zera")
fundo._presa_desde, fundo._presa_ate = None, 0.0
fundo.ver, fundo.tecla, fundo.time = originais


# ----- 3. fora das pastures: o /home breed -----

print("3. fora das pastures e o /home breed")


def ninhos_falsos(ovos):
    return [{"x": 700 + 170 * i, "y": 560, "ovo": ovo} for i, ovo in enumerate(ovos)]


class MundoFalso:
    """Onde o personagem está e o que o /home faz.

    funciona_na: o /home só teleporta a partir dessa vez (o servidor que acabou de
    reiniciar responde "Teleportando..." e não teleporta). mexendo: no spawn, 4 coisas
    cor de palha que não ficam paradas (gente passando, as letras do chat). `ordem`: os
    /home e as vendas, na ordem em que aconteceram.
    """

    def __init__(self, depois_do_home, ovos=(False,) * 4, funciona_na=1, mexendo=False,
                 lugar="spawn"):
        self.lugar, self.depois, self.ovos, self.escrito = lugar, depois_do_home, ovos, []
        self.funciona_na, self.mexendo, self.vistas = funciona_na, mexendo, 0
        self.ordem = []

    def escrever(self, texto):
        self.escrito.append(texto)
        self.ordem.append("home" if texto == coletor.VOLTAR else texto)
        if texto == coletor.VOLTAR and len(self.escrito) >= self.funciona_na:
            self.lugar = self.depois

    def achar_ninhos(self, imagem):
        self.vistas += 1
        if self.lugar == "pastures":
            return ninhos_falsos(self.ovos)
        if self.mexendo:
            return [{"x": 300 + 170 * i + 80 * (self.vistas % 2), "y": 800, "ovo": False}
                    for i in range(4)]
        return []


def novo_bot(ultimo_ovo=None, jogou_em=0.0, ligou_em=0.0, desativado=None):
    bot = coletor.Bot(False)
    bot.esperas = []
    bot.esperar = bot.esperas.append
    bot.vendedor.proxima = time.time() + 3600
    bot.vendedor.desativado = desativado  # desde quando o servidor desativou o /sts
    if ultimo_ovo is not None:
        bot.ultimo_ovo = ultimo_ovo
    bot.jogou_em = jogou_em
    bot.ligou_em = bot.esperar_desde = ligou_em  # 0: ligado há muito tempo
    return bot


class NoMundo:
    """O jogo de mentira enquanto dura o `with`: o que o bot escreve vai para o mundo, e
    os ninhos que ele vê são os do lugar em que o personagem está."""

    def __init__(self, mundo):
        self.mundo = mundo

    def __enter__(self):
        self.copias = (fundo.limpar_tela, fundo.tecla, fundo.escrever, fundo.ver,
                       visao.achar_ninhos)
        fundo.limpar_tela = lambda: True
        fundo.tecla = lambda *a, **k: None
        fundo.escrever = self.mundo.escrever
        fundo.ver = lambda: COM_MIRA
        visao.achar_ninhos = self.mundo.achar_ninhos
        return self.mundo

    def __exit__(self, *erro):
        (fundo.limpar_tela, fundo.tecla, fundo.escrever, fundo.ver,
         visao.achar_ninhos) = self.copias


def rodadas(mundo, quantas, **opcoes):
    bot = novo_bot(**opcoes)
    with NoMundo(mundo):
        motivos = [bot.rodada() for _ in range(quantas)]
    return bot, motivos


def voltar(bot, mundo):
    with NoMundo(mundo):
        return bot.tentar_voltar()


mundo = MundoFalso("pastures")
bot, motivos = rodadas(mundo, 1)
confere(mundo.escrito == [] and motivos == [None] and bot.fora_desde is not None
        and bot.voltar_agora and bot.esperas.count(11) == 1,
        "no spawn: a rodada espera o chat sair da frente (11 s), vê que está fora das "
        "pastures e não usa o /home ali dentro (quem usa é o laço)")
confere(voltar(bot, mundo) and mundo.escrito == [coletor.VOLTAR] and bot.fora_desde is None,
        "a primeira tentativa é na hora: o /home breed traz as pastures de volta")
confere(bot.vendedor.proxima > time.time() + 3000,
        "com o /sts funcionando, a volta do spawn não muda a hora da venda")
mundo = MundoFalso("pastures")
bot, motivos = rodadas(mundo, 1, desativado=time.time() - 5 * 60)
voltar(bot, mundo)
confere(mundo.escrito == [coletor.VOLTAR] and bot.vendedor.proxima <= time.time(),
        "o servidor desativou o /sts e mandou para o spawn (reiniciou): de volta, tenta "
        "vender na hora")
mundo = MundoFalso("pastures")
bot, motivos = rodadas(mundo, 3, jogou_em=time.time() - 60)
confere(not voltar(bot, mundo) and mundo.escrito == [] and motivos == [None] * 3
        and bot.fora_desde is not None,
        "você jogou há 1 min e deixou o personagem longe: não usa o /home nem para")
bot.jogou_em = time.time() - 6 * 60
confere(voltar(bot, mundo) and mundo.escrito == [coletor.VOLTAR],
        "você saiu do jogo há 6 min: usa o /home")
mundo = MundoFalso("pastures")
bot, motivos = rodadas(mundo, 3, ligou_em=time.time() - 60)
voltar(bot, mundo)
confere(mundo.escrito == [] and motivos == [None] * 3,
        "o bot ligou há 1 min, longe das pastures: ainda não usa o /home nem para")
mundo = MundoFalso("spawn", mexendo=True)
bot, motivos = rodadas(mundo, 1)
confere(not voltar(bot, mundo) and mundo.escrito == [coletor.VOLTAR]
        and bot.fora_desde is not None and bot.sem_ninhos == 1,
        "no spawn, 4 coisas cor de palha que se mexem (gente, letras do chat) não são as "
        "pastures: segue fora delas")
confere(not voltar(bot, mundo) and len(mundo.escrito) == 1,
        f"sem voltar, o próximo /home só depois de {coletor.VOLTAR_A_CADA} s (o laço tenta "
        f"depois de cada venda)")
mundo = MundoFalso("pastures")
bot = novo_bot()
bot.vendedor.falhas = 6  # o /sts não respondia (o servidor reiniciando)
with NoMundo(mundo):
    bot.rodada()
    bot.tentar_voltar()
confere(bot.vendedor.proxima <= time.time(),
        "o /sts não respondia e o bot estava no spawn: de volta, tenta vender na hora")
mundo = MundoFalso("pastures", lugar="pastures")
bot, motivos = rodadas(mundo, 1, ultimo_ovo=time.time() - 21 * 60)
confere(mundo.escrito == [coletor.VOLTAR], "21 min vendo pastures sem ovo: usa o /home")
mundo = MundoFalso("pastures", lugar="pastures")
bot, motivos = rodadas(mundo, 1, ultimo_ovo=time.time() - 5 * 60)
confere(mundo.escrito == [], "5 min sem ovo é normal: não usa o /home")

# os ovos: o ninho vazio de perto fica de fora um tempo, e ver ovo sem pegar nenhum
mundo = MundoFalso("pastures", ovos=(False, True, False, False), lugar="pastures")
bot = novo_bot()
alinhados = []
bot.alinhar = lambda i, ninhos=None: alinhados.append(i)  # None: nem viu os ninhos
bot.vazio_de_perto[1] = time.time() - 10
with NoMundo(mundo):
    bot.rodada()
    olhou = bot.ovo_novo()
confere(alinhados == [] and not olhou,
        "o ninho que de perto estava sem ovo há pouco fica de fora: a rodada não vai até "
        "ele, e a olhada entre as rodadas não o conta")
bot.vazio_de_perto[1] = time.time() - coletor.VAZIO_DE_PERTO - 1
with NoMundo(mundo):
    olhou = bot.ovo_novo()
    bot.rodada()
confere(olhou and alinhados == [1],
        f"passados {coletor.VAZIO_DE_PERTO} s, a olhada vê o ovo e a rodada vai até ele")
bot = novo_bot()
bot.alinhar = lambda i, ninhos=None: alinhados.append(i)
bot.ultimo_pego = time.time() - 21 * 60
mundo.escrito.clear()
alinhados.clear()
with NoMundo(mundo):
    bot.rodada()
confere(mundo.escrito == [coletor.VOLTAR] and alinhados == [],
        "vê ovo, mas não pega nenhum há 21 min (a câmera pode ter virado): usa o /home")
with NoMundo(MundoFalso("pastures")):
    olhou = bot.ovo_novo()
confere(olhou, "a olhada entre as rodadas não vê os 4 ninhos: começa uma rodada, que "
               "confere com calma")


# ----- 4. a caixa-preta -----

print("4. caixa-preta")
gravador.evento("teste: um passo")
gravador.saida("linha do painel\nmeia ")
gravador.saida("linha\n")
for i in range(5):
    gravador.evento(f"aperta esc {i}")
    gravador.quadro(FUNDO_JOGO)
pasta = gravador.salvar("teste: parou por <motivo>?", "resumo de teste")
eventos = (pasta / "eventos.txt").read_text(encoding="utf-8")
imagens = sorted((pasta / "imagens").glob("*.jpg"))
confere(pasta.is_dir() and "<" not in pasta.name, f"pasta da parada: {pasta.name}")
confere("teste: um passo" in eventos and "| meia linha" in eventos and "imagem 5" in eventos,
        "eventos com os passos, o painel e as imagens")
confere(len(imagens) == 5 and "aperta esc 4" in imagens[-1].name,
        f"5 imagens, com o passo anterior no nome ({imagens[-1].name if imagens else '-'})")
confere(len(list(pasta.glob("imagem inteira *.png"))) == 3, "as 3 últimas imagens sem perdas")
confere("resumo de teste" in (pasta / "resumo.txt").read_text(encoding="utf-8"), "resumo")
gravador.FOTO_A_CADA = 0.2
gravador.iniciar_fotos(lambda: FUNDO_JOGO, lambda: "estado de teste")
time.sleep(1.1)
gravador.parar_fotos()
fotos = list((SAIDA / "gravacao" / "fotos").glob("*.jpg"))
confere(len(fotos) >= 1, f"fotos periódicas: {len(fotos)} em 1 s (a cada 0,2 s no teste)")


# ----- 5. o laço: o /carteira primeiro, e o "só vender" -----

print("5. o laço: o /carteira primeiro, o só vender, a olhada e o spawn")


def laco(so_vender, segundos=1.5, olhadas=()):
    """O laço do bot por uns segundos, com as ações de mentira: o que ele fez, em ordem.
    `olhadas`: o que cada olhada entre as rodadas vê (True: ovo); depois, nada."""
    bot = coletor.Bot(False, respiro=0, so_vender=so_vender)
    feito = []
    olhadas = list(olhadas)

    def olhar():
        feito.append("olhada")
        return olhadas.pop(0) if olhadas else False

    def carteira():
        feito.append("carteira")
        bot.carteira_inicial = bot.carteira = 1000.0
        bot.proxima_carteira = time.time() + 3600

    def vender():
        feito.append("venda")
        bot.vendedor.proxima = time.time() + 3600

    bot.conferir_carteira = carteira
    bot.conferir_reinicio = lambda: setattr(bot, "proxima_uar", time.time() + 3600)
    bot.vendedor.tentar = vender
    bot.vendedor.proxima = 0.0
    bot.rodada = lambda: feito.append("coleta")
    bot.ovo_novo = olhar
    copias = (fundo.motivo_para_esperar, fundo.pausa_ao_perder_foco, fundo.soltar_tudo)
    fundo.motivo_para_esperar = lambda: None
    fundo.pausa_ao_perder_foco = lambda: False
    fundo.soltar_tudo = lambda todas=False: None
    threading.Timer(segundos, bot.parar.set).start()
    try:
        bot._executar()
    finally:
        fundo.motivo_para_esperar, fundo.pausa_ao_perder_foco, fundo.soltar_tudo = copias
    return bot, feito


# sem ler a carteira: tenta de novo em 1 min; na 3ª seguida, a cada 15 min
import carteira  # noqa: E402
bot = coletor.Bot(False)
respostas = [None, None, None, 2798178.2, 2834178.2]
copia = carteira.consultar
carteira.consultar = lambda esperar: respostas.pop(0)
esperas = []
try:
    for _ in range(5):
        antes = time.time()
        bot.conferir_carteira()
        esperas.append(round(bot.proxima_carteira - antes))
finally:
    carteira.consultar = copia
confere(esperas == [carteira.DE_NOVO, carteira.DE_NOVO, carteira.DESISTINDO, carteira.CADA,
                    carteira.CADA] and bot.carteira_inicial == 2798178.2
        and bot.carteira == 2834178.2 and bot.falhas_carteira == 0,
        f"a carteira sem ler e depois lida: esperas {esperas}, começou com "
        f"{bot.carteira_inicial}, agora {bot.carteira}")

bot, feito = laco(False)
confere(feito[:3] == ["carteira", "venda", "coleta"],
        f"o primeiro comando é o /carteira, depois a venda e a coleta ({feito})")
bot, feito = laco(True)
confere(feito == ["carteira", "venda"] and bot.estado.startswith("só vendendo"),
        f"só vender: confere a carteira e vende, sem coletar ({feito}; {bot.estado!r})")
olhar_a_cada = coletor.OLHAR
coletor.OLHAR = 0.3
try:
    bot, feito = laco(False, segundos=3, olhadas=(False, False, True))
finally:
    coletor.OLHAR = olhar_a_cada
confere(feito[:6] == ["carteira", "venda", "coleta", "olhada", "olhada", "olhada"]
        and feito[6:7] == ["coleta"] and feito.count("coleta") == 2,
        f"entre as rodadas, uma olhada a cada {coletor.OLHAR} s (0,3 s no teste); a que vê "
        f"ovo começa uma rodada na hora ({feito[:8]})")


def laco_no_spawn(mundo, segundos, venda_a_cada, voltar_a_cada):
    """O laço com o personagem fora das pastures e o tempo acelerado: uma "venda" a cada
    `venda_a_cada` s e no máximo um /home a cada `voltar_a_cada` s."""
    bot = coletor.Bot(False, respiro=0)
    bot.ligou_em = bot.esperar_desde = bot.jogou_em = 0.0  # ligado há muito tempo, sem você no jogo

    def carteira():
        bot.carteira_inicial = bot.carteira = 1000.0
        bot.proxima_carteira = time.time() + 3600

    def vender():
        mundo.ordem.append("venda")
        bot.vendedor.proxima = time.time() + venda_a_cada

    bot.conferir_carteira = carteira
    bot.conferir_reinicio = lambda: setattr(bot, "proxima_uar", time.time() + 3600)
    bot.vendedor.tentar = vender
    bot.vendedor.tem_vaga = False
    bot.vendedor.proxima = time.time() + venda_a_cada
    esperar = bot.esperar
    bot.esperar = lambda s: esperar(min(s, 0.01))
    copias = (fundo.motivo_para_esperar, fundo.pausa_ao_perder_foco, fundo.soltar_tudo,
              coletor.VOLTAR_A_CADA, coletor.FOLGA_VOLTAR, coletor.FOLGA_VENDA)
    fundo.motivo_para_esperar = lambda: None
    fundo.pausa_ao_perder_foco = lambda: False
    fundo.soltar_tudo = lambda todas=False: None
    coletor.VOLTAR_A_CADA, coletor.FOLGA_VOLTAR, coletor.FOLGA_VENDA = voltar_a_cada, 0, 0
    threading.Timer(segundos, bot.parar.set).start()
    try:
        with NoMundo(mundo):
            bot._executar()
    finally:
        (fundo.motivo_para_esperar, fundo.pausa_ao_perder_foco, fundo.soltar_tudo,
         coletor.VOLTAR_A_CADA, coletor.FOLGA_VOLTAR, coletor.FOLGA_VENDA) = copias
    return bot


# depois de reiniciar, o /home só teleporta na 3ª vez: um /home na hora e um depois de
# cada venda, até voltar
mundo = MundoFalso("pastures", funciona_na=3)
bot = laco_no_spawn(mundo, 6, venda_a_cada=0.8, voltar_a_cada=0.3)
ordem = mundo.ordem
homes = [i for i, o in enumerate(ordem) if o == "home"]
confere(len(homes) == 3 and homes[0] == 0
        and all(ordem[i - 1] == "venda" for i in homes[1:])
        and bot.fora_desde is None and ordem[homes[-1] + 1:].count("venda") >= 1,
        f"fora das pastures: o /home na hora e depois de cada venda, até voltar (na 3ª); "
        f"de volta, segue vendendo sem /home ({ordem})")
# o /sts que não abre tenta de novo em segundos: os /home não vêm junto
mundo = MundoFalso("pastures", funciona_na=999)
bot = laco_no_spawn(mundo, 4, venda_a_cada=0.05, voltar_a_cada=1.5)
homes, vendas = mundo.ordem.count("home"), mundo.ordem.count("venda")
confere(homes <= 4 / 1.5 + 1 and vendas >= 3 * homes and bot.motivo_parada is None
        and bot.fora_desde is not None,
        f"o /sts tentando de novo a cada instante: no máximo um /home a cada 1,5 s ({homes} "
        f"/home, {vendas} tentativas de venda), e o bot nunca para por estar fora "
        f"({bot.estado!r})")


# ----- 6. o /sts enquanto você joga -----

print("6. o /sts enquanto você joga")


def com_faixa_do_chat(imagem):
    """A imagem com o campo do chat aberto, como o jogo desenha: preto pela metade."""
    imagem = imagem.copy()
    t = tela.medidas(*imagem.size)
    e = t.escala
    px = imagem.load()
    for y in range((t.gui[1] - 14) * e, (t.gui[1] - 2) * e):
        for x in range(2 * e, (t.gui[0] - 2) * e):
            r, g, b = px[x, y][:3]
            px[x, y] = (r * 127 // 255, g * 127 // 255, b * 127 // 255)
    return imagem


reais = sorted((PASTA / "testes" / "amostras").glob("*.png")) + sorted(PASTA.glob("amostra_*.png"))
confundidas = [p.name for p in reais if visao.chat_aberto(Image.open(p).convert("RGB"))]
confere(not confundidas, f"nenhuma das {len(reais)} imagens reais tem o chat aberto "
        f"({confundidas})")
mundo_real = Image.open(PASTA / "amostra_mundo.png").convert("RGB")
desenhos = []
for largura, altura in ((1920, 1009), (1366, 705), (2560, 1369), (1280, 649)):
    desenhos.append(visao.chat_aberto(com_faixa_do_chat(
        mundo_real.resize((largura, altura)))))
confere(all(desenhos), f"o chat aberto desenhado é reconhecido em 4 telas ({desenhos})")


def laco_jogando(vender_jogando=True, vip=True, segundos=1.5, parado=10.0, tela_do_jogo=None,
                 vendas=(), sts_abre=True, trazer=1):
    """O laço com você no Minecraft: o que o bot fez, em ordem. `vendas`: o que cada
    ida ao /sts vende (True: vendeu, deixando vaga; False: nada para vender)."""
    bot = coletor.Bot(False, respiro=0, vip=vip, vender_jogando=vender_jogando)
    v = bot.vendedor
    feito = []
    vendas = list(vendas)

    def tentar():
        feito.append("sts")
        if not sts_abre:
            v.falhas += 1
            return None
        # vendeu: deixa vaga; sem Magikarp para vender, o time tem vagas (False) ou só
        # outros Pokémon (None: nenhuma vaga)
        resultado = vendas.pop(0) if vendas else None
        v.vendeu, v.tem_vaga = bool(resultado), resultado is not None
        v.proxima = time.time() + (3600 if v.vendeu else vendedor_sem_candidato)
        v.ultima_venda = time.time() if v.vendeu else v.ultima_venda
        return None

    def reabastecer(guardar=()):
        feito.append("pc")
        return trazer

    vendedor_sem_candidato = 0.05
    bot.conferir_carteira = lambda: feito.append("carteira")
    bot.conferir_reinicio = lambda: setattr(bot, "proxima_uar", time.time() + 3600)
    bot.rodada = lambda: feito.append("coleta")
    bot.tentar_voltar = lambda: feito.append("home")
    bot.reabastecer = reabastecer
    v.tentar = tentar
    v.proxima = 0.0
    v.ultima_venda = 0.0
    imagem = tela_do_jogo or mundo_real
    copias = (fundo.motivo_para_esperar, fundo.pausa_ao_perder_foco, fundo.soltar_tudo,
              fundo.parado_ha, fundo.ver, visao.mira_visivel, fundo.olhar)
    fundo.olhar = lambda: imagem
    fundo.motivo_para_esperar = lambda: None if fundo.com_voce() else fundo.EM_USO
    fundo.pausa_ao_perder_foco = lambda: False
    fundo.soltar_tudo = lambda todas=False: None
    fundo.parado_ha = lambda: parado
    fundo.ver = lambda: imagem
    visao.mira_visivel = lambda im: not visao.chat_aberto(im)
    threading.Timer(segundos, bot.parar.set).start()
    try:
        bot._executar()
    finally:
        (fundo.motivo_para_esperar, fundo.pausa_ao_perder_foco, fundo.soltar_tudo,
         fundo.parado_ha, fundo.ver, visao.mira_visivel, fundo.olhar) = copias
    return bot, feito


bot, feito = laco_jogando(vender_jogando=False)
confere(feito == [] and "usando o Minecraft" in bot.estado,
        f"sem a opção, com você no jogo o bot só espera ({feito}; {bot.estado!r})")
bot, feito = laco_jogando(vendas=(True,))
confere(feito == ["sts", "pc"] and bot.motivo_parada is None,
        f"com a opção e VIP: vende e traz pelo /pc, sem /carteira, coleta nem /home ({feito})")
bot, feito = laco_jogando(vip=False, vendas=(True,))
confere(feito == [] and "usando o Minecraft" in bot.estado,
        f"sem VIP, o /sts enquanto você joga não vale: só espera ({feito}; {bot.estado!r})")
bot, feito = laco_jogando(vendas=(False,))
confere(feito[:3] == ["sts", "pc", "sts"],
        f"com VIP e sem Magikarp no time, com vaga: busca no PC e volta ao /sts ({feito})")
bot, feito = laco_jogando(vendas=(False,), trazer=0)
confere(feito == ["sts", "pc"] and bot.aguardando_magikarps,
        f"com VIP e as caixas vazias: aguarda novos Magikarps ({feito}; {bot.estado!r})")
bot, feito = laco_jogando(vendas=(None,))
confere(feito == ["sts"] and bot.aguardando_magikarps,
        f"com VIP e o time cheio da exploração (nenhum Magikarp): nada vendido nem trazido, "
        f"aguarda ({feito})")
bot, feito = laco_jogando(parado=0.5, vendas=(True,))
confere(feito == [], f"você mexendo (menos de {coletor.PAUSA_SUA} s parado): não abre o "
        f"/sts ({feito})")
bot, feito = laco_jogando(tela_do_jogo=com_faixa_do_chat(mundo_real), vendas=(True,))
confere(feito == [], f"você escrevendo no chat: não abre o /sts ({feito})")
bot, feito = laco_jogando(sts_abre=False, segundos=4)
confere(feito.count("sts") == coletor.FALHAS_JOGANDO and bot.vendedor.falhas == 0
        and bot.motivo_parada is None
        and bot.proxima_com_voce - time.time() > coletor.vendedor.TENTAR_DE_NOVO - 10,
        f"o /sts que não abre com você jogando não conta para parar: depois de "
        f"{coletor.FALHAS_JOGANDO}, espera 3 min ({feito})")

# a venda que você faz à mão: a confirmação do /sts aberta (sem o bot) e depois fechada
import vendedor  # noqa: E402
CONFIRMACAO = Image.open(PASTA / "testes" / "amostras" / "sts_confirmacao.png").convert("RGB")
confere(vendedor.confirmacao_aberta(CONFIRMACAO) and not vendedor.confirmacao_aberta(STS)
        and not vendedor.confirmacao_aberta(mundo_real),
        "a confirmação do /sts é reconhecida só pela imagem (e o /sts normal e o mundo, não)")
bot = coletor.Bot(False, respiro=0, vender_jogando=True)
v = bot.vendedor
v.ultima_venda = time.time() - 100
bot.vigiar_venda_sua(CONFIRMACAO)
bot.vigiar_venda_sua(CONFIRMACAO)
vista = bot.confirmacao_sua
bot.vigiar_venda_sua(mundo_real)
confere(vista and abs(v.ultima_venda - vista) < 0.01 and bot.trazer_na_pausa
        and bot.vendas_suas == 1 and v.liberada() > time.time() + 100,
        "a sua venda à mão: o bot segue o ritmo dela (a próxima 2:05 depois) e traz outro "
        "Magikarp pelo /pc")
bot.vigiar_venda_sua(CONFIRMACAO)
bot.vigiar_venda_sua(mundo_real)
confere(bot.vendas_suas == 1, "a confirmação de novo logo depois de uma venda: não conta")
feito = []
copias = (fundo.parado_ha, fundo.ver, visao.mira_visivel)
fundo.parado_ha, fundo.ver, visao.mira_visivel = (lambda: 10.0), (lambda: mundo_real), (lambda im: True)
bot.reabastecer = lambda guardar=(): feito.append("pc") or 1
v.tentar = lambda: feito.append("sts")
try:
    bot.vender_com_voce()
    bot.vender_com_voce()
finally:
    fundo.parado_ha, fundo.ver, visao.mira_visivel = copias
confere(feito == ["pc"] and not bot.trazer_na_pausa,
        f"numa pausa sua, traz pelo /pc o Magikarp da sua venda, uma vez, sem abrir o /sts "
        f"antes da hora ({feito})")
# a recusa do /sts com você jogando (uma venda sua que o bot não viu) não conta para parar
bot = coletor.Bot(False, respiro=0, vender_jogando=True)
v = bot.vendedor


def recusada():
    v.nao_confirmadas += 1
    v.vendeu = v.tem_vaga = False
    return None


v.tentar = recusada
bot._vender_com_voce()
confere(v.nao_confirmadas == 0, "com você jogando, a venda recusada não conta para parar")

# limpar_tela com você no jogo: sem mira e sem menu do bot, nada de Esc; a pausa é sua
teclas = []
copias = (fundo.ver, fundo.tecla, visao.mira_visivel)
fundo.tecla = lambda nome, segundos=0.05: teclas.append(nome)
visao.mira_visivel = lambda im: False
try:
    with fundo.mesmo_com_voce():
        fundo.ver = lambda: mundo_real
        limpa = fundo.limpar_tela()
        fundo.ver = lambda: STS
        try:
            fundo._fechar_menus()
        except fundo.Indisponivel:
            pass
        pausa_sua = False
        fundo.ver = lambda: tela_desenhada(1920, 1009, 4, "pausa")
        try:
            fundo.limpar_tela()
        except fundo.Indisponivel as erro:
            pausa_sua = "pausa" in str(erro)
finally:
    fundo.ver, fundo.tecla, visao.mira_visivel = copias
confere(limpa and teclas.count("esc") >= 1 and teclas[0] == "esc" and pausa_sua
        and not fundo.com_voce(),
        f"com você no jogo, limpar_tela só aperta Esc no /sts do bot ({teclas}) e não fecha "
        "a sua pausa")


# ----- 7. o aviso na tela, a pausa e o teste da configuração -----

print("7. o aviso na tela, a pausa e o teste da configuração")
import pc  # noqa: E402
import vendedor  # noqa: E402

# o aviso: uns segundos antes, a contagem; na hora, "Hora do /sts"; vendendo, outro;
# depois, nenhum
bot = coletor.Bot(False, respiro=0, vender_jogando=True)
v = bot.vendedor
avisos = []
copias = (fundo.parado_ha, fundo.ver, visao.mira_visivel)
fundo.parado_ha = lambda: 0.0
try:
    v.ultima_venda = time.time() - vendedor.ESPERA_VENDA + 30
    v.proxima = 0.0
    bot.vender_com_voce()
    avisos.append(bot.aviso)
    v.ultima_venda = time.time() - vendedor.ESPERA_VENDA + 3.5
    bot.vender_com_voce()
    avisos.append(bot.aviso)
    v.ultima_venda = time.time() - vendedor.ESPERA_VENDA - 1
    bot.vender_com_voce()  # na hora, com você mexendo
    avisos.append(bot.aviso)
    fundo.parado_ha = lambda: 10.0
    fundo.ver = lambda: mundo_real
    visao.mira_visivel = lambda im: True
    durante = []

    def tentar():
        durante.append(bot.aviso)
        v.vendeu = v.tem_vaga = True
        v.proxima = time.time() + 3600
        return None

    v.tentar = tentar
    bot.reabastecer = lambda guardar=(): 1
    bot.vender_com_voce()
    avisos.append(bot.aviso)
finally:
    fundo.parado_ha, fundo.ver, visao.mira_visivel = copias
confere(avisos[0] is None and avisos[1][0] == "/sts em 4 s" and avisos[2][0] == "Hora do /sts"
        and durante == [None] and avisos[3] is None,
        f"o aviso na tela: nada a 30 s, a contagem a {coletor.AVISO_ANTES} s, 'Hora do "
        f"/sts' com você mexendo; vendendo e depois, nenhum (a janela não se mexe na venda) ({avisos}; {durante})")

# com você jogando, nenhuma dica reconhecida (a dica que não apareceu): tenta de novo em
# 20 s antes de concluir que o time não tem Magikarp
bot = coletor.Bot(False, respiro=0, vip=False, vender_jogando=True)
v = bot.vendedor


def sem_dica():
    v.vendeu = v.tem_vaga = False
    v.nao_lidos = 5
    return None


v.tentar = sem_dica
bot._vender_com_voce()
primeira = (bot.aguardando_magikarps, round(bot.proxima_com_voce - time.time()))
bot._vender_com_voce()
segunda = (bot.aguardando_magikarps, round(bot.proxima_com_voce - time.time()))
confere(primeira == (False, 20) and segunda == (True, coletor.SEM_MAGIKARP_JOGANDO),
        f"nenhuma dica reconhecida jogando: de novo em 20 s ({primeira}); na 2ª, aguarda "
        f"novos Magikarps ({segunda})")

# a pausa: com o bot pausado, o laço não faz nada (nem com você fora do jogo); retomado,
# volta a vender
bot, feito = None, []


def laco_pausado(retomar_em=None, segundos=1.5):
    bot = coletor.Bot(False, respiro=0)
    feito = []
    bot.conferir_carteira = lambda: feito.append("carteira")
    bot.conferir_reinicio = lambda: setattr(bot, "proxima_uar", time.time() + 3600)
    bot.rodada = lambda: feito.append("coleta")

    def vender():
        feito.append("venda")
        bot.vendedor.proxima = time.time() + 3600

    bot.vendedor.tentar = vender
    bot.vendedor.proxima = 0.0
    bot.carteira_inicial = 1.0
    bot.proxima_carteira = time.time() + 3600
    bot.pausar()
    copias = (fundo.motivo_para_esperar, fundo.pausa_ao_perder_foco, fundo.soltar_tudo)
    fundo.motivo_para_esperar = lambda: None
    fundo.pausa_ao_perder_foco = lambda: False
    fundo.soltar_tudo = lambda todas=False: None
    if retomar_em is not None:
        threading.Timer(retomar_em, bot.retomar).start()
    threading.Timer(segundos, bot.parar.set).start()
    try:
        bot._executar()
    finally:
        fundo.motivo_para_esperar, fundo.pausa_ao_perder_foco, fundo.soltar_tudo = copias
    return bot, feito


bot, feito = laco_pausado()
confere(feito == [] and bot.estado.startswith("esperando: pausado por você até"),
        f"pausado: nada de venda, coleta nem /carteira ({feito}; {bot.estado!r})")
bot, feito = laco_pausado(retomar_em=0.5, segundos=3.5)
confere(feito[:1] == ["venda"] and not bot.pausado(),
        f"retomado, volta a vender ({feito})")

# o teste da configuração sem o Minecraft aberto: um item a corrigir, e mais nada
bot = coletor.Bot(False)
copia = fundo._janela
fundo._janela = lambda: None
try:
    erros = bot.testar_configuracao()
finally:
    fundo._janela = copia
confere(erros == 1, f"testar a configuração sem o jogo: 1 item a corrigir ({erros})")

# com tudo certo: confere as pastures, o /sts e o PC (contando os Magikarps de cada caixa
# de pegar), sem vender, trazer nem guardar nada
pc_magikarp = Image.open(PASTA / "testes" / "amostras" / "pc_magikarp.png").convert("RGB")
bot = coletor.Bot(False, caixas=pc.Caixas(ativas=(1, 2), guardar=4))
feito = []
copias = (fundo._janela, fundo.descricao_do_jogo, fundo.motivo_para_esperar,
          fundo.pausa_ao_perder_foco, fundo.tamanho, fundo.limpar_tela, fundo.tecla,
          fundo.escrever, fundo.ver, vendedor.tela_sts, pc.ir_para, pc._fechar,
          tela.arquivo_opcoes)
fundo._janela = lambda: 1
fundo.descricao_do_jogo = lambda: "o jogo de mentira"
fundo.motivo_para_esperar = lambda: None
fundo.pausa_ao_perder_foco = lambda: False
fundo.tamanho = lambda: (1920, 1009)
fundo.limpar_tela = lambda: True
fundo.tecla = lambda nome, segundos=0.05: feito.append(nome)
fundo.escrever = lambda texto: feito.append(texto)
fundo.ver = lambda: mundo_real
vendedor.tela_sts = lambda imagem: True
pc.ir_para = lambda alvo, imagem, caixas=None: feito.append(f"caixa {alvo}") or pc_magikarp
pc._fechar = lambda: feito.append("fecha o PC")
tela.arquivo_opcoes = lambda: "options.txt"
bot.olhar_pastures = lambda: (mundo_real, [{}] * 4)
bot.abrir_pc = lambda: feito.append("abre o PC") or pc_magikarp
bot.vendedor.tentar = lambda: feito.append("VENDEU")
pc.estoque.clear()
try:
    erros = bot.testar_configuracao()
finally:
    (fundo._janela, fundo.descricao_do_jogo, fundo.motivo_para_esperar,
     fundo.pausa_ao_perder_foco, fundo.tamanho, fundo.limpar_tela, fundo.tecla,
     fundo.escrever, fundo.ver, vendedor.tela_sts, pc.ir_para, pc._fechar,
     tela.arquivo_opcoes) = copias
confere(erros == 0 and "/sts" in feito and "VENDEU" not in feito
        and [f for f in feito if f.startswith("caixa")] == ["caixa 1", "caixa 2", "caixa 4"]
        and feito[-1] == "fecha o PC" and pc.estoque == {1: 21, 2: 21},
        f"testar a configuração com tudo certo: o /sts, o PC e as caixas 1, 2 e a de "
        f"guardar, contando os Magikarps ({pc.estoque}), sem vender ({feito})")
pc.estoque.clear()

import tempfile  # noqa: E402

# a limpeza ao ligar: as imagens da depuração e as paradas com mais de 7 dias vão embora
import os  # noqa: E402
limpeza = Path(tempfile.mkdtemp(prefix="carsex_limpeza_"))
gravacao_real = gravador.PASTA
gravador.usar_pasta(limpeza / "gravacao")
velho = time.time() - 8 * 86400
for nome in ("velha.png", "nova.png"):
    (limpeza / "depuracao").mkdir(exist_ok=True)
    (limpeza / "depuracao" / nome).write_bytes(b"x" * 1000)
for nome in ("2026-12-01 parada velha", "2026-12-19 parada nova"):
    (gravador.PARADAS / nome).mkdir(parents=True)
    (gravador.PARADAS / nome / "resumo.txt").write_text("x")
os.utime(limpeza / "depuracao" / "velha.png", (velho, velho))
os.utime(gravador.PARADAS / "2026-12-01 parada velha", (velho, velho))
try:
    feito = gravador.limpar_antigos(limpeza / "depuracao")
    sobrou = sorted(p.name for p in (limpeza / "depuracao").iterdir()) + sorted(
        p.name for p in gravador.PARADAS.iterdir())
finally:
    gravador.usar_pasta(gravacao_real)
    shutil.rmtree(limpeza, ignore_errors=True)
confere(feito[:2] == (1, 1) and sobrou == ["nova.png", "2026-12-19 parada nova"],
        f"ao ligar, apaga a depuração e as paradas com mais de 7 dias ({feito}; sobrou {sobrou})")

# o reinício do servidor: o /uar tempo anotado em reinicios.csv (num arquivo de teste), a
# próxima leitura (mais perto, mais vezes) e o que os reinícios anotados mostram
pasta = Path(tempfile.mkdtemp(prefix="carsex_reinicio_"))
arquivo_real = reinicio.ARQUIVO
reinicio.ARQUIVO = pasta / "reinicios.csv"
consultar_real = reinicio.consultar
try:
    bot = coletor.Bot(False, respiro=0)
    respostas = [(6 * 3600 + 2 * 60 + 28, 3600 + 25 * 60 + 49), None, (20 * 60, 5 * 3600)]
    reinicio.consultar = lambda esperar=None: respostas.pop(0)
    agora = time.time()
    bot.conferir_reinicio()
    longe = (round((bot.reinicio_em - agora) / 60), round((bot.proxima_uar - agora) / 60))
    bot.conferir_reinicio()
    sem_ler = (bot.falhas_uar, round((bot.proxima_uar - time.time()) / 60))
    bot.conferir_reinicio()
    perto = round((bot.proxima_uar - time.time()) / 60)
    bot.notar_reinicio("sts desativado")
    anotadas = [evento for _, evento, _, _ in reinicio.linhas()]
    confere(longe == (362, 30) and sem_ler == (1, 5) and perto == 5
            and anotadas == ["uar", "uar", "sts desativado"],
            f"o /uar tempo: o reinício às +6h, a próxima leitura em 30 min ({longe}); sem "
            f"ler, de novo em 5 min ({sem_ler}); perto do reinício, a cada 5 min ({perto}); "
            f"tudo anotado ({anotadas})")
    # reinícios de dias diferentes, às 04:00 e às 16:00: um intervalo fixo de 12 h
    reinicio.ARQUIVO.unlink()
    base = time.mktime(time.strptime("18/12/2026 04:00:00", "%d/%m/%Y %H:%M:%S"))
    for k in range(4):
        reinicio.anotar("uar", base + (k + 1) * 12 * 3600, base + k * 12 * 3600,
                        quando=base + k * 12 * 3600 + 3600)
    texto = reinicio.estimativa()
    confere(len(reinicio.reinicios()) == 5 and "18/12 04:00" in texto and "12h" in texto
            and "parece fixo" in texto,
            f"os reinícios anotados: os horários e o intervalo ({texto})")
finally:
    reinicio.consultar = consultar_real
    reinicio.ARQUIVO = arquivo_real
    shutil.rmtree(pasta, ignore_errors=True)

print()
print("TUDO CERTO" if not falhas else f"{len(falhas)} FALHA(S)")
sys.exit(1 if falhas else 0)
