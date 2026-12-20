"""carsex: coleta os ovos de 4 pastures e vende Magikarps no /sts, em segundo plano.

Vende um Magikarp a cada 2:05 (os 2 min do /sts mais 5 s de folga). Depois de
cada venda, traz Magikarps das caixas ativas do PC (de começo, as Box 1, 2 e 3; o painel
muda) para os slots vazios do time: com a chave VIP ligada no painel, pelo /pc (e, se ele
não abrir, pelo PC ao lado das pastures); sem VIP, direto pelo PC ao lado das pastures.
Nunca vende o slot 1 (Litwick), shiny nem HA; 100%, só com a opção marcada no painel.
Com o time cheio dos que ficam (100%, shiny, HA), guarda-os na caixa de guardar escolhida
no painel e traz outros.
Com a opção "/sts enquanto joga" do painel, segue vendendo com você no jogo: numa pausa
sua (1,5 s sem teclado e mouse), sem menu nem chat aberto, abre o /sts na hora da venda
e vende um Magikarp; com VIP, traz outros pelo /pc. Sem VIP, vende os do time e, quando
acabam, aguarda (confere a cada 5 min). Só Magikarp: os outros Pokémon do time (os da
sua exploração) nunca são vendidos, nem o slot 1, shiny, HA ou o que não deu para ler.
Com a opção "só vender" do painel, não coleta nem anda: só vende e traz das caixas
pelo /pc ou, sem VIP, pelo PC que está na frente do personagem (parado de frente para
ele); se esse PC não abrir (o servidor mandou para o spawn?), usa o /home pc (a home
marcada de frente para o PC) e tenta de novo.

Os nomes das homes (a das pastures, "breed", e a do PC, "pc") mudam no painel.

Entre as rodadas de coleta, olha as pastures a cada 5 s, só pela imagem (sem apertar
nada), e coleta na hora o ovo que aparecer: há ovo que choca bem rápido.

O primeiro comando de cada ligada é o /carteira (veja carteira.py): o painel mede o
rendimento pelas moedas da carteira, lidas de novo a cada 5 min.

Não altera arquivos do jogo e não usa o seu mouse e teclado: manda as teclas e
os cliques direto para a janela do Minecraft e lê a imagem dela. Você pode usar
o PC normalmente.

O jeito fácil é o painel: dois cliques em "carsex.pyw" (ou no atalho
da área de trabalho), depois Ligar e Desligar. Pelo terminal:

  python coletor.py            modo teste: coleta, mas no /sts só mostra o que venderia
  python coletor.py --vender   vende de verdade (Ctrl+C para parar)

Se não vir as pastures (o servidor manda todo mundo para o spawn de tempos em
tempos), o bot fica fora delas: só vende e, depois de cada venda, usa o /home breed (a
home marcada de frente para as 4 pastures) até voltar. Assim ele vende e tenta voltar
sem encher o chat de /home.

Tudo o que o bot faz e vê vai para a pasta "gravacao" (veja gravador.py).

Antes de ligar:
  - Minecraft aberto, sem minimizar, em qualquer monitor (pode ser o segundo).
    O bot se ajusta ao tamanho da tela (veja tela.py); maximizado é o melhor.
  - Pausa ao perder o foco desligada (F3+P: "Pause on lost focus: disabled").
  - Personagem de frente para as 4 pastures, vendo as 4. O bot anda de lado,
    agachado, para ficar na frente de cada ninho.

Se você clicar no Minecraft para jogar, o bot espera até você voltar para outra
janela e ficar fora do jogo pelo tempo escolhido no painel (na hora, 10 s, 15 s, 30 s ou
1 min; sem escolher, 1 min). Ao ligar, também espera esse tempo antes de mexer nele.
"""

import collections
import ctypes
import math
import sys
import threading
import time

import carteira
import fundo
import gravador
import lugares
import pc
import reinicio
import tela
import visao
import vendedor
from vendedor import ANTECEDENCIA, Vendedor

# a rodada inteira (fecha menus, confere a fileira e os ovos) pelo menos a cada 5 min;
# entre elas, o bot olha as pastures a cada OLHAR segundos, só pela imagem, e começa uma
# rodada na hora se vir ovo (ou se não vir os 4 ninhos)
INTERVALO = 5 * 60
OLHAR = 5
FOLGA_VENDA = 20  # não começa a coletar se a venda for acontecer antes disso
POR_NINHO = 8     # segundos para ficar na frente de um ninho e pegar o ovo
# um ninho que de longe parecia ter ovo e de perto não tinha fica de fora por esse tempo
# (de longe, o bloco branco ao lado de um ninho da ponta já passou por ovo)
VAZIO_DE_PERTO = 90
# medidas do mundo na tela de referência; em outra tela, multiplicadas por tela.mundo
TOLERANCIA = 20  # pixels entre a mira e o centro do ninho
PIXELS_POR_SEGUNDO = 220  # quanto a cena anda na tela, agachado e andando de lado
# andando agachado, o personagem anda 1,3 bloco por segundo (o do Minecraft): para
# andar 1 bloco sem olhar a imagem, como do ninho da ponta até o PC ao lado dele
UM_BLOCO = 1 / 1.3
# a largura de um ninho na imagem, quando o bot não a mediu (para seguir um ninho sem ver
# os 4: veja Bot.alinhar)
NINHO_SEM_LARGURA = 200
DEPURACAO = lugares.DADOS / "depuracao"
VOLTAR = "/home breed"       # a home marcada de frente para as 4 pastures (sem mudar no painel)
HOME_PASTURES = "breed"      # os nomes das homes, sem mudar no painel: de frente para as
HOME_PC = "pc"               # 4 pastures e de frente para o PC
# só vender, sem VIP: depois do /home pc, espera o teleporte e tenta abrir o PC estas vezes
ESPERA_TELEPORTE = 4
TENTATIVAS_NO_PC = 2
# sem conseguir trocar os Magikarps que ficam (a caixa de guardar cheia?), tenta de novo depois
# deste tanto de segundos, e não a cada venda
GUARDAR_DE_NOVO = 10 * 60
# o /sts enquanto você joga: quantos segundos sem você mexer no teclado e no mouse antes
# de o bot abrir o /sts (para não digitar no meio das suas teclas)
PAUSA_SUA = 1.5
SEM_MAGIKARP_JOGANDO = 5 * 60  # sem Magikarp para vender: confere de novo depois disto
FALHAS_JOGANDO = 3  # o /sts que não abre seguidas vezes com você jogando: espera 3 min
AVISO_ANTES = 5  # o aviso na tela aparece estes segundos antes do /sts, com você jogando
# só vendendo: avisa (notificação do Windows) quando os Magikarps das caixas dão para menos
# que isto de vendas
ACABANDO = 30 * 60
PAUSA = 15 * 60  # o botão Pausar (e Ctrl+Alt+P): o bot fica parado este tempo
ATALHO_PAUSA = "Ctrl+Alt+P"
SOLTE = f"Solte as teclas por um instante · {ATALHO_PAUSA} pausa o bot"
PARE = (f"Fique 1,5 s sem tecla nem clique, fora de menus e do chat · {ATALHO_PAUSA} "
        "pausa o bot")
SEM_OVO_SUSPEITO = 20 * 60   # sem ovo por 20 min (o normal é 2 a 5): talvez não sejam elas
# vendo ovo, mas sem pegar nenhum por 20 min: talvez a câmera tenha virado e o bot
# confunda outra coisa com os ninhos. O /home breed põe o personagem no lugar marcado
SEM_PEGAR_SUSPEITO = 20 * 60
# fora das pastures (sem ver os 4 ninhos em duas olhadas com 11 s entre elas), o bot não
# coleta nem anda até voltar: vende no /sts e, depois de cada venda (ou tentativa, com o
# /sts desativado), usa o /home breed e olha a tela por até 20 s. Depois de reiniciar,
# o servidor deixa o /home sem efeito por um tempo ("Teleportando para a home breed..." e
# não teleporta): com um /home por venda, o bot tenta voltar sem encher o chat. A primeira
# tentativa é na hora, e nunca duas com menos que VOLTAR_A_CADA entre elas (o /sts que
# não abre tenta de novo em segundos)
VOLTAR_A_CADA = 90
FOLGA_VOLTAR = 25  # não começa um /home se a venda for acontecer antes disso
MESMO_LUGAR = 30   # pixels entre a posição de um ninho numa imagem e na seguinte
# você jogou há pouco: o personagem fora das pastures pode ser de propósito. Nesse tempo,
# o bot não usa o /home breed (se você estiver jogando e trocar de janela, não te puxa)
CORTESIA = 5 * 60
# você saiu do jogo agora há pouco (olhar outra janela, clicar no painel): o bot não
# mexe nele antes desse tempo sem você lá. Assim ele não fecha um menu seu, nem abre o
# /sts na sua frente quando você volta. Ao ligar também: quem clica em Ligar pode
# voltar para o jogo logo em seguida. No painel, você escolhe o tempo entre RETOMAR
RESPIRO = 60
RETOMAR = (0, 10, 15, 30, 60)  # segundos; 0: na hora


def nome_de_home(texto, padrao):
    """O nome da home escrito no painel: aceita "fazenda", "/home fazenda" ou
    "home fazenda"; vazio, o padrão. Nomes de home não têm espaço: vale a primeira
    palavra."""
    palavras = (texto or "").strip().lstrip("/").split()
    if palavras and palavras[0].lower() == "home":
        palavras = palavras[1:]
    return palavras[0] if palavras else padrao


def tempo_de_retomar(segundos):
    """O tempo para voltar a agir, por extenso: "na hora", "10 s", "1 min"."""
    if segundos <= 0:
        return "na hora"
    return f"{segundos // 60} min" if segundos % 60 == 0 else f"{segundos} s"


def saiu_ha_pouco(segundos):
    return (f"você saiu do Minecraft agora há pouco: volto a mexer nele depois de "
            f"{tempo_de_retomar(segundos)} sem você lá")


def acabou_de_ligar(segundos):
    return (f"acabei de ligar: começo a mexer no Minecraft depois de "
            f"{tempo_de_retomar(segundos)} sem você lá")


def hora():
    return time.strftime("%H:%M:%S")


def onde(pasta):
    """O caminho da pasta a partir da pasta do bot (inteiro, se for fora dela)."""
    try:
        return pasta.relative_to(lugares.DADOS)
    except ValueError:
        return pasta


