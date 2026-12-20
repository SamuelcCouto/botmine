"""Venda no /sts e as contas do dinheiro ganho (vendas.csv e sessoes.csv).

As posições foram medidas na tela de referência (área do jogo 1920x1009,
interface 4) e tela.py as converte para a tela atual. O jogo pode estar em
segundo plano.
"""

import bisect
import csv
import threading
import time

import fundo
import lugares
import tela
import visao
from leitor import ler_dica, no_chat
from regras import motivo_para_ficar, pode_vender

ARQUIVO_VENDAS = lugares.DADOS / "vendas.csv"
# uma linha por vez que o bot ficou ligado vendendo: o painel mostra a anterior
ARQUIVO_SESSOES = lugares.DADOS / "sessoes.csv"
DEPURACAO = lugares.DADOS / "depuracao"
ESPERA_VENDA = 125      # do V ao próximo clique no Pokémon: os 2 min do /sts + 5 s
ANTECEDENCIA = 10       # abre o /sts antes, escolhe, e espera a hora de clicar
ESPERA_SEM_CANDIDATO = 60
# com o /sts desativado pelo servidor, ou sem abrir 5 vezes seguidas, tenta de novo
# depois disso; sem abrir FALHAS_DEMAIS vezes (mais de 1 hora), o bot para
TENTAR_DE_NOVO = 3 * 60
FALHAS_DEMAIS = 25
# o que o servidor responde quando desativa o /sts (um pouco antes de reiniciar, quando
# manda todos para o spawn): "O comando /sts está desativado no momento." O "á" não está
# nas fontes que o bot conhece: procura os dois pedaços sem acento (numa linha do chat
# ou, com o chat estreito, em duas)
DESATIVADO = ("O comando /sts est", "desativado no momento")
# com menos de 1,5 pixel da tela por pixel de fonte do chat, o bot pode não ler o chat
MENOR_LETRA = 1.5

# posições no /sts, medidas na tela de referência
Y_PARTY = 344
X_PARTY = {1: 744, 2: 815, 3: 886, 4: 1031, 5: 1102, 6: 1174}
CONFIRMAR = (815, 344)  # o V da confirmação
ESCOLHIDO = (959, 353)  # o Pokémon no meio da confirmação
PARADO = (959, 777)
BARRAS_VERDES = [(597, 262), (597, 477), (597, 677), (1321, 262)]


def apontar(x, y):
    fundo.mover(x - 2, y)
    time.sleep(0.05)
    fundo.mover(x, y)


def com_insistencia(funcao):
    """Repete por uns segundos se o arquivo estiver ocupado (o OneDrive sincronizando)."""
    for tentativa in range(10):
        try:
            return funcao()
        except PermissionError:
            if tentativa == 9:
                raise
            time.sleep(0.5)


def no_sts(ponto):
    """Um ponto do /sts, medido na tela de referência, na tela atual."""
    return tela.medidas(*fundo.tamanho()).no_menu(*ponto, tela.STS)


def dica_em(x, y):
    """Passa o cursor do jogo em (x, y) e lê a dica que aparece à direita."""
    for _ in range(5):
        antes = fundo.seu_mouse()
        apontar(x, y)
        mexeu = False
        for _ in range(6):  # os 0,6 s da dica aparecer, de olho no seu mouse
            time.sleep(0.1)
            agora = fundo.seu_mouse()
            mexeu = mexeu or fundo.mouse_passou(antes, agora)
            antes = agora
        # o cursor de novo no slot, colado à imagem: com o jogo em foco (o /sts enquanto
        # você joga), o Windows pode devolver ao jogo a posição do seu mouse de verdade
        # (quando uma janela se mexe por cima dele, por exemplo), e a dica sumiria
        fundo.mover(x, y)
        time.sleep(0.12)
        imagem = fundo.ver()
        if not (mexeu or fundo.mouse_passou(antes, fundo.seu_mouse())):
            break
        # o seu mouse passou pelo jogo e levou o cursor: a dica pode ser de outro slot
    else:
        raise fundo.Indisponivel(fundo.SEU_MOUSE)
    t = tela.medidas(*imagem.size)
    e = t.escala
    # a dica sai 12 pixels de interface à direita do cursor; numa tela estreita
    # em que ela não caiba, o jogo a põe à esquerda
    esquerda = x if x // e + 12 + 140 <= t.gui[0] else max(0, x - (24 + 140) * e)
    imagem = imagem.crop((esquerda, y - 25 * e, x + 140 * e, y + 130 * e))
    dica = ler_dica(imagem, e)
    if not (dica["vazio"] or dica["magikarp"]):
        # guarda o que foi visto, para descobrir por que não reconheceu
        try:
            DEPURACAO.mkdir(exist_ok=True)
            imagem.save(DEPURACAO / f"x{x}.png")
        except OSError:
            pass
    return dica


