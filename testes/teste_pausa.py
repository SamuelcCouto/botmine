"""Testes do menu de pausa, do /home breed e da caixa-preta, com um jogo de mentira.

1. O menu de pausa (e as telas de desconectado, morte e inicial) desenhado com cada
   fonte que o bot conhece, em várias telas e escalas, em inglês e em português, é
   reconhecido; nenhuma imagem real do jogo é confundida com ele.
2. limpar_tela: sem mira e sem menu, o Esc abre a pausa e outro Esc a fecha; a pausa
   que volta sozinha e as telas fora do jogo param o bot com o motivo certo. Uma tela
   que o Esc não fecha (o jogo carregando) faz o bot esperar e tentar de novo; ele só
   desiste depois de 5 min.
3. A rodada usa o /home breed quando não vê as pastures, e depois de 20 min sem ovo.
   Depois de reiniciar, o servidor demora para o /home funcionar: o bot insiste (4
   coisas cor de palha que se mexem não contam como as pastures) e, sem a opção de
   seguir só vendendo, só para depois de mais de 1 hora. Com o /sts desativado pelo
   servidor (antes de reiniciar), de volta do spawn o bot tenta vender na hora.
4. A caixa-preta grava os eventos, as imagens e a pasta da parada.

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
confere(resultado == fundo.PAUSA_VOLTA, f"a pausa volta sozinha: para e explica o F3+P")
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


# ----- 3. /home breed -----

print("3. /home breed")


def ninhos_falsos(ovos):
    return [{"x": 700 + 170 * i, "y": 560, "ovo": ovo} for i, ovo in enumerate(ovos)]


class MundoFalso:
    """Onde o personagem está e o que o /home faz.

    funciona_na: o /home só teleporta a partir dessa vez (o servidor que acabou de
    reiniciar responde "Teleportando..." e não teleporta). mexendo: no spawn, 4 coisas
    cor de palha que não ficam paradas (gente passando, as letras do chat).
    """

    def __init__(self, depois_do_home, ovos=(False,) * 4, funciona_na=1, mexendo=False):
        self.lugar, self.depois, self.ovos, self.escrito = "spawn", depois_do_home, ovos, []
        self.funciona_na, self.mexendo, self.vistas = funciona_na, mexendo, 0

    def escrever(self, texto):
        self.escrito.append(texto)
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


def novo_bot(opcao=False, ultimo_ovo=None, jogou_em=0.0, ligou_em=0.0, desativado=None):
    bot = coletor.Bot(False, vender_sem_pastures=opcao)
    bot.esperas, bot.intervalos = [], []
    bot.esperar = bot.esperas.append
    bot.vendedor.proxima = time.time() + 3600
    bot.vendedor.desativado = desativado  # desde quando o servidor desativou o /sts
    if ultimo_ovo is not None:
        bot.ultimo_ovo = ultimo_ovo
    bot.jogou_em = jogou_em
    bot.ligou_em = ligou_em  # 0: ligado há muito tempo
    return bot


def rodar(bot, mundo, quantas):
    """As rodadas do bot nesse mundo. Depois de cada uma, anota em bot.intervalos em
    quanto tempo viria a próxima."""
    copias = (fundo.limpar_tela, fundo.tecla, fundo.escrever, fundo.ver, visao.achar_ninhos)
    fundo.limpar_tela = lambda: True
    fundo.tecla = lambda *a, **k: None
    fundo.escrever = mundo.escrever
    fundo.ver = lambda: COM_MIRA
    visao.achar_ninhos = mundo.achar_ninhos
    try:
        motivos = []
        for _ in range(quantas):
            motivos.append(bot.rodada())
            bot.intervalos.append(bot.ate_a_proxima())
        return motivos
    finally:
        fundo.limpar_tela, fundo.tecla, fundo.escrever, fundo.ver, visao.achar_ninhos = copias


def rodadas(mundo, quantas, **opcoes):
    bot = novo_bot(**opcoes)
    return bot, rodar(bot, mundo, quantas)


mundo = MundoFalso("pastures")
bot, motivos = rodadas(mundo, 1)
confere(mundo.escrito == [coletor.VOLTAR] and motivos == [None] and bot.sem_ninhos == 0,
        f"no spawn: usa o {coletor.VOLTAR} e volta a ver as pastures ({mundo.escrito})")
confere(bot.vendedor.proxima > time.time() + 3000,
        "com o /sts funcionando, a volta do spawn não muda a hora da venda")
mundo = MundoFalso("pastures")
bot, motivos = rodadas(mundo, 1, desativado=time.time() - 5 * 60)
confere(mundo.escrito == [coletor.VOLTAR] and bot.vendedor.proxima <= time.time(),
        "o servidor desativou o /sts e mandou para o spawn (reiniciou): de volta, tenta "
        "vender na hora")
mundo = MundoFalso("pastures")
bot, motivos = rodadas(mundo, 3, jogou_em=time.time() - 60)
confere(mundo.escrito == [] and motivos == [None] * 3 and bot.sem_ninhos == 0,
        "você jogou há 1 min e deixou o personagem longe: não usa o /home nem para")
mundo = MundoFalso("pastures")
bot, motivos = rodadas(mundo, 1, jogou_em=time.time() - 6 * 60)
confere(mundo.escrito == [coletor.VOLTAR], "você saiu do jogo há 6 min: usa o /home")
mundo = MundoFalso("pastures")
bot, motivos = rodadas(mundo, 3, ligou_em=time.time() - 60)
confere(mundo.escrito == [] and motivos == [None] * 3,
        "o bot ligou há 1 min, longe das pastures: ainda não usa o /home nem para")
mundo = MundoFalso("pastures", funciona_na=5)
bot, motivos = rodadas(mundo, 5)
confere(len(mundo.escrito) == 5 and motivos == [None] * 5 and bot.sem_ninhos == 0
        and bot.intervalos == [coletor.INSISTIR] * 4 + [coletor.INTERVALO]
        and bot.esperas.count(11) == 1,
        f"depois de reiniciar, o /home só teleporta na 5ª vez: insiste a cada "
        f"{coletor.INSISTIR} s (sem esperar o chat de novo) e volta a coletar "
        f"({len(mundo.escrito)} /home, intervalos {bot.intervalos})")
mundo = MundoFalso("spawn", mexendo=True)
bot, motivos = rodadas(mundo, 1)
confere(mundo.escrito == [coletor.VOLTAR] and bot.sem_ninhos == 1,
        "no spawn, 4 coisas cor de palha que se mexem (gente, letras do chat) não são as "
        "pastures: insiste no /home")
mundo = MundoFalso("spawn")
bot, motivos = rodadas(mundo, coletor.DESISTIR)
pausas = sum(bot.intervalos[:-1])
confere(motivos[:-1] == [None] * (coletor.DESISTIR - 1) and bool(motivos[-1])
        and coletor.VOLTAR in motivos[-1] and len(mundo.escrito) == coletor.DESISTIR
        and pausas >= 3600,
        f"o /home não adianta, sem a opção: insiste {coletor.DESISTIR} vezes ({pausas / 60:.0f} "
        f"min só de pausas) e só então para ({motivos[-1]!r})")
confere(bot.intervalos[0] == coletor.INSISTIR
        and bot.intervalos[coletor.TENTATIVAS_SEGUIDAS] == coletor.INSISTIR_DEPOIS,
        f"tenta a cada {coletor.INSISTIR} s nas primeiras {coletor.TENTATIVAS_SEGUIDAS} vezes e "
        f"depois a cada {coletor.INSISTIR_DEPOIS // 60} min")
mundo = MundoFalso("spawn")
bot, motivos = rodadas(mundo, coletor.DESISTIR + 5, opcao=True)
confere(motivos == [None] * (coletor.DESISTIR + 5),
        "o /home não adianta, com a opção: nunca para (segue vendendo e tentando)")
bot.jogou_em = time.time() - 60
rodar(bot, mundo, 1)
confere(bot.sem_ninhos <= 1, f"você jogou no meio: a conta das tentativas recomeça "
        f"({bot.sem_ninhos})")
mundo = MundoFalso("pastures")
bot = novo_bot()
bot.vendedor.falhas = 6  # o /sts não respondia (o servidor reiniciando)
rodar(bot, mundo, 1)
confere(bot.vendedor.proxima <= time.time(),
        "o /sts não respondia e o bot estava no spawn: de volta, tenta vender na hora")
mundo = MundoFalso("pastures")
mundo.lugar = "pastures"
bot, motivos = rodadas(mundo, 1, ultimo_ovo=time.time() - 21 * 60)
confere(mundo.escrito == [coletor.VOLTAR], "21 min vendo pastures sem ovo: usa o /home")
mundo = MundoFalso("pastures")
mundo.lugar = "pastures"
bot, motivos = rodadas(mundo, 1, ultimo_ovo=time.time() - 5 * 60)
confere(mundo.escrito == [], "5 min sem ovo é normal: não usa o /home")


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

print("5. o laço: o /carteira primeiro e o só vender")


def laco(so_vender, segundos=1.5):
    """O laço do bot por uns segundos, com as ações de mentira: o que ele fez, em ordem."""
    bot = coletor.Bot(False, respiro=0, so_vender=so_vender)
    feito = []

    def carteira():
        feito.append("carteira")
        bot.carteira_inicial = bot.carteira = 1000.0
        bot.proxima_carteira = time.time() + 3600

    def vender():
        feito.append("venda")
        bot.vendedor.proxima = time.time() + 3600

    bot.conferir_carteira = carteira
    bot.vendedor.tentar = vender
    bot.vendedor.proxima = 0.0
    bot.rodada = lambda: feito.append("coleta")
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

print()
print("TUDO CERTO" if not falhas else f"{len(falhas)} FALHA(S)")
sys.exit(1 if falhas else 0)