def guardar(imagem, nome):
    """Guarda a imagem de um problema (sempre por cima da anterior de mesmo nome)."""
    try:
        DEPURACAO.mkdir(exist_ok=True)
        imagem.save(DEPURACAO / f"{nome}.png")
    except OSError:
        pass  # é só para depurar: não vale parar o bot


# com você no jogo (o /sts enquanto joga), o bot só fecha os menus que ele abre
fundo.menu_do_bot = lambda imagem: bool(vendedor.tela_sts(imagem) or pc.aberto(imagem))


class Bot:
    def __init__(self, vender_de_verdade=False, parar=None, respiro=RESPIRO,
                 vender_100=False, so_vender=False, vip=True, home_pastures=HOME_PASTURES,
                 home_pc=HOME_PC, caixas=None, vender_jogando=False, notificar=None):
        self.parar = parar or threading.Event()  # o botão Desligar do painel
        # segundos sem você no Minecraft (e depois de ligar) até o bot mexer nele; o
        # painel muda
        self.respiro = respiro
        self.vendedor = Vendedor(vender_de_verdade, self.parar)
        # a chave VIP do painel: com VIP, o PC abre pelo /pc (e, se ele não abrir, pelo PC
        # ao lado das pastures); sem VIP, direto pelo PC ao lado delas. O painel muda
        self.vip = vip
        # os nomes das homes (o painel muda): de frente para as pastures e para o PC
        self.home_pastures = nome_de_home(home_pastures, HOME_PASTURES)
        self.home_pc = nome_de_home(home_pc, HOME_PC)
        # as caixas do PC: os nomes, de quais pega os Magikarps e em qual guarda os que
        # ficam (o painel muda)
        self.caixas = caixas or pc.Caixas()
        # uma notificação do Windows (título, texto), que o painel mostra saindo do ícone
        # perto do relógio; no lugar dos bipes, que o dono pediu para tirar (v5.3)
        self.notificar = notificar or (lambda titulo, texto, aba=None: None)
        self.avisou_acabando = False  # já avisou que os Magikarps das caixas estão acabando
        # o /sts enquanto você joga (o painel muda): vende com você no jogo
        self.vender_jogando = vender_jogando
        self.com_voce = False  # agora mesmo, agindo com você no jogo
        self.proxima_com_voce = 0.0  # sem Magikarp ou com o /sts falhando: a próxima
        self.falhas_com_voce = 0  # vezes seguidas em que o /sts não abriu com você jogando
        self.aguardando_magikarps = False  # já avisou que acabaram os Magikarps
        self.sem_dica = 0  # idas seguidas ao /sts, com você jogando, sem reconhecer ninguém
        self.vendas_suas = 0  # vendas que você fez à mão no /sts, percebidas pelo bot
        self.trazer_na_pausa = False  # com VIP: trazer pelo /pc o Magikarp da sua venda
        # a venda que você faz à mão no /sts: quando o bot viu a confirmação aberta (sem
        # ter sido ele a abrir), para perceber quando ela fecha
        self.confirmacao_sua = None
        # o aviso na tela com você jogando: (título, detalhe), ou None; o painel mostra
        self.aviso = None
        self.pausado_ate = 0.0  # o botão Pausar: até quando o bot fica parado
        self.guardar_depois = 0.0  # a caixa de guardar falhou: tenta de novo a partir daqui
        self.avisou_time_cheio = False  # já avisou que o time só tem os que ficam
        self.ultima_ida_ao_pc = 0.0  # o último /home pc (só vender, sem VIP)
        self.ida_ao_pc_agora = True  # a primeira vez que o PC da frente não abre: na hora
        # o modo desenvolvedor do painel: ações pedidas para fazer já (veja atender)
        self.pedidos = collections.deque()
        self.proxima_coleta = 0.0
        self.fora_desde = None  # desde quando o bot está fora das pastures (no spawn?)
        self.voltar_agora = False  # fora das pastures: a primeira tentativa de voltar é na hora
        self.sem_ninhos = 0  # vezes seguidas em que o /home breed não trouxe as pastures de volta
        self.proximo_olhar = 0.0  # a próxima olhada nas pastures, entre as rodadas
        self.vazio_de_perto = {}  # ninho -> quando, de perto, estava sem o ovo visto de longe
        self.avisou_sem_pc = False  # sem VIP e longe do PC ao lado das pastures: já avisou
        self.vendedor.vender_100 = vender_100  # vende também os 100% (o painel muda)
        # True: não coleta nem usa o /home; só vende e traz das Box 1 a 3 pelo /pc (o
        # painel muda)
        self.so_vender = so_vender
        # a carteira (o /carteira): a primeira leitura desta ligada e a mais nova, com
        # os momentos
        self.carteira_inicial = self.carteira_inicial_em = None
        self.carteira = self.carteira_em = None
        self.proxima_carteira = 0.0  # a primeira é o primeiro comando da ligada
        # o /uar tempo: quando o servidor reinicia (reinicio.py). A primeira leitura logo
        # depois do /carteira
        self.proxima_uar = 0.0
        self.falhas_uar = 0
        self.reinicio_em = reinicio.proximo_previsto()  # a hora do próximo, ou None
        self.falhas_carteira = 0
        self.sem_magikarps = False  # já avisou que as caixas acabaram
        self.ultimo_ovo = time.time()  # a última vez que viu ovo nas pastures
        self.ultimo_pego = time.time()  # a última vez que pegou um ovo
        self.ultima_volta = 0.0        # o último /home breed
        self.voltas = 0
        self.sem_alinhar = 0           # rodadas seguidas em que nem viu os 4 ninhos agachado
        self.fileira = None            # (vão entre ninhos, largura de um) do último alinhar
        self.jogou_em = 0.0            # a última vez que você estava no Minecraft
        self.ligou_em = time.time()
        # o tempo depois de ligar conta como se você tivesse acabado de jogar (o modo
        # desenvolvedor zera)
        self.esperar_desde = self.ligou_em
        self.no_meio = False           # no meio de uma ação (com um menu do bot aberto)
        self.desligou_em = None
        self.ovos = 0                  # ovos coletados nesta sessão
        # o /pc: None = ainda não sei se funciona, True = funciona, False = não funciona
        # (sem VIP, por exemplo): aí o bot usa o PC ao lado das pastures
        self.comando_pc = None
        self.falhas_do_comando = 0
        self.boxes_conferidas = False  # já viu que as caixas existem (uma vez por ligada)
        self.volta_do_pc = None        # (tecla, ninho) para voltar do PC ao lado das pastures
        self.pc_do_lado = None         # o PC que abriu da última vez: "da direita" ou "da esquerda"
        self.estado = "ligando"     # o que está fazendo agora (o painel mostra)
        self.motivo_parada = None   # por que parou sozinho, se parou

    @property
    def voltar_cmd(self):
        """O comando da home de frente para as pastures (/home breed, sem mudar)."""
        return f"/home {self.home_pastures}"

    @property
    def pc_cmd(self):
        """O comando da home de frente para o PC (/home pc, sem mudar)."""
        return f"/home {self.home_pc}"

    def pedir(self, acao):
        """O painel (modo desenvolvedor) pede uma ação: o laço faz na próxima volta."""
        self.pedidos.append(acao)

    def esperar(self, segundos):
        """Espera, mas sai na hora se pedirem para desligar."""
        if self.parar.wait(segundos):
            raise fundo.Desligado

    def proxima_venda(self):
        """Hora prevista da próxima venda."""
        return max(self.vendedor.liberada(), self.vendedor.proxima)

    def resumo_curto(self):
        """A sessão em uma frase, para a notificação ao pausar e ao desligar."""
        v = self.vendedor
        partes = [f"{v.quantidade} venda(s)"]
        if self.carteira_inicial is not None and self.carteira is not None:
            ganho = self.carteira - self.carteira_inicial
            partes.append(f"carteira {'+' if ganho >= 0 else '−'}{carteira.texto(abs(ganho))}")
        elif v.total:
            partes.append(f"+{carteira.texto(v.total)} nas vendas")
        if not self.so_vender or self.ovos:
            partes.append(f"{self.ovos} ovo(s)")
        if self.vendas_suas:
            partes.append(f"{self.vendas_suas} venda(s) sua(s) à mão")
        return (f"Ligado há {reinicio.duracao(time.time() - v.inicio)}: "
                + ", ".join(partes) + ".")

    def plano(self, a_partir=None):
        """O que o bot faz depois de `a_partir` (o fim da pausa), em uma frase."""
        a_partir = a_partir or time.time()
        fazer = "vender no /sts" if self.so_vender else "coletar os ovos e vender no /sts"
        if self.vender_jogando and self.vip:
            fazer += " (também com você jogando)"
        venda = max(a_partir, self.proxima_venda())
        return (f"Às {time.strftime('%H:%M', time.localtime(a_partir))} volto a {fazer}; "
                f"a próxima venda às {time.strftime('%H:%M', time.localtime(venda))}.")

    def alinhar(self, indice, ninhos=None):
        """Anda de lado, agachado, até a mira ficar no ninho `indice` (0 a 3).

        `ninhos`: os 4 vistos de pé, antes de agachar (agachado, eles só descem um pouco
        na imagem). Andando, o bot segue o ninho: com os 4 à vista, pela fileira; sem
        eles (perto de uma ponta, o painel do time ou a mão cobrem o da outra), pela
        mancha do tamanho dele mais perto de onde ele deve estar (o "~" no histórico).

        True se chegou; False se não chegou; None se, agachado, nem viu os ninhos
        (a câmera virada para outro lado, por exemplo).
        """
        fundo.apertar("shift")
        time.sleep(0.5)
        historico, sem_ver, viu = [], 0, False
        alvo = vao = None  # o ninho seguido e a distância entre dois vizinhos
        if ninhos is not None and len(ninhos) == 4:
            alvo, vao = ninhos[indice], (ninhos[3]["x"] - ninhos[0]["x"]) / 3
        previsto = None  # onde o ninho deve estar depois do último passo
        try:
            for _ in range(15):
                if self.parar.is_set():
                    raise fundo.Desligado
                imagem = fundo.ver()
                mundo = tela.medidas(*imagem.size).mundo  # 1 na tela de referência
                ninhos = visao.achar_ninhos(imagem)
                seguido = None
                if len(ninhos) == 4:
                    seguido, vao = ninhos[indice], (ninhos[3]["x"] - ninhos[0]["x"]) / 3
                elif alvo is not None:
                    seguido = visao.ninho_perto(
                        imagem, alvo["x"] if previsto is None else previsto,
                        0.45 * vao, alvo.get("largura", NINHO_SEM_LARGURA * mundo))
                if seguido is None:
                    # algo passou na frente (mensagens do chat somem em 10 s): tenta de novo
                    historico.append(f"vi {len(ninhos)}")
                    sem_ver += 1
                    if sem_ver >= 4:
                        break
                    self.esperar(3.5)
                    previsto = None
                    continue
                viu, alvo = True, seguido
                erro = alvo["x"] - visao.centro_da_mira(*imagem.size)[0]
                historico.append(round(erro) if len(ninhos) == 4 else f"~{round(erro)}")
                if abs(erro) <= TOLERANCIA * mundo:
                    self.fileira = (vao, alvo.get("largura"))
                    return True
                tecla = "d" if erro > 0 else "a"
                segundos = min(0.3, max(0.05, abs(erro) / (PIXELS_POR_SEGUNDO * mundo)))
                fundo.apertar(tecla)
                time.sleep(segundos)
                fundo.soltar(tecla)
                time.sleep(0.35)
                # a cena anda ao contrário do personagem; quanto, varia (o embalo do passo)
                andou = min(abs(erro), PIXELS_POR_SEGUNDO * mundo * segundos * 1.4)
                previsto = alvo["x"] - andou if erro > 0 else alvo["x"] + andou
            guardar(imagem, f"alinhar_pasture_{indice + 1}")
            print(f"    distância até a mira, em pixels: {historico}")
            return False if viu else None
        finally:
            fundo.soltar("shift")
            time.sleep(0.5)

    def andar_de_lado(self, tecla, segundos):
        """Anda agachado para o lado ("a" ou "d") por `segundos`, sem olhar a imagem."""
        fundo.apertar("shift")
        time.sleep(0.5)
        try:
            fundo.apertar(tecla)
            time.sleep(segundos)
            fundo.soltar(tecla)
            time.sleep(0.35)
        finally:
            fundo.soltar("shift")
            time.sleep(0.5)

    def rodada(self):
        """Coleta os ovos visíveis. Devolve o motivo se o bot precisar parar."""
        if not fundo.limpar_tela():
            return fundo.MENU_PRESO
        fundo.tecla("1")  # a picareta na mão: o ovo vai para outro slot
        time.sleep(0.3)

        imagem, ninhos = self.olhar_pastures()
        if len(ninhos) < 4:
            # mensagens novas no chat (de uma venda, por exemplo) cobrem os ninhos por 10 s
            self.esperar(11)
            imagem, ninhos = self.olhar_pastures()
        if len(ninhos) < 4:
            self.sair_das_pastures(len(ninhos))
            return None
        if self.fora_desde is not None:
            self.voltei()  # o teleporte demorou, ou você trouxe o personagem

        com_ovo = [i for i, n in enumerate(ninhos) if n["ovo"]]
        gravador.evento("ninhos (x, y, ovo): " + ", ".join(
            f"({n['x']:.0f}, {n['y']:.0f}, {'sim' if n['ovo'] else 'não'})" for n in ninhos))
        agora = time.time()
        if com_ovo:
            self.ultimo_ovo = agora
            # o ninho que, de perto, estava sem o ovo visto de longe fica para depois
            depois = [i for i in com_ovo
                      if agora - self.vazio_de_perto.get(i, 0) < VAZIO_DE_PERTO]
            com_ovo = [i for i in com_ovo if i not in depois]
            if depois:
                gravador.evento(f"ovo de longe em {[i + 1 for i in depois]}, que de perto "
                                f"estava vazio há pouco: fica para depois")
            if not com_ovo:
                return None
            if (agora - self.ultimo_pego >= SEM_PEGAR_SUSPEITO
                    and agora - self.ultima_volta >= SEM_PEGAR_SUSPEITO
                    and not self.jogou_ha_pouco()):
                print(f"  vejo ovo, mas não peguei nenhum em {SEM_PEGAR_SUSPEITO // 60} min: "
                      f"talvez a câmera tenha virado; uso o {self.voltar_cmd}")
                self.ultimo_pego = agora  # mais 20 min antes do próximo
                self.voltar()
                return None
            print(f"{hora()} ovos nas pastures: {[i + 1 for i in com_ovo]}")
        else:
            # "pastures" sem ovo por muito tempo: talvez sejam outras (no spawn, por exemplo)
            if (agora - self.ultimo_ovo >= SEM_OVO_SUSPEITO
                    and agora - self.ultima_volta >= SEM_OVO_SUSPEITO
                    and not self.jogou_ha_pouco()):
                print(f"  {(agora - self.ultimo_ovo) / 60:.0f} min sem ovo: talvez eu não "
                      f"esteja nas suas pastures; uso o {self.voltar_cmd}")
                self.voltar()
            return None
        # vai primeiro à ponta mais perto da mira e segue até a outra: anda menos
        mira_x = visao.centro_da_mira(*imagem.size)[0]
        if abs(ninhos[com_ovo[-1]]["x"] - mira_x) < abs(ninhos[com_ovo[0]]["x"] - mira_x):
            com_ovo.reverse()

        ultimo = None   # o último ninho em que a mira ficou
        perdido = False  # agachado, nem viu os 4 ninhos
        for i in com_ovo:
            if self.parar.is_set():
                raise fundo.Desligado
            if time.time() + POR_NINHO >= self.vendedor.proxima:
                print("  hora da venda: o resto dos ovos fica para depois dela")
                break
            if ultimo is not None and self.fileira is not None:
                # a mira está no ninho `ultimo`: os outros ficam a um vão por pasture
                vao, largura = self.fileira
                ninhos = [{"x": mira_x + (k - ultimo) * vao, "largura": largura}
                          for k in range(4)]
            alinhado = self.alinhar(i, ninhos)
            if not alinhado:
                print(f"  pasture {i + 1}: não consegui ficar na frente dela")
                if alinhado is None:
                    perdido = True  # os outros ninhos também não vai ver
                    break
                continue
            ultimo = i
            # de perto, confere o ovo antes do clique: sem ovo, o clique direito abre o
            # menu da pasture. De longe, o bloco branco ao lado de um ninho da ponta já
            # passou por ovo
            perto = visao.ninho_na_mira(fundo.ver())
            if perto is not None and not perto["ovo"]:
                print(f"  pasture {i + 1}: de perto, não tem ovo (não clico)")
                self.vazio_de_perto[i] = time.time()
                continue
            fundo.clicar_direito()
            # o servidor pode demorar um pouco para tirar o ovo do ninho. Confere só o
            # ninho da mira: num da ponta, a mão pode cobrir o da outra ponta
            visto = None
            for _ in range(4):
                time.sleep(0.8)
                imagem = fundo.ver()
                if not visao.mira_visivel(imagem):
                    break
                visto = visao.ninho_na_mira(imagem)
                if visto is not None and not visto["ovo"]:
                    break
            if not visao.mira_visivel(imagem):  # o clique abriu o menu da pasture
                fundo.limpar_tela()
                print(f"  pasture {i + 1}: abriu um menu, ovo não coletado")
            elif visto is not None and not visto["ovo"]:
                self.ovos += 1
                self.ultimo_pego = time.time()
                self.vazio_de_perto.pop(i, None)
                print(f"  pasture {i + 1}: ovo coletado")
            else:
                guardar(imagem, f"ovo_pasture_{i + 1}")
                print(f"  pasture {i + 1}: " + ("o ovo continua lá" if visto
                                                 else "não vejo o ninho na mira"))
        if ultimo in (0, 3):
            self.voltar_para_o_meio(ultimo)
        if not perdido:
            self.sem_alinhar = 0
            return None
        # de pé ele vê os 4 ninhos, mas agachado não: a câmera de lado para as pastures,
        # por exemplo. O /home breed põe o personagem de novo no lugar marcado
        self.sem_alinhar += 1
        if self.sem_alinhar >= 2 and not self.jogou_ha_pouco():
            print(f"  agachado, não vejo os 4 ninhos ({self.sem_alinhar}ª rodada seguida): "
                  f"uso o {self.voltar_cmd} para voltar ao lugar marcado")
            self.sem_alinhar = 0
            self.voltar()
        return None

    def voltar_para_o_meio(self, ponta):
        """Com a mira num ninho da ponta (0 ou 3), a mão do personagem ou o painel do
        time podem cobrir o da outra ponta, e sem ver os 4 ninhos o bot não sabe onde
        está: nesse caso, anda um bloco para o meio."""
        if len(visao.achar_ninhos(fundo.ver())) == 4:
            return
        print("  daqui não vejo os 4 ninhos: ando um bloco para o meio das pastures")
        self.andar_de_lado("d" if ponta == 0 else "a", UM_BLOCO)

    def jogou_ha_pouco(self):
        """True se você esteve no Minecraft (ou o bot ligou) nos últimos 5 minutos.

        Ao ligar, conta como se você tivesse acabado de jogar: quase sempre você
        acabou de deixar o personagem lá, ou de jogar com ele em outro lugar.
        """
        return time.time() - max(self.jogou_em, self.esperar_desde) < CORTESIA

    def voltar(self):
        """Usa o /home breed (de frente para as pastures) e espera o teleporte.

        Devolve (imagem, ninhos) do que viu depois. A resposta no chat ("Teleportando
        para a home breed...") não conta: o servidor responde mesmo sem teleportar.
        """
        self.ultima_volta = time.time()
        self.voltas += 1
        print(f"{hora()} {self.voltar_cmd} ({self.voltas}ª vez nesta sessão)")
        if not fundo.limpar_tela():
            raise fundo.Parada(fundo.MENU_PRESO)
        fundo.tecla("t")
        time.sleep(0.6)
        fundo.escrever(self.voltar_cmd)
        time.sleep(0.3)
        fundo.tecla("enter")
        imagem, ninhos = None, []
        # o servidor pode contar uns segundos antes de teleportar, e as mensagens do
        # chat cobrem um pedaço da tela por 10 s
        for _ in range(20):
            self.esperar(1)
            imagem, ninhos = self.olhar_pastures()
            if len(ninhos) == 4:
                self.voltei()
                return imagem, ninhos
        gravador.evento(f"depois do {self.voltar_cmd}: vejo {len(ninhos)} ninhos")
        return imagem, ninhos

    def olhar_pastures(self):
        """(imagem, ninhos): os 4 ninhos, se estão no mesmo lugar em duas imagens
        seguidas; senão, ninhos = [].

        No spawn cheio de gente, 4 coisas cor de palha podem se alinhar por um instante.
        """
        imagem = fundo.ver()
        antes = visao.achar_ninhos(imagem)
        if len(antes) < 4:
            return imagem, []
        self.esperar(0.5)
        imagem = fundo.ver()
        ninhos = visao.achar_ninhos(imagem)
        longe = MESMO_LUGAR * tela.medidas(*imagem.size).mundo
        if len(ninhos) < 4 or any(abs(a["x"] - n["x"]) > longe or abs(a["y"] - n["y"]) > longe
                                  for a, n in zip(antes, ninhos)):
            gravador.evento("4 coisas cor de palha, mas não paradas: não são os ninhos")
            return imagem, []
        return imagem, ninhos

    def voltei(self):
        """Vê as pastures de novo, depois de ter saído delas."""
        if self.fora_desde is not None:
            print(f"  de volta: vejo as 4 pastures (estava fora delas desde "
                  f"{time.strftime('%H:%M', time.localtime(self.fora_desde))})")
        else:
            print("  de volta: vejo as 4 pastures")
        self.sem_ninhos = 0
        self.fora_desde = None
        self.voltar_agora = False
        # o tempo fora das pastures não conta para desconfiar da câmera
        self.ultimo_pego = max(self.ultimo_pego, time.time() - SEM_PEGAR_SUSPEITO / 2)
        self.estado = "coletando os ovos"
        if self.vendedor.desativado is not None or self.vendedor.falhas:
            # o servidor desativou o /sts (ou nem respondia) e mandou todos para o spawn:
            # já reiniciou, então tenta o /sts agora
            self.vendedor.proxima = min(self.vendedor.proxima, time.time())

    def sair_das_pastures(self, vistos):
        """Não vê os 4 ninhos, nem depois de esperar o chat: está fora das pastures (o
        servidor manda todos para o spawn de tempos em tempos). Até voltar, o bot só
        vende e, depois de cada venda, usa o /home breed (a primeira vez, na hora). Se
        você jogou há pouco, o personagem longe delas pode ser de propósito: o /home
        espera 5 min sem você no jogo."""
        if self.fora_desde is not None:
            return
        self.fora_desde = time.time()
        self.voltar_agora = True
        gravador.evento(f"fora das pastures: vejo {vistos} ninhos")
        self.notar_reinicio("spawn")
        print(f"  não vejo as 4 pastures (vejo {vistos}): estou fora delas (no spawn?). Até "
              f"voltar, só vendo e, depois de cada venda, uso o {self.voltar_cmd}")
        if self.jogou_ha_pouco():
            print(f"  você jogou há pouco (ou o bot acabou de ligar): o {self.voltar_cmd} só depois "
                  f"de {CORTESIA // 60} min sem você no jogo")

    def tentar_voltar(self):
        """Fora das pastures: usa o /home breed e olha a tela por até 20 s. True se
        voltou. Não usa se você jogou há pouco (veja CORTESIA), nem com menos de
        VOLTAR_A_CADA desde o anterior (a não ser na primeira tentativa)."""
        if self.jogou_ha_pouco() or (not self.voltar_agora
                                     and time.time() - self.ultima_volta < VOLTAR_A_CADA):
            return False
        self.voltar_agora = False
        self.estado = f"tentando voltar para as pastures ({self.voltar_cmd})"
        imagem, ninhos = self.voltar()
        if len(ninhos) == 4:
            return True
        self.sem_ninhos += 1
        print(f"  ainda não vejo as 4 pastures ({self.sem_ninhos}ª tentativa): uso o "
              f"{self.voltar_cmd} de novo depois da próxima venda")
        if self.sem_ninhos == 1:
            print("  (depois de reiniciar, o servidor demora para o /home funcionar)")
        elif self.sem_ninhos == 5:
            print("  se você não tem a home \"breed\", marque-a de frente para as "
                  "pastures: /sethome breed")
        return False

    def ovo_novo(self):
        """Entre as rodadas, o que a imagem mostra, sem apertar nada: True se um ninho
        tem ovo (fora os vazios de perto há pouco) ou se não vê os 4 ninhos."""
        ninhos = visao.achar_ninhos(fundo.ver())
        if len(ninhos) < 4:
            return True
        agora = time.time()
        novos = [i + 1 for i, n in enumerate(ninhos) if n["ovo"]
                 and agora - self.vazio_de_perto.get(i, 0) >= VAZIO_DE_PERTO]
        if novos:
            gravador.evento(f"olhando as pastures: ovo em {novos}")
        return bool(novos)

    def conferir_carteira(self):
        """Manda o /carteira e anota as moedas (veja carteira.py)."""
        print(hora(), f"conferindo a carteira ({carteira.COMANDO})")
        moedas = carteira.consultar(self.esperar)
        agora = time.time()
        if moedas is None:
            self.falhas_carteira += 1
            gravador.evento("sem ler as moedas na resposta do /carteira")
            if self.falhas_carteira >= carteira.FALHAS_SEGUIDAS:
                espera = carteira.DESISTINDO
                if self.falhas_carteira == carteira.FALHAS_SEGUIDAS:
                    print(f"  não consegui ler a carteira {self.falhas_carteira} vezes "
                          f"seguidas: o rendimento fica pelas vendas; tento a cada "
                          f"{espera // 60} min")
            else:
                espera = carteira.DE_NOVO
                print(f"  não consegui ler as moedas no chat; tento de novo em "
                      f"{espera} s")
            self.proxima_carteira = agora + espera
            return
        self.falhas_carteira = 0
        self.proxima_carteira = agora + carteira.CADA
        self.carteira, self.carteira_em = moedas, agora
        if self.carteira_inicial is None:
            self.carteira_inicial, self.carteira_inicial_em = moedas, agora
            print(f"  Você começou a executar com {carteira.texto(moedas)} na carteira")
        else:
            ganho = moedas - self.carteira_inicial
            print(f"  carteira: {carteira.texto(moedas)} "
                  f"({'+' if ganho >= 0 else '−'}{carteira.texto(abs(ganho))} desde que "
                  f"ligou)")

    def conferir_reinicio(self):
        """Manda o /uar tempo e anota quando o servidor reinicia (veja reinicio.py). Mais
        vezes perto do reinício; passado ele, de novo uns minutos depois."""
        print(hora(), f"conferindo o reinício do servidor ({reinicio.COMANDO})")
        lido = reinicio.consultar(self.esperar)
        agora = time.time()
        if lido is None:
            self.falhas_uar += 1
            gravador.evento("sem ler a resposta do /uar tempo")
            if self.falhas_uar >= reinicio.FALHAS_SEGUIDAS:
                espera = reinicio.CADA
                if self.falhas_uar == reinicio.FALHAS_SEGUIDAS:
                    print(f"  não consegui ler o /uar tempo {self.falhas_uar} vezes seguidas: "
                          f"tento a cada {espera // 60} min")
            else:
                espera = reinicio.DE_NOVO
                print(f"  não consegui ler a resposta no chat; tento de novo em {espera // 60} min")
            self.proxima_uar = agora + espera
            return
        self.falhas_uar = 0
        falta, desde = lido
        self.reinicio_em = agora + falta
        reinicio.anotar("uar", self.reinicio_em, agora - desde if desde is not None else None,
                        agora)
        print(f"  o servidor reinicia às "
              f"{time.strftime('%H:%M', time.localtime(self.reinicio_em))} (em "
              f"{reinicio.duracao(falta)})"
              + (f"; o último foi às {time.strftime('%H:%M', time.localtime(agora - desde))}"
                 if desde is not None else ""))
        if falta <= reinicio.PERTO:
            print("  perto do reinício: o servidor costuma desativar o /sts e mandar todos "
                  "para o spawn; sigo coletando, e volto pelo /home depois")
            self.proxima_uar = agora + min(reinicio.CADA_PERTO, falta + reinicio.DEPOIS)
        else:
            # longe: a cada 30 min, e uma leitura quando faltarem PERTO
            self.proxima_uar = agora + min(reinicio.CADA, falta - reinicio.PERTO + 30)

    def notar_reinicio(self, evento):
        """Anota em reinicios.csv algo que acontece em volta do reinício ("sts
        desativado", "spawn"), com quanto faltava pela última leitura do /uar tempo."""
        reinicio.anotar(evento, self.reinicio_em)
        if self.reinicio_em:
            falta = self.reinicio_em - time.time()
            gravador.evento(f"{evento}: {'faltam' if falta >= 0 else 'passaram'} "
                            f"{reinicio.duracao(abs(falta))} do reinício previsto")

    def reabastecer(self, guardar=()):
        """Traz Magikarps das caixas ativas do PC para o time; antes, leva os slots
        `guardar` (os que ficam) para a caixa de guardar."""
        if not self.vip and not self.so_vender and self.fora_desde is not None:
            # sem VIP, o PC é o ao lado das pastures, e daqui o bot não anda até ele
            if not self.avisou_sem_pc:
                self.avisou_sem_pc = True
                print("  sem VIP e fora das pastures, não tenho como abrir o PC: vendo o "
                      "que está no time")
            return
        self.avisou_sem_pc = False
        print(hora(), "abrindo o PC")
        try:
            trazidos = pc.reabastecer(self.abrir_pc, conferir=not self.boxes_conferidas,
                                      vagas=self.vendedor.vagas, caixas=self.caixas,
                                      guardar=guardar)
        finally:
            self.voltar_do_pc()
        if trazidos is None:
            print("  não consegui abrir o PC; tento de novo depois da próxima venda")
            self.avisar_proxima_venda()
            return None
        else:
            self.boxes_conferidas = True
            print(f"  trouxe {trazidos} Magikarp(s) das caixas "
                  f"{self.caixas.descricao()} para o time")
            if trazidos or self.vendedor.vendeu:
                self.sem_magikarps = False
            elif not self.sem_magikarps:
                self.sem_magikarps = True
                print(f"  AVISO: não achei Magikarp para trazer das caixas "
                      f"{self.caixas.descricao()}; sigo tentando a cada venda")
            if trazidos and not self.vendedor.vendeu:
                # não havia o que vender: tenta assim que os 2:05 da última venda passarem
                self.vendedor.proxima = max(self.vendedor.liberada() - ANTECEDENCIA,
                                            time.time())
            self.conferir_estoque()
        self.avisar_proxima_venda()
        return trazidos

    def conferir_estoque(self):
        """Só vendendo: avisa uma vez (notificação do Windows) quando os Magikarps das
        caixas de pegar dão para menos de ACABANDO de vendas, e quando acabam. Coletando os
        ovos, não precisa: os ovos chocam Magikarps novos (pedido do dono, v5.3)."""
        if not self.so_vender:
            return
        ativas = self.caixas.ativas
        if any(caixa not in pc.estoque for caixa in ativas):
            return  # uma caixa que o bot ainda não contou
        total = sum(pc.estoque[caixa] for caixa in ativas)
        if total * vendedor.ESPERA_VENDA >= ACABANDO:
            self.avisou_acabando = False  # as caixas foram enchidas de novo
            return
        if self.avisou_acabando:
            return
        self.avisou_acabando = True
        if total:
            fim = time.strftime("%H:%M", time.localtime(time.time() + total * vendedor.ESPERA_VENDA))
            texto = (f"Restam uns {total} nas caixas ({self.caixas.descricao()}): dão para "
                     f"vender até umas {fim}.")
        else:
            texto = f"Acabaram os Magikarps das caixas {self.caixas.descricao()}."
        print(f"  AVISO: os Magikarps estão acabando. {texto}")
        self.notificar("Os Magikarps estão acabando", texto, "rendimento")

    def time_cheio(self):
        """O time só tem Pokémon que o bot não vende: leva os Magikarps que ficam (100%,
        shiny, HA) para a caixa de guardar e traz outros. Sem caixa de guardar (ou com
        ela cheia), avisa você uma vez, com uma notificação, e segue coletando os ovos."""
        ficam = self.vendedor.ficam
        if self.caixas.guardar and ficam:
            if time.time() < self.guardar_depois:
                return
            caixa = self.caixas.nome(self.caixas.guardar)
            self.estado = f"guardando os Magikarps que ficam na {caixa}"
            print("  levo para a " + caixa + " os Magikarps que ficam: " + ", ".join(
                f"slot {slot} ({motivo})" for slot, motivo in sorted(ficam.items())))
            if self.reabastecer(guardar=sorted(ficam)):
                self.avisou_time_cheio = False
                return
            # a caixa cheia ou as ativas sem Magikarp: não abre o PC a cada venda
            self.guardar_depois = time.time() + GUARDAR_DE_NOVO
            if self.avisou_time_cheio:
                return
            self.avisou_time_cheio = True
            print(f"  AVISO: não consegui trocar os Magikarps que ficam (a {caixa} está "
                  f"cheia? as caixas {self.caixas.descricao()} sem Magikarp?). Tento de novo "
                  f"em {GUARDAR_DE_NOVO // 60} min; enquanto isso, sigo coletando os ovos.")
            self.notificar("O time está cheio dos que ficam",
                           f"Não consegui levá-los para a {caixa} (cheia?). Tire algum do "
                           "time.", "registro")
            return
        if self.avisou_time_cheio:
            return
        self.avisou_time_cheio = True
        print("  AVISO: o time só tem Pokémon que eu não vendo. "
              + ("Tire algum do time" if self.caixas.guardar else
                 "Escolha uma caixa para guardar os que ficam (Configurações > Nomear "
                 "boxes) ou tire algum do time")
              + "; enquanto isso, sigo coletando os ovos.")
        self.notificar("O time só tem Pokémon que não vendo",
                       "Tire algum do time" if self.caixas.guardar else
                       "Escolha uma caixa de guardar em Nomear boxes, ou tire algum do time.",
                       "registro" if self.caixas.guardar else "configuracoes")

    def abrir_pc(self):
        """Abre o PC. Com VIP: pelo /pc e, se ele não abrir, pelo PC ao lado das
        pastures. Sem VIP: direto pelo PC ao lado delas.

        Devolve a imagem com o PC aberto, ou None. Depois de 2 vezes sem o /pc abrir
        (e sem nunca ter aberto), não tenta mais o /pc nesta ligada (ligar o VIP de novo
        no painel faz tentar outra vez).
        """
        if self.com_voce:
            # você jogando: só o /pc (com VIP), sem andar nem clicar no mundo
            if not self.vip:
                return None
            imagem = pc.abrir_pelo_comando()
            if imagem is None:
                print("  o /pc não abriu")
                if not fundo.limpar_tela():
                    raise fundo.Parada(fundo.MENU_PRESO)
            return imagem
        if self.vip and self.comando_pc is not False:
            imagem = pc.abrir_pelo_comando()
            if imagem is not None:
                self.comando_pc = True
                return imagem
            print("  o /pc não abriu")
            if not fundo.limpar_tela():
                raise fundo.Parada(fundo.MENU_PRESO)
            # longe das pastures, pode ser só o servidor voltando do reinício
            if self.comando_pc is None and self.fora_desde is None and not self.so_vender:
                self.falhas_do_comando += 1
                if self.falhas_do_comando >= 2:
                    self.comando_pc = False
                    print("  o /pc não funciona aqui (o VIP acabou?): daqui em diante uso só "
                          "o PC ao lado das pastures")
        if self.so_vender and self.vip:
            print("  só vendendo, o PC abre só pelo /pc")
            return None
        if self.so_vender:
            return self.abrir_pc_da_frente()
        if self.fora_desde is not None:
            print("  longe das pastures, não tenho como chegar ao PC ao lado delas")
            return None
        return self.abrir_pc_ao_lado()

    def abrir_pc_ao_lado(self):
        """Anda até um dos PCs ao lado das pastures e clica nele com o botão direito.

        Eles ficam na fileira dos ninhos: um logo à direita do 4º e outro logo à
        esquerda do 1º. O bot fica na frente do ninho da ponta, vendo os 4 ninhos, e
        anda 1 bloco para o lado sem olhar (dali, a mão do personagem ou o painel do
        time cobrem o ninho da outra ponta). Tenta primeiro o PC que abriu da última
        vez. Devolve a imagem com o PC aberto, ou None.
        """
        print("  indo ao PC ao lado das pastures")
        lados = [("da direita", 3, "d", "a"), ("da esquerda", 0, "a", "d")]
        if self.pc_do_lado == "da esquerda":
            lados.reverse()
        for lado, ninho, ida, volta in lados:
            if not self.alinhar(ninho):
                print(f"  não consegui ficar na frente da pasture {ninho + 1}, ao lado do "
                      f"PC {lado}")
                continue
            self.andar_de_lado(ida, UM_BLOCO)
            self.volta_do_pc = (volta, ninho)  # o reabastecer volta depois
            imagem = self._clicar_no_pc(f"{lado} das pastures")
            if imagem is not None:
                self.pc_do_lado = lado
                return imagem
            self.voltar_do_pc()
        return None

    def voltar_do_pc(self):
        """Volta do PC ao lado das pastures para a frente do ninho da ponta (e, se de
        lá não vir os 4 ninhos, um bloco mais para o meio). Se você está no jogo, o
        personagem fica onde está."""
        if self.volta_do_pc is None:
            return
        tecla, ninho = self.volta_do_pc
        self.volta_do_pc = None
        if fundo.motivo_para_esperar():
            return
        self.andar_de_lado(tecla, UM_BLOCO)
        self.voltar_para_o_meio(ninho)

    def _clicar_no_pc(self, onde):
        """Botão direito no PC que está na mira. A imagem com ele aberto, ou None."""
        fundo.clicar_direito()
        imagem = pc.esperar_abrir()
        if imagem is not None:
            print(f"  abri o PC {onde}")
            return imagem
        print(f"  o PC {onde} não abriu")
        if not fundo.limpar_tela():
            raise fundo.Parada(fundo.MENU_PRESO)
        return None

    def abrir_pc_da_frente(self):
        """Só vender, sem VIP: o personagem fica parado de frente para o PC, e o bot
        clica nele com o botão direito. Se ele não abrir (o servidor mandou todos para o
        spawn?), usa o /home pc, que deixa o personagem de frente para o PC, e tenta de
        novo. A imagem com o PC aberto, ou None."""
        imagem = self._clicar_no_pc("da sua frente")
        if imagem is not None:
            self.ida_ao_pc_agora = True
            return imagem
        if not self.ir_ao_pc():
            return None
        for _ in range(TENTATIVAS_NO_PC):
            imagem = self._clicar_no_pc("da sua frente")
            if imagem is not None:
                self.ida_ao_pc_agora = True
                return imagem
        print(f"  deixe o personagem parado de frente para o PC, olhando para ele, e "
              f"marque ali a home: /sethome {self.home_pc}")
        return None

    def ir_ao_pc(self, agora=False):
        """Usa o /home pc e espera o teleporte. False se não usou: você jogou há pouco
        (o personagem longe do PC pode ser de propósito) ou faz menos de VOLTAR_A_CADA
        desde o anterior (a não ser na primeira vez, ou `agora`)."""
        if not agora:
            if self.jogou_ha_pouco():
                print(f"  você jogou há pouco: o {self.pc_cmd} só depois de "
                      f"{CORTESIA // 60} min sem você no jogo")
                return False
            if (not self.ida_ao_pc_agora
                    and time.time() - self.ultima_ida_ao_pc < VOLTAR_A_CADA):
                print(f"  uso o {self.pc_cmd} de novo depois da próxima venda")
                return False
        self.ida_ao_pc_agora = False
        self.ultima_ida_ao_pc = time.time()
        print(f"{hora()} {self.pc_cmd} (para ficar de frente para o PC)")
        if not fundo.limpar_tela():
            raise fundo.Parada(fundo.MENU_PRESO)
        fundo.tecla("t")
        time.sleep(0.6)
        fundo.escrever(self.pc_cmd)
        time.sleep(0.3)
        fundo.tecla("enter")
        self.esperar(ESPERA_TELEPORTE)
        return True

    def atender(self, acao):
        """Uma ação pedida no modo desenvolvedor do painel, na hora, sem esperar os
        tempos do bot. Devolve o motivo se o bot precisar parar."""
        if acao == "testar":  # o botão "Testar configuração" (não é do modo desenvolvedor)
            self.testar_configuracao()
            return None
        print(f"{hora()} modo desenvolvedor: {acao}")
        motivo = None
        if acao == "vender":
            motivo = self.vender()
        elif acao == "pc":
            self.reabastecer()
        elif acao == "abrir_pc":
            imagem = self.abrir_pc()
            try:
                if imagem is not None:
                    caixa = pc.caixa_atual(imagem, self.caixas)
                    print("  o PC abriu: " + (f"caixa {caixa}, {self.caixas.nome(caixa)}"
                                              if caixa else "numa caixa que não reconheço")
                          + f", vagas no time: {pc.vagas_no_time(imagem) or 'nenhuma'}")
                    pc._fechar()
            finally:
                self.voltar_do_pc()
        elif acao == "guardar":
            if not self.caixas.guardar:
                print("  escolha a caixa de guardar em Configurações > Nomear boxes")
            elif not self.vendedor.ficam:
                print("  a última ida ao /sts não viu Magikarp que fica (100%, shiny, HA) "
                      "no time: use \"Vender agora\" antes")
            else:
                self.reabastecer(guardar=sorted(self.vendedor.ficam))
        elif acao == "coletar":
            motivo = self.rodada()
            self.proxima_coleta = time.time() + INTERVALO
        elif acao == "olhar":
            ninhos = visao.achar_ninhos(fundo.ver())
            print(f"  vejo {len(ninhos)} ninhos" + (": " + ", ".join(
                f"pasture {i + 1} {'com' if n['ovo'] else 'sem'} ovo"
                for i, n in enumerate(ninhos)) if len(ninhos) == 4 else ""))
        elif acao == "carteira":
            self.conferir_carteira()
        elif acao == "home_pastures":
            imagem, ninhos = self.voltar()
            print(f"  depois do {self.voltar_cmd}, vejo {len(ninhos)} ninhos")
        elif acao == "home_pc":
            self.ir_ao_pc(agora=True)
        elif acao == "spawn":
            if self.so_vender:
                print("  só vendendo, o bot não olha as pastures: na próxima ida ao PC, se "
                      "ele não abrir, usa o " + self.pc_cmd)
            else:
                self.fora_desde = None
                self.sair_das_pastures(0)
        elif acao == "esperas":
            agora = time.time()
            self.vendedor.proxima = min(self.vendedor.proxima, agora)
            self.proxima_coleta = self.proximo_olhar = self.proxima_carteira = 0.0
            self.jogou_em = self.esperar_desde = 0.0
            self.ultima_volta = self.ultima_ida_ao_pc = self.proxima_com_voce = 0.0
            self.voltar_agora = self.ida_ao_pc_agora = True
            self.vazio_de_perto.clear()
            print("  zerei as esperas: venda, coleta, olhada, carteira, homes e o tempo "
                  "depois de você jogar")
        else:
            print(f"  ação desconhecida: {acao}")
        return motivo

    def vender(self):
        """Uma ida ao /sts e, se vendeu ou viu vaga, ao PC; fora das pastures, depois
        tenta voltar. Devolve o motivo se o bot precisar parar."""
        self.estado = "vendendo no /sts"
        print(hora(), "abrindo o /sts")
        desativado = self.vendedor.desativado
        motivo = self.vendedor.tentar()
        if desativado is None and self.vendedor.desativado is not None:
            self.notar_reinicio("sts desativado")
        if self.vendedor.vendeu:
            # há Magikarps de novo: com você jogando, o /sts volta a cada 2:05
            self.aguardando_magikarps = False
            self.proxima_com_voce = 0.0
        if not motivo and self.vendedor.tem_vaga:
            self.estado = f"trazendo Magikarps das caixas {self.caixas.descricao()}"
            self.reabastecer()
        elif not motivo and self.vendedor.bloqueado:
            self.time_cheio()
        if not self.vendedor.bloqueado:
            self.avisou_time_cheio = False
        if (not motivo and self.fora_desde is not None
                and not self.so_vender and self.tentar_voltar()):
            self.proxima_coleta = 0.0  # de volta: coleta já
        return motivo

    def vender_com_voce(self):
        """O /sts enquanto você joga (a opção do painel). Só na hora da venda e numa pausa
        sua (PAUSA_SUA sem teclado e mouse), com o jogo sem menu nem chat aberto: o bot
        não digita no meio das suas teclas nem num chat que você está escrevendo.

        Vende só Magikarp, pelas mesmas regras de sempre (regras.py): os outros Pokémon do
        time, os da sua exploração, nunca. Traz outros Magikarps pelo /pc (e guarda os que
        ficam na caixa de guardar). Só com VIP: sem o /pc, explorando, o bot não teria de
        onde trazer Magikarps (pedido do dono, v5.4). O aviso na tela serve também para
        você vender à mão: o bot percebe (vigiar_venda_sua) e segue. Devolve o motivo se o
        bot precisar parar."""
        if not self.vip:
            self.aviso = None
            return None
        v = self.vendedor
        agora = time.time()
        alvo = max(self.proxima_com_voce, v.proxima, v.liberada())
        if agora < alvo:
            # o aviso na tela, uns segundos antes: dá tempo de você soltar as teclas
            falta = alvo - agora
            self.aviso = (f"/sts em {math.ceil(falta)} s", SOLTE) if falta <= AVISO_ANTES else None
            if not self.trazer_na_pausa:
                return None
        else:
            self.aviso = ("Hora do /sts", PARE)
        if fundo.parado_ha() < PAUSA_SUA:
            return None
        with fundo.mesmo_com_voce():
            imagem = fundo.ver()
            if (not visao.mira_visivel(imagem) or visao.chat_aberto(imagem)
                    or visao.qual_tela(imagem) or fundo.parado_ha() < PAUSA_SUA):
                return None  # um menu, o chat, a pausa ou você mexendo: espera
            self.com_voce = True
            # o aviso some antes de o /sts abrir: uma janela que se mexe por cima do jogo
            # em foco faz o Windows devolver ao jogo a posição do seu mouse, e a dica do
            # Pokémon sumiria (foi o que aconteceu no primeiro teste, em 20/12/2026)
            self.aviso = None
            try:
                if agora < alvo:
                    return self._trazer_com_voce()
                return self._vender_com_voce()
            except (fundo.Indisponivel, fundo.Desligado):
                self._fechar_o_que_abri()
                raise
            finally:
                self.com_voce = False
                self.aviso = None

    def _trazer_com_voce(self):
        """Depois de uma venda sua à mão: traz outro Magikarp pelo /pc, numa pausa sua."""
        self.trazer_na_pausa = False
        self.estado = f"trazendo Magikarps das caixas {self.caixas.descricao()} (/pc)"
        print(hora(), "trazendo pelo /pc o Magikarp da sua venda")
        self.reabastecer()
        return None

    def _vender_com_voce(self):
        v = self.vendedor
        self.estado = "vendendo no /sts enquanto você joga"
        print(hora(), "abrindo o /sts enquanto você joga")
        falhas, recusas = v.falhas, v.nao_confirmadas
        motivo = v.tentar()
        if v.nao_confirmadas > recusas:
            # com você jogando, a recusa quase sempre é uma venda sua à mão há pouco (que
            # o bot não chegou a ver): não conta para parar, e a próxima é em 2:05
            v.nao_confirmadas = recusas
            print("  (com você jogando: provavelmente você vendeu à mão há pouco; não "
                  "conto como recusa)")
        if v.falhas > falhas:
            # o /sts não abriu (uma tecla sua no meio, por exemplo): não conta para parar
            v.falhas = falhas
            self.falhas_com_voce += 1
            if self.falhas_com_voce >= FALHAS_JOGANDO:
                self.falhas_com_voce = 0
                self.proxima_com_voce = time.time() + vendedor.TENTAR_DE_NOVO
                print(f"  o /sts não abriu {FALHAS_JOGANDO} vezes com você jogando: tento de "
                      f"novo às {time.strftime('%H:%M:%S', time.localtime(self.proxima_com_voce))}")
            return motivo
        if motivo:
            return motivo
        self.falhas_com_voce = 0
        trazidos = None
        if v.tem_vaga:
            self.trazer_na_pausa = False
            self.estado = f"trazendo Magikarps das caixas {self.caixas.descricao()} (/pc)"
            trazidos = self.reabastecer()
        elif v.bloqueado:
            self.time_cheio()
        if v.vendeu or trazidos:
            self.aguardando_magikarps = False
            self.sem_dica = 0
            return None
        if v.nao_lidos == 5 and self.sem_dica < 1:
            # nenhuma dica reconhecida: pode ser a dica que não apareceu (você mexeu o
            # mouse?), e não o time sem Magikarp. Tenta mais uma vez daqui a pouco
            self.sem_dica += 1
            self.proxima_com_voce = time.time() + 20
            print("  não reconheci nenhum Pokémon do time: tento de novo em 20 s")
            return None
        self.sem_dica = 0
        # nada para vender no time (e nada trazido do PC): aguarda novos Magikarps
        self.proxima_com_voce = time.time() + SEM_MAGIKARP_JOGANDO
        if not self.aguardando_magikarps:
            self.aguardando_magikarps = True
            print("  não há Magikarp para vender no time nem nas caixas: aguardo novos "
                  f"Magikarps e confiro de novo a cada {SEM_MAGIKARP_JOGANDO // 60} min")
        return None

    def _fechar_o_que_abri(self):
        """Interrompido com você no jogo: fecha o /sts ou o PC que o bot abriu (um menu
        seu, ele não fecha)."""
        try:
            with fundo.mesmo_com_voce():
                imagem = fundo.ver()
                if vendedor.tela_sts(imagem) or pc.aberto(imagem):
                    fundo.tecla("esc")
        except (fundo.Indisponivel, fundo.Parada, OSError):
            pass

    # ----- o botão Pausar (e Ctrl+Alt+P): o bot fica parado um tempo -----

    def pausar(self, segundos=PAUSA):
        self.pausado_ate = time.time() + segundos
        self.aviso = None
        ate = time.strftime('%H:%M', time.localtime(self.pausado_ate))
        print(f"{hora()} pausado por você até {ate}")
        self.notificar(f"Pausado até {ate}",
                       self.resumo_curto() + " " + self.plano(self.pausado_ate), "rendimento")

    def retomar(self):
        if self.pausado():
            self.pausado_ate = 0.0
            print(f"{hora()} pausa encerrada por você")

    def pausado(self):
        return time.time() < self.pausado_ate

    def motivo_da_pausa(self):
        """Por que esperar, se você pausou o bot (o teste da configuração passa)."""
        if not self.pausado() or self.pedidos:
            return None
        return f"pausado por você até {time.strftime('%H:%M', time.localtime(self.pausado_ate))}"

    # ----- o botão "Testar configuração" -----

    def testar_configuracao(self):
        """Confere de uma vez o que o bot precisa, e escreve no Registro um item por
        linha (✔ certo, ! aviso, ✘ a corrigir): o jogo aberto, F3+P, a tela, o chat, as
        pastures, o /sts e o PC com as caixas de "Nomear boxes" (contando os Magikarps).
        Não vende, não traz nem guarda nada, e não usa o /home (tiraria o personagem do
        lugar). Devolve quantos itens estão a corrigir."""
        erros = 0

        def item(certo, texto, aviso=False):
            nonlocal erros
            erros += not certo and not aviso
            print(f"  {'✔' if certo else '!' if aviso else '✘'} {texto}")
            return certo

        print(f"{hora()} testando a configuração")
        try:
            if not item(fundo._janela() is not None, "o Minecraft está aberto"):
                return self._fim_do_teste(erros)
            item(True, f"jogo: {fundo.descricao_do_jogo()}")
            espera = fundo.motivo_para_esperar()
            if espera and espera != fundo.EM_USO:
                item(False, espera)
                return self._fim_do_teste(erros)
            item(not fundo.pausa_ao_perder_foco(),
                 "F3+P apertado (a pausa ao perder o foco desligada)")
            largura, altura = fundo.tamanho()
            t = tela.medidas(largura, altura)
            problema = t.problema()
            item(problema is None, problema or f"tela {largura}x{altura}, interface {t.escala}")
            aviso = vendedor.aviso_do_chat(t.escala)
            item(aviso is None, aviso or "o chat dá para ler", aviso=True)
            if tela.arquivo_opcoes() is None:
                item(False, "não achei o options.txt do jogo: conto com interface automática, "
                     "FOV 110 e F3+P", aviso=True)
            if problema or fundo.pausa_ao_perder_foco():
                return self._fim_do_teste(erros)
            if fundo.motivo_para_esperar() == fundo.EM_USO:
                item(False, "você está no Minecraft: clique em outra janela para eu conferir "
                     "as pastures, o /sts e o PC", aviso=True)
                return self._fim_do_teste(erros)
            if not fundo.limpar_tela():
                item(False, "um menu do jogo não fecha")
                return self._fim_do_teste(erros)
            if not self.so_vender:
                _, ninhos = self.olhar_pastures()
                item(len(ninhos) == 4, "vejo as 4 pastures" if len(ninhos) == 4 else
                     f"não vejo as 4 pastures (vejo {len(ninhos)}): deixe o personagem de "
                     f"frente para elas, ou use o /home {self.home_pastures}")
            self._testar_sts(item)
            self._testar_pc(item)
            item(False, f"as homes (/home {self.home_pastures} e /home {self.home_pc}) não "
                 "confiro: o /home tiraria o personagem do lugar", aviso=True)
        except fundo.Parada as erro:
            item(False, str(erro))
        except fundo.Indisponivel as erro:
            item(False, f"parei no meio: {erro}", aviso=True)
        return self._fim_do_teste(erros)

    def _fim_do_teste(self, erros):
        print("  " + ("tudo certo para ligar" if not erros else
                      f"{erros} item(ns) a corrigir (os marcados com ✘)"))
        return erros

    def _testar_sts(self, item):
        """Abre o /sts e fecha, sem clicar em nada."""
        fundo.tecla("t")
        time.sleep(0.6)
        fundo.escrever("/sts")
        time.sleep(0.3)
        fundo.tecla("enter")
        time.sleep(2)
        imagem = fundo.ver()
        if vendedor.tela_sts(imagem):
            item(True, "o /sts abre")
            fundo.tecla("esc")
            time.sleep(0.8)
        elif vendedor.sts_desativado(imagem):
            item(False, "o /sts está desativado agora pelo servidor (antes de reiniciar)",
                 aviso=True)
        else:
            item(False, "o /sts não abriu")
            if visao.chat_aberto(imagem):
                fundo.tecla("esc")
                time.sleep(0.6)
        if not fundo.limpar_tela():
            raise fundo.Parada(fundo.MENU_PRESO)

    def _testar_pc(self, item):
        """Abre o PC como o bot abre (o /pc, o PC ao lado das pastures ou o da frente) e
        passa por todas as caixas de "Nomear boxes", contando os Magikarps das de pegar."""
        try:
            imagem = self.abrir_pc()
            if not item(imagem is not None, "o PC abre (" + (
                    "/pc" if self.comando_pc else "o PC da frente" if self.so_vender
                    else "o PC ao lado das pastures") + ")" if imagem is not None else
                    "o PC não abriu" + ("" if self.vip else
                                        ": sem VIP, veja onde fica o PC no LEIA-ME")):
                return
            try:
                for caixa in self.caixas.todas():
                    imagem = pc.ir_para(caixa, imagem, self.caixas)
                    if imagem is None:
                        item(False, "o PC fechou enquanto eu passava de caixa")
                        return
                    if caixa in self.caixas.ativas:
                        pc.estoque[caixa] = pc.contar(imagem)
                        item(True, f"{self.caixas.nome(caixa)}: {pc.estoque[caixa]} "
                             "Magikarp(s) para trazer")
                    else:
                        item(True, f"{self.caixas.nome(caixa)}: a caixa de guardar existe")
            finally:
                pc._fechar()
        finally:
            self.voltar_do_pc()
        self.boxes_conferidas = True

    def vigiar_venda_sua(self, imagem):
        """Com você jogando: percebe a venda que você faz à mão no /sts (o aviso na tela é
        para isso: você vende, ou o bot vende por você). A confirmação aberta sem o bot e
        depois fechada conta como venda sua: o bot segue o ritmo dela (a próxima 2:05
        depois) e, com VIP, traz outro Magikarp pelo /pc na próxima pausa sua."""
        if imagem is None:
            return
        if vendedor.confirmacao_aberta(imagem):
            self.confirmacao_sua = time.time()
            return
        if self.confirmacao_sua is None:
            return
        quando, self.confirmacao_sua = self.confirmacao_sua, None
        v = self.vendedor
        if time.time() - quando > 10 or quando < v.ultima_venda + 60:
            return  # vista há muito tempo, ou logo depois de uma venda: não foi venda
        v.ultima_venda = quando
        v.proxima = v.liberada() - vendedor.ANTECEDENCIA
        v.nao_confirmadas = 0
        v.tem_vaga = True
        self.vendas_suas += 1
        self.proxima_com_voce = 0.0
        self.trazer_na_pausa = self.vip
        self.aviso = None
        print(f"{hora()} você vendeu à mão no /sts (vi a confirmação): sigo o ritmo, a "
              f"próxima às {time.strftime('%H:%M:%S', time.localtime(v.liberada()))}"
              + ("; trago outro Magikarp pelo /pc numa pausa sua" if self.vip else ""))

    def jogando(self):
        """Uma volta do laço com você no jogo e o "/sts enquanto joga" ligado. Devolve o
        motivo se o bot precisar parar."""
        self.no_meio = True
        try:
            self.vigiar_venda_sua(fundo.olhar())
            return self.vender_com_voce()
        except fundo.Indisponivel as erro:
            print(f"  interrompido: {erro}")
            fundo.soltar_tudo()
            return None
        except fundo.Parada as erro:
            return str(erro)
        finally:
            self.no_meio = False

    def avisar_proxima_venda(self):
        quando = self.proxima_venda()
        if quando <= time.time():
            print("  próxima venda: agora")
        else:
            print(f"  próxima venda às {time.strftime('%H:%M:%S', time.localtime(quando))}")

    def resumo(self):
        """O estado do bot, para a gravação."""
        agora = time.time()
        v = self.vendedor
        linhas = [
            f"Estado: {self.estado}",
            f"Vendendo de verdade: {v.real}; VIP: {self.vip}; volta a agir depois que "
            f"você sai do Minecraft: {tempo_de_retomar(self.respiro)}; vende 100%: "
            f"{self.vendedor.vender_100}; só vender (sem coletar): {self.so_vender}",
            "Fora das pastures: " + (time.strftime("desde %H:%M:%S", time.localtime(
                self.fora_desde)) if self.fora_desde is not None else "não"),
            "Carteira: " + (f"começou com {carteira.texto(self.carteira_inicial)}, agora "
                            f"{carteira.texto(self.carteira)} (lida às "
                            + time.strftime("%H:%M:%S", time.localtime(self.carteira_em))
                            + ")" if self.carteira_inicial is not None
                            else f"ainda não lida ({self.falhas_carteira} falhas)"),
            f"Tentativas seguidas de voltar para as pastures sem conseguir: "
            f"{self.sem_ninhos}; {self.voltar_cmd} nesta sessão: {self.voltas}",
            f"Último ovo visto: há {(agora - self.ultimo_ovo) / 60:.1f} min; último pego: "
            f"há {(agora - self.ultimo_pego) / 60:.1f} min; vazios de perto há pouco: "
            f"{sorted(i + 1 for i, t in self.vazio_de_perto.items() if agora - t < VAZIO_DE_PERTO)}",
            f"Ovos coletados nesta sessão: {self.ovos}; /pc: "
            f"{ {None: 'ainda não sei', True: 'funciona', False: 'não funciona'}[self.comando_pc]}; "
            f"caixas conferidas: {self.boxes_conferidas}; caixas: as ativas "
            f"{self.caixas.descricao()}, a de guardar "
            f"{self.caixas.nome(self.caixas.guardar) if self.caixas.guardar else 'nenhuma'}",
            f"Vendas nesta sessão: {v.quantidade} ({v.total}); /sts sem abrir seguidos: "
            f"{v.falhas}; vendas não confirmadas seguidas: {v.nao_confirmadas}; time só "
            f"com Pokémon que não vendo: {v.bloqueado}; /sts desativado pelo servidor: "
            + (time.strftime("desde %H:%M:%S", time.localtime(v.desativado))
               if v.desativado is not None else "não"),
            "Próxima venda: " + time.strftime("%H:%M:%S", time.localtime(self.proxima_venda())),
        ]
        try:
            linhas.append(f"Windows: {fundo.estado_do_windows()}")
            largura, altura = fundo.tamanho()
            t = tela.medidas(largura, altura)
            linhas.append(f"Tela do jogo: {largura}x{altura}, interface {t.escala} "
                          f"(grade {t.gui[0]}x{t.gui[1]}), mundo x{t.mundo:.3f}")
        except Exception as erro:  # sem o jogo aberto, por exemplo
            linhas.append(f"Tela do jogo: indisponível ({erro})")
        opcoes = tela.opcoes(agora=True)
        linhas.append("Opções do jogo: " + ", ".join(
            f"{chave}={opcoes.get(chave, '?')}" for chave in
            ("pauseOnLostFocus", "guiScale", "fov", "forceUnicodeFont", "lang",
             "menuBackgroundBlurriness", "chatVisibility", "chatOpacity", "chatScale",
             "chatWidth")) + f" (de {tela.arquivo_opcoes()})")
        return "\n".join(linhas)

    def _parou(self, motivo):
        """Anota a parada e grava a pasta com o que houve."""
        self.motivo_parada = motivo
        print(f"{hora()} PAROU: {motivo}")
        pasta = gravador.salvar(motivo, self.resumo())
        if pasta:
            print(f"  o que houve está gravado em: {onde(pasta)}")
        self.notificar("O carsex parou", motivo[0].upper() + motivo[1:], "registro")

    def limpar_antigos(self):
        """Ao ligar: apaga as imagens da depuração e as paradas com mais de 7 dias."""
        arquivos, pastas, apagados = gravador.limpar_antigos(DEPURACAO)
        if arquivos or pastas:
            print(f"  limpei o que tinha mais de {gravador.GUARDAR_DIAS} dias: {arquivos} "
                  f"imagem(ns) da depuração e {pastas} parada(s) gravada(s) "
                  f"({apagados / 1e6:.0f} MB)")

    def executar(self):
        try:
            self.limpar_antigos()
        except OSError:
            pass
        gravador.iniciar_fotos(fundo.foto, lambda: f"{self.estado}; {fundo.estado_do_windows()}")
        try:
            self._executar()
        finally:
            gravador.parar_fotos()
            self.desligou_em = time.time()
            if self.motivo_parada is None:  # parou sozinho: já avisou o motivo
                self.notificar("carsex desligado", self.resumo_curto(), "rendimento")
            v = self.vendedor
            # para o painel mostrar quanto rendeu "da vez anterior" (sessoes.csv)
            if v.real and (v.quantidade or self.desligou_em - self.ligou_em >= 60):
                vendedor.registrar_sessao(self.ligou_em, self.desligou_em, v.quantidade,
                                          v.total, self.ovos, self.carteira_inicial,
                                          self.carteira)

    def _executar(self):
        print(f"{hora()} ligado: " + ("vendendo de verdade" if self.vendedor.real
                                      else "modo teste, não vende"))
        versao = gravador.qual_versao()
        gravador.evento(f"carsex {lugares.VERSAO}, versão do bot {versao}; "
                        f"{fundo.estado_do_windows()}")
        if versao != gravador.CARREGADA:
            print("  aviso: o código do bot mudou depois que ele abriu, e ele continua com o "
                  "de antes. Para usar o novo, feche o bot e abra de novo.")
        try:
            largura, altura = fundo.tamanho()
            t = tela.medidas(largura, altura)
            fov = 70 + 40 * tela._numero(tela.opcoes().get("fov"), 1)
            print(f"  jogo: {fundo.descricao_do_jogo()}; área {largura}x{altura}, "
                  f"interface {t.escala}, FOV {fov:.0f}")
            aviso = vendedor.aviso_do_chat(t.escala)
            if aviso:
                print(f"  aviso: {aviso}. Assim o bot não percebe quando o servidor desativa "
                      "o /sts, perto de reiniciar: depois de 5 tentativas, tenta a cada 3 min")
        except Exception as erro:  # sem o jogo aberto, por exemplo: o laço avisa
            gravador.evento(f"sem a descrição do jogo: {erro}")
        if fundo.pausa_ao_perder_foco():
            self._parou("o jogo pausa quando você usa outra janela: aperte F3+P nele")
            return
        if tela.arquivo_opcoes() is None:
            print("  aviso: não achei o options.txt do jogo; contando com interface "
                  "automática, FOV 110 e F3+P já apertado")
        if fundo.motivo_para_esperar() != fundo.EM_USO:
            fundo.soltar_tudo(todas=True)  # se uma execução anterior caiu com o Shift apertado
        self.avisar_proxima_venda()
        visto = reinicio.estimativa()
        if visto:
            print(f"  o reinício do servidor: {visto}")
        esperando = None
        try:
            while True:
                motivo = self.motivo_da_pausa() or fundo.motivo_para_esperar()
                jogando_e_vendendo = (motivo == fundo.EM_USO and self.vender_jogando
                                      and self.vip)
                if not jogando_e_vendendo:
                    self.aviso = None  # o aviso na tela é só com você jogando
                if motivo == fundo.EM_USO:
                    self.jogou_em = time.time()
                    if self.vender_jogando and self.vip and not self.pedidos:
                        parar = self.jogando()
                        if parar:
                            self._parou(parar)
                            break
                        if self.vender_jogando and self.vip:
                            motivo = ("você está jogando: aguardando novos Magikarps no time"
                                      if self.aguardando_magikarps else
                                      "você está jogando: o /sts segue a cada 2:05")
                elif (not motivo and not self.pedidos
                      and time.time() - max(self.jogou_em, self.esperar_desde) < self.respiro):
                    motivo = (saiu_ha_pouco(self.respiro) if self.jogou_em > self.esperar_desde
                              else acabou_de_ligar(self.respiro))
                if motivo:
                    if motivo != esperando:
                        print(f"{hora()} esperando: {motivo}")
                        gravador.evento(f"esperando: {fundo.estado_do_windows()}")
                        esperando = motivo
                    self.estado = f"esperando: {motivo}"
                    # com você jogando, meio segundo: dá para ver a sua venda à mão no /sts
                    self.esperar(0.5 if jogando_e_vendendo else 1)
                    continue
                if esperando:
                    print(f"{hora()} retomando")
                    esperando = None
                    self.esperar(1)
                motivo = None
                agora = time.time()
                self.no_meio = True
                try:
                    if self.pedidos:
                        motivo = self.atender(self.pedidos.popleft())
                    elif agora >= self.proxima_carteira and (
                            self.carteira_inicial is None
                            or self.vendedor.proxima - agora > 15):
                        # o primeiro comando da ligada; depois, longe da hora da venda
                        self.estado = f"conferindo a carteira ({carteira.COMANDO})"
                        self.conferir_carteira()
                    elif (agora >= self.proxima_uar
                          and self.vendedor.proxima - agora > 15):
                        self.estado = f"conferindo o reinício do servidor ({reinicio.COMANDO})"
                        self.conferir_reinicio()
                    elif agora >= self.vendedor.proxima:
                        motivo = self.vender()
                    elif self.so_vender:
                        pass
                    elif self.fora_desde is not None:
                        if (self.voltar_agora and not self.jogou_ha_pouco()
                                and self.vendedor.proxima - agora > FOLGA_VOLTAR):
                            if self.tentar_voltar():
                                self.proxima_coleta = 0.0
                        elif agora >= self.proximo_olhar:
                            # você pode ter trazido o personagem, ou o teleporte demorou
                            self.proximo_olhar = agora + OLHAR
                            if len(self.olhar_pastures()[1]) == 4:
                                self.voltei()
                                self.proxima_coleta = 0.0
                    elif (agora >= self.proxima_coleta
                          and self.vendedor.proxima - agora > FOLGA_VENDA):
                        self.estado = "coletando os ovos"
                        motivo = self.rodada()
                        self.proxima_coleta = time.time() + INTERVALO
                        self.proximo_olhar = time.time() + OLHAR
                    elif (agora >= self.proximo_olhar
                          and self.vendedor.proxima - agora > FOLGA_VENDA):
                        # entre as rodadas: um ovo novo (ou os ninhos sumiram) começa uma já
                        self.proximo_olhar = agora + OLHAR
                        if self.ovo_novo():
                            self.proxima_coleta = 0.0
                except fundo.Indisponivel as erro:
                    if str(erro) == fundo.EM_USO:
                        self.jogou_em = time.time()
                    print(f"  interrompido: {erro}")
                    fundo.soltar_tudo()
                except fundo.Parada as erro:
                    motivo = str(erro)
                self.no_meio = False
                if motivo:
                    self._parou(motivo)
                    break
                if self.so_vender:
                    self.estado = ("só vendendo: o servidor desativou o /sts"
                                   if self.vendedor.desativado is not None
                                   else "só vendendo: aguardando a próxima venda")
                elif self.fora_desde is not None and self.jogou_ha_pouco():
                    self.estado = (f"fora das pastures: vendendo; o {self.voltar_cmd} só depois de "
                                   f"{CORTESIA // 60} min sem você no jogo")
                elif self.fora_desde is not None:
                    self.estado = f"fora das pastures: vendendo e voltando ({self.voltar_cmd})"
                elif self.vendedor.desativado is not None:
                    self.estado = "o servidor desativou o /sts: só coletando os ovos"
                else:
                    self.estado = "de olho nas pastures, aguardando ovo ou a venda"
                self.esperar(0.2)
        except KeyboardInterrupt:
            print("\nParado (Ctrl+C).")
        except fundo.Desligado:
            fundo.soltar_tudo()
            if self.no_meio:
                # parou no meio de uma ação, talvez com o /sts aberto: fecha. Parado
                # esperando, não toca no jogo (o menu aberto pode ser seu)
                try:
                    fundo.limpar_tela()
                except (fundo.Indisponivel, fundo.Parada):
                    pass
            print(f"{hora()} desligado")
        finally:
            fundo.soltar_tudo()
            print(self.vendedor.resumo())


class _Tambem:
    """Pelo terminal, o que aparece na tela vai também para a gravação."""

    def __init__(self, saida):
        self.saida = saida

    def write(self, texto):
        gravador.saida(texto)
        return self.saida.write(texto)

    def flush(self):
        self.saida.flush()


if __name__ == "__main__":
    ctypes.windll.user32.SetProcessDPIAware()
    sys.stdout = _Tambem(sys.stdout)
    print(__doc__)
    bot = Bot("--vender" in sys.argv[1:])
    try:
        bot.executar()
    except Exception:
        import traceback
        print(traceback.format_exc())
        gravador.salvar("erro inesperado", bot.resumo())
        raise