def tela_sts(imagem):
    """O /sts tem barras verdes dos lados; o chat e os outros menus não."""
    def verde(p):
        return p[1] > 150 and p[0] < 140 and p[2] < 100
    t = tela.medidas(*imagem.size)
    barras = [t.no_menu(x, y, tela.STS) for x, y in BARRAS_VERDES]
    return sum(any(verde(imagem.getpixel((x + t.pixels(d), y))) for d in range(-8, 9, 2))
               for x, y in barras) >= 3


def confirmacao_aberta(imagem):
    """True se o /sts está na confirmação da venda (o botão cinza do V no lugar do time).
    Só olha a imagem: o bot a usa para perceber uma venda que você faz à mão."""
    if not tela_sts(imagem):
        return False
    t = tela.medidas(*imagem.size)
    x, y = t.no_menu(*CONFIRMAR, tela.STS)
    total = cinzas = 0
    for dx in range(-24, 25, 3):
        for dy in range(-24, 25, 3):
            r, g, b = imagem.getpixel((x + t.pixels(dx), y + t.pixels(dy)))[:3]
            total += 1
            # o botão: cinza puro (o fundo 139, a sombra 102, a borda 46); o time, no
            # mesmo lugar, tem o fundo azul e os ícones coloridos
            cinzas += abs(r - g) <= 4 and abs(g - b) <= 4 and 30 <= r <= 210
    return cinzas >= total * 0.45


def recorte_do_chat(imagem):
    """(o pedaço da tela com as últimas linhas do chat, os pixels da tela por pixel de
    fonte nele), ou None se o texto do chat for pequeno demais para ler (o bot avisa
    ao ligar)."""
    largura, altura = imagem.size
    g = tela.medidas(largura, altura).escala
    # o texto do chat tem o tamanho da interface vezes o "Chat Text Size" das opções
    s = g * tela._numero(tela.opcoes().get("chatScale"), 1.0)
    if s < MENOR_LETRA:
        return None
    # o chat fica embaixo, à esquerda: a última linha logo acima da barra de vida
    recorte = imagem.crop((0, max(0, int(altura - 40 * g - 110 * s)),
                           min(largura, 340 * g), max(1, altura - 36 * g)))
    return recorte, s


def sts_desativado(imagem):
    """True se o chat mostra que o servidor desativou o /sts."""
    chat = recorte_do_chat(imagem)
    return chat is not None and no_chat(chat[0], DESATIVADO, chat[1])


def aviso_do_chat(escala):
    """Por que o bot pode não conseguir ler o chat nesta escala da interface, ou None.

    Sem ler o chat, ele não percebe quando o servidor desativa o /sts: conta como o
    /sts que não abriu, que para o bot na 5ª vez seguida (se ainda não abriu nesta
    ligada) ou na 25ª (se já abriu: tenta a cada 3 min).
    """
    o = tela.opcoes()
    if o.get("chatVisibility", "0").strip() == "2":
        return "o chat está escondido (Options > Chat Settings > Chat: Hidden)"
    # o texto do chat fica branco puro só com a opacidade em 100%, o padrão
    if tela._numero(o.get("chatOpacity"), 1.0) < 1.0:
        return ("a opacidade do chat está abaixo de 100% (Options > Chat Settings > "
                "Chat Text Opacity)")
    if escala * tela._numero(o.get("chatScale"), 1.0) < MENOR_LETRA:
        return ("o texto do chat está pequeno demais (Options > Chat Settings > "
                "Chat Text Size)")
    return None


def _ler_vendas():
    if not ARQUIVO_VENDAS.exists():
        return []
    def ler():
        with ARQUIVO_VENDAS.open(encoding="utf-8") as f:
            return list(csv.DictReader(f))
    return com_insistencia(ler)


def _ultima_venda_registrada():
    """Momento da última venda em vendas.csv (0 se não houver)."""
    try:
        linhas = _ler_vendas()
    except OSError:
        return time.time()  # sem conseguir ler, conta como venda agora: espera os 2:05
    if not linhas:
        return 0.0
    try:
        # o arquivo guarda só os segundos inteiros: +1 para não confirmar antes da hora
        return time.mktime(time.strptime(linhas[-1]["quando"], "%Y-%m-%d %H:%M:%S")) + 1
    except (IndexError, KeyError, ValueError):
        return 0.0


def total_registrado():
    """(vendas, dinheiro) de todas as vendas em vendas.csv."""
    precos = [int(linha["preco"]) for linha in _ler_vendas()]
    return len(precos), sum(precos)


def _texto_da_hora(momento):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(momento))


def _momento(texto):
    return time.mktime(time.strptime(texto, "%Y-%m-%d %H:%M:%S"))


COLUNAS_SESSOES = ["inicio", "fim", "vendas", "moedas", "ovos", "carteira_inicio",
                   "carteira_fim"]


def registrar_sessao(inicio, fim, vendas, moedas, ovos, carteira_inicio=None,
                     carteira_fim=None):
    """Anota em sessoes.csv uma vez que o bot ficou ligado (de `inicio` a `fim`), com a
    carteira (o /carteira) na primeira e na última leitura, se leu."""
    def gravar():
        novo = not ARQUIVO_SESSOES.exists()
        with ARQUIVO_SESSOES.open("a", newline="", encoding="utf-8") as f:
            escritor = csv.writer(f)
            if novo:
                escritor.writerow(COLUNAS_SESSOES)
            escritor.writerow([_texto_da_hora(inicio), _texto_da_hora(fim), vendas, moedas,
                               ovos, "" if carteira_inicio is None else carteira_inicio,
                               "" if carteira_fim is None else carteira_fim])
    try:
        com_insistencia(gravar)
    except OSError as erro:
        print(f"  AVISO: não consegui anotar esta sessão no sessoes.csv ({erro})")


def sessoes():
    """As vezes que o bot ficou ligado, da mais antiga para a mais nova:
    [{"inicio", "fim" (momentos), "vendas", "moedas", "ovos", "carteira_inicio",
    "carteira_fim" (None se não leu)}].

    Lê as colunas pela posição: até a v3, o arquivo começava com um cabeçalho sem as
    colunas da carteira, e as linhas novas as acrescentam no fim.
    """
    if not ARQUIVO_SESSOES.exists():
        return []
    def ler():
        with ARQUIVO_SESSOES.open(encoding="utf-8") as f:
            return list(csv.reader(f))[1:]

    def numero(partes, i):
        return float(partes[i]) if len(partes) > i and partes[i] else None
    lidas = []
    for partes in com_insistencia(ler):
        try:
            lidas.append({"inicio": _momento(partes[0]), "fim": _momento(partes[1]),
                          "vendas": int(partes[2]), "moedas": int(partes[3]),
                          "ovos": int(partes[4]) if len(partes) > 4 and partes[4] else 0,
                          "carteira_inicio": numero(partes, 5),
                          "carteira_fim": numero(partes, 6)})
        except (IndexError, TypeError, ValueError):
            continue  # uma linha estragada não atrapalha as outras
    return lidas


class Contas:
    """As vendas do vendas.csv, para as contas do painel (total, hoje, última hora).

    Lê o arquivo aos poucos: a cada atualizar(), só as linhas que entraram desde a
    última vez. Se o arquivo encolher (trocado ou editado), lê tudo de novo.
    """

    def __init__(self):
        self.lido = 0        # bytes do arquivo já lidos (só linhas inteiras)
        self.vendas = []     # (momento, preço), da mais antiga para a mais nova
        self.total = 0

    def atualizar(self):
        try:
            tamanho = ARQUIVO_VENDAS.stat().st_size
        except OSError:
            return
        if tamanho < self.lido:
            self.__init__()
        if tamanho == self.lido:
            return

        def ler():
            with ARQUIVO_VENDAS.open("rb") as f:
                f.seek(self.lido)
                return f.read()
        dados = com_insistencia(ler)
        inteiras = dados.rfind(b"\n") + 1  # a última linha pode estar sendo escrita
        for linha in dados[:inteiras].decode("utf-8", "replace").splitlines():
            partes = linha.strip().split(",")
            try:
                momento, preco = _momento(partes[0]), int(partes[3])
            except (IndexError, ValueError):
                continue  # o cabeçalho ou uma linha estragada
            self.vendas.append((momento, preco))
            self.total += preco
        self.lido += inteiras

    def desde(self, inicio):
        """(vendas, moedas) a partir do momento `inicio`."""
        i = bisect.bisect_left(self.vendas, (inicio,))
        return len(self.vendas) - i, sum(preco for _, preco in self.vendas[i:])

    def entre(self, inicio, fim):
        """(vendas, moedas) de `inicio` até `fim`."""
        i = bisect.bisect_left(self.vendas, (inicio,))
        j = bisect.bisect_right(self.vendas, (fim, float("inf")))
        return j - i, sum(preco for _, preco in self.vendas[i:j])


class Vendedor:
    def __init__(self, vender_de_verdade, parar=None):
        self.real = vender_de_verdade
        self.parar = parar or threading.Event()  # o botão Desligar do painel
        self.inicio = time.time()
        self.quantidade = 0
        self.total = 0
        self.falhas = 0         # vezes seguidas em que o /sts não abriu
        self.vagas = []         # os slots que a última ida ao /sts viu vazios ou vendeu
        self.ja_abriu = False   # o /sts já abriu desde que o bot ligou
        self.nao_confirmadas = 0
        self.desativado = None  # desde quando o servidor está com o /sts desativado
        self.vendeu = False     # a última ida ao /sts vendeu
        self.tem_vaga = False   # o time ficou com slot vazio
        self.bloqueado = False  # o time só tem Pokémon que o bot não vende
        # os slots com Magikarps que ficam (100%, shiny ou HA), na última ida ao /sts:
        # {slot: motivo}. Com o time cheio deles, o bot os guarda na box de guardar
        self.ficam = {}
        self.nao_lidos = 0      # na última ida ao /sts, os slots cuja dica não foi reconhecida
        self.vender_100 = False  # vende também os Magikarps 100% (o painel muda)
        # o último V ou a última recusa do /sts; vale também depois de reiniciar o bot
        self.ultima_venda = _ultima_venda_registrada()
        self.proxima = self.liberada() - ANTECEDENCIA  # quando abrir o /sts

    def liberada(self):
        """A partir de quando o bot pode clicar no Pokémon para vender."""
        return self.ultima_venda + ESPERA_VENDA

    def resumo(self):
        horas = (time.time() - self.inicio) / 3600
        # a média por hora só faz sentido depois de 10 minutos
        media = f" ({self.total / horas:.0f} por hora)" if horas >= 1 / 6 else ""
        try:
            geral = total_registrado()[1]
        except (OSError, ValueError, KeyError, TypeError):
            geral = "?"
        return (f"Nesta sessão: {self.quantidade} vendas, {self.total}{media}. "
                f"Desde sempre: {geral}.")

    def registrar(self, slot, ivs, preco, momento):
        self.quantidade += 1
        self.total += preco
        quando = _texto_da_hora(momento)
        def gravar():
            novo = not ARQUIVO_VENDAS.exists()
            with ARQUIVO_VENDAS.open("a", newline="", encoding="utf-8") as f:
                escritor = csv.writer(f)
                if novo:
                    escritor.writerow(["quando", "slot", "ivs", "preco"])
                escritor.writerow([quando, slot, ivs, preco])
        try:
            com_insistencia(gravar)
        except OSError as erro:
            # a venda aconteceu: o bot segue, só o arquivo fica sem esta linha
            print(f"  AVISO: não consegui gravar a venda de {quando} no vendas.csv ({erro})")

    def tentar(self):
        """Uma ida ao /sts. Devolve o motivo se o bot precisar parar."""
        problema = tela.medidas(*fundo.tamanho()).problema()
        if problema:
            return problema
        if not fundo.limpar_tela():
            return fundo.MENU_PRESO
        self.vendeu = self.tem_vaga = False
        self.vagas = []  # os slots que esta ida ao /sts viu vazios ou vendeu
        self.ficam = {}
        self.proxima = time.time() + ESPERA_SEM_CANDIDATO

        fundo.tecla("t")
        time.sleep(0.6)
        fundo.escrever("/sts")
        time.sleep(0.3)
        fundo.tecla("enter")
        time.sleep(2)
        imagem = fundo.ver()
        if not tela_sts(imagem):
            if sts_desativado(imagem):
                # o servidor desativa o /sts antes de reiniciar: não é falha do bot. Ele
                # segue coletando os ovos; o reinício manda todos para o spawn, o
                # /home breed traz de volta e o bot tenta o /sts de novo
                self.falhas = 0
                if self.desativado is None:
                    self.desativado = time.time()
                self.proxima = time.time() + TENTAR_DE_NOVO
                print("  o /sts está desativado no momento (o servidor desativa antes de "
                      "reiniciar): não conta como falha; tento de novo às "
                      + time.strftime("%H:%M:%S", time.localtime(self.proxima))
                      + " ou logo que voltar do spawn")
                # depois do Enter o chat fecha e nenhum menu abre: não precisa de Esc
                if not fundo.limpar_tela():
                    return fundo.MENU_PRESO
                return None
            if not fundo.com_voce() or visao.chat_aberto(imagem):
                fundo.tecla("esc")  # se o chat ficou aberto, fecha
                time.sleep(0.7)
            fundo.limpar_tela()
            self.falhas += 1
            print(f"  o /sts não abriu ({self.falhas}ª vez seguida)")
            if self.falhas >= 5:
                # já abriu antes: é o servidor que não responde (reiniciando, por exemplo)
                if not self.ja_abriu or self.falhas >= FALHAS_DEMAIS:
                    return f"o /sts não abriu {self.falhas} vezes seguidas"
                self.proxima = time.time() + TENTAR_DE_NOVO
                print("  o servidor não responde (reiniciando?): tento o /sts de novo às "
                      + time.strftime("%H:%M:%S", time.localtime(self.proxima)))
                return None
            self.proxima = time.time() + 10
            return None
        if self.desativado is not None:
            print("  o /sts voltou (estava desativado desde "
                  + time.strftime("%H:%M:%S", time.localtime(self.desativado)) + ")")
            self.desativado = None
        self.falhas = 0
        self.ja_abriu = True

        motivo = self._escolher_e_vender()
        fundo.tecla("esc")
        time.sleep(0.8)
        if not fundo.limpar_tela():
            return "o menu do /sts não fechou"
        return motivo

    def _escolher_e_vender(self):
        estava_bloqueado, self.bloqueado = self.bloqueado, False
        presos = 0  # slots com Pokémon que o bot não vende
        self.nao_lidos = 0  # slots cuja dica não foi reconhecida (outro Pokémon, ou nenhuma)
        # o slot 1 (Litwick) nem é consultado
        for slot in range(2, 7):
            x, y = no_sts((X_PARTY[slot], Y_PARTY))
            dica = dica_em(x, y)
            if dica["vazio"]:
                print(f"  slot {slot}: vazio")
                self.tem_vaga = True
                self.vagas.append(slot)
                continue
            if not dica["magikarp"]:
                print(f"  slot {slot}: não reconhecido")
                presos += 1
                self.nao_lidos += 1
                continue
            ivs, preco, shiny = dica["ivs"], dica["preco"], dica["shiny"]
            ha = dica.get("ha")
            if preco is None or not pode_vender(slot, "Magikarp", ivs, shiny,
                                                self.vender_100, ha):
                motivo = motivo_para_ficar(ivs, shiny, ha, self.vender_100)
                if motivo and preco is not None:
                    self.ficam[slot] = motivo
                print(f"  slot {slot}: fica no time (ivs={ivs}, shiny={shiny}, HA={ha})")
                presos += 1
                continue
            if not self.real:
                print(f"  TESTE: venderia o slot {slot} (ivs {ivs}%, {preco})")
                self.proxima = time.time() + ESPERA_VENDA
                return None
            return self._vender(slot, x, y, dica)
        if presos == 5:
            # sem vaga, o PC não traz outro: o bot guarda os que ficam na box de guardar
            # (se houver uma) ou você tira algum do time
            self.bloqueado = True
            self.proxima = time.time() + ESPERA_VENDA
            if not estava_bloqueado:
                print("  o time só tem Pokémon que eu não vendo ("
                      + ("shiny, HA" if self.vender_100 else "100%, shiny, HA")
                      + " ou não reconhecido)")
            return None
        print("  nenhum Magikarp para vender")
        return None

    def _recusada(self, slot, momento, motivo):
        """O /sts não vendeu: conta 2:05 a partir desta tentativa."""
        self.nao_confirmadas += 1
        self.ultima_venda = momento
        self.proxima = self.liberada() - ANTECEDENCIA
        print(f"  slot {slot}: {motivo} ({self.nao_confirmadas}ª vez seguida); "
              f"tento de novo em 2:05")
        if self.nao_confirmadas >= 3:
            return "o /sts não vendeu 3 vezes seguidas; confira o /sts"
        return None

    def _vender(self, slot, x, y, dica):
        # o /sts confere os 2 min no clique no Pokémon: espera fazer 2:05 do último V
        espera = self.liberada() - time.time()
        if espera > 0 and self.parar.wait(espera):
            raise fundo.Desligado  # ainda não clicou em nada: pode parar aqui
        fundo.ver()  # se você abriu o Minecraft nesse meio-tempo, não clica
        momento = time.time()
        fundo.clicar_esquerdo(x, y)
        time.sleep(1.2)
        # confere de novo na tela de confirmação antes do clique sem volta
        conferido = dica_em(*no_sts(ESCOLHIDO))
        if conferido == dica:
            momento = time.time()
            fundo.clicar_esquerdo(*no_sts(CONFIRMAR))
            try:
                time.sleep(0.5)
                apontar(*no_sts(PARADO))
                time.sleep(1.2)
                ficou = dica_em(x, y)
            except fundo.Indisponivel as erro:
                # o V foi clicado com a confirmação mostrando este Magikarp: a venda
                # quase certamente aconteceu. Registra, para não perder a conta nem
                # tentar a próxima antes dos 2:05
                self._vendido(slot, dica, momento, f" (sem conferir o slot: {erro})")
                raise
            if not ficou["vazio"]:
                # uma venda feita à mão, por exemplo
                return self._recusada(slot, momento, "a venda não foi confirmada")
        elif not dica_em(x, y)["vazio"]:
            # já aconteceu de o primeiro clique vender direto; aqui não vendeu
            if conferido["magikarp"]:
                print(f"  slot {slot}: a confirmação mostrou outro Magikarp, venda cancelada")
                return None
            return self._recusada(slot, momento, "o /sts não abriu a confirmação")
        self._vendido(slot, dica, momento)
        return None

    def _vendido(self, slot, dica, momento, nota=""):
        self.nao_confirmadas = 0
        self.vendeu = self.tem_vaga = True
        self.vagas.append(slot)
        self.ultima_venda = momento
        self.proxima = self.liberada() - ANTECEDENCIA
        self.registrar(slot, dica["ivs"], dica["preco"], momento)
        print(f"  VENDIDO slot {slot}: ivs {dica['ivs']}%, {dica['preco']}{nota}")
        print(f"  {self.resumo()}")
