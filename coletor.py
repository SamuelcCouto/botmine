"""carsex: coleta os ovos de 4 pastures e vende Magikarps no /sts, em segundo plano.

Vende um Magikarp a cada 2:05 (os 2 min do /sts mais 5 s de folga). Depois de
cada venda, traz Magikarps das Box 1, 2 e 3 do PC para os slots vazios do time:
pelo /pc ou, se ele não funcionar, pelo PC ao lado das pastures.
Nunca vende o slot 1 (Litwick) nem shiny; 100%, só com a opção marcada no painel.
Com a opção "só vender" do painel, não coleta: só vende e traz das Box 1 a 3 pelo /pc.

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
tempos), usa o /home breed: a home marcada de frente para as 4 pastures. Depois de
reiniciar, o servidor demora para o /home funcionar: o bot insiste até voltar.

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

import ctypes
import sys
import threading
import time

import carteira
import fundo
import gravador
import lugares
import pc
import tela
import visao
import vendedor
from vendedor import ANTECEDENCIA, Vendedor

INTERVALO = 60  # segundos entre uma rodada de coleta e a próxima
FOLGA_VENDA = 35  # não começa a coletar se a venda for acontecer antes disso
# medidas do mundo na tela de referência; em outra tela, multiplicadas por tela.mundo
TOLERANCIA = 20  # pixels entre a mira e o centro do ninho
PIXELS_POR_SEGUNDO = 220  # quanto a cena anda na tela, agachado e andando de lado
# andando agachado, o personagem anda 1,3 bloco por segundo (o do Minecraft): para
# andar 1 bloco sem olhar a imagem, como do ninho da ponta até o PC ao lado dele
UM_BLOCO = 1 / 1.3
DEPURACAO = lugares.DADOS / "depuracao"
VOLTAR = "/home breed"       # a home marcada de frente para as 4 pastures
SEM_OVO_SUSPEITO = 20 * 60   # sem ovo por 20 min (o normal é 2 a 5): talvez não sejam elas
# depois de reiniciar, o servidor deixa o /home sem efeito por um tempo: responde
# "Teleportando para a home breed..." e não teleporta, ou nem responde. O bot insiste:
# olha a tela por 20 s depois de cada /home e, sem voltar, usa outro 10 s depois (nas
# primeiras 20 tentativas) ou 2 min depois (daí em diante)
INSISTIR = 10
INSISTIR_DEPOIS = 2 * 60
TENTATIVAS_SEGUIDAS = 20
# tentativas sem voltar até parar (só as pausas entre elas somam mais de 1 hora); com a
# opção de seguir só vendendo, não para nunca
DESISTIR = 50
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


class Bot:
    def __init__(self, vender_de_verdade=False, parar=None, vender_sem_pastures=False,
                 respiro=RESPIRO, vender_100=False, so_vender=False):
        self.parar = parar or threading.Event()  # o botão Desligar do painel
        # segundos sem você no Minecraft (e depois de ligar) até o bot mexer nele; o
        # painel muda
        self.respiro = respiro
        self.vendedor = Vendedor(vender_de_verdade, self.parar)
        self.sem_ninhos = 0  # vezes seguidas em que nem o /home trouxe as pastures de volta
        # se depois de mais de 1 hora o /home ainda não trouxe: True = segue vendendo e
        # tentando; False = para (o painel muda)
        self.vender_sem_pastures = vender_sem_pastures
        self.vendedor.vender_100 = vender_100  # vende também os 100% (o painel muda)
        # True: não coleta nem usa o /home; só vende e traz das Box 1 a 3 pelo /pc (o
        # painel muda)
        self.so_vender = so_vender
        # a carteira (o /carteira): a primeira leitura desta ligada e a mais nova, com
        # os momentos
        self.carteira_inicial = self.carteira_inicial_em = None
        self.carteira = self.carteira_em = None
        self.proxima_carteira = 0.0  # a primeira é o primeiro comando da ligada
        self.falhas_carteira = 0
        self.sem_magikarps = False  # já avisou que as caixas acabaram
        self.ultimo_ovo = time.time()  # a última vez que viu ovo nas pastures
        self.ultima_volta = 0.0        # o último /home breed
        self.voltas = 0
        self.sem_alinhar = 0           # rodadas seguidas em que nem viu os 4 ninhos agachado
        self.jogou_em = 0.0            # a última vez que você estava no Minecraft
        self.ligou_em = time.time()
        self.no_meio = False           # no meio de uma ação (com um menu do bot aberto)
        self.desligou_em = None
        self.ovos = 0                  # ovos coletados nesta sessão
        # o /pc: None = ainda não sei se funciona, True = funciona, False = não funciona
        # (sem VIP, por exemplo): aí o bot usa o PC ao lado das pastures
        self.comando_pc = None
        self.falhas_do_comando = 0
        self.boxes_conferidas = False  # já viu que Box 1, 2 e 3 existem (uma vez por ligada)
        self.volta_do_pc = None        # (tecla, ninho) para voltar do PC ao lado das pastures
        self.pc_do_lado = None         # o PC que abriu da última vez: "da direita" ou "da esquerda"
        self.estado = "ligando"     # o que está fazendo agora (o painel mostra)
        self.motivo_parada = None   # por que parou sozinho, se parou

    def esperar(self, segundos):
        """Espera, mas sai na hora se pedirem para desligar."""
        if self.parar.wait(segundos):
            raise fundo.Desligado

    def proxima_venda(self):
        """Hora prevista da próxima venda."""
        return max(self.vendedor.liberada(), self.vendedor.proxima)

    def alinhar(self, indice):
        """Anda de lado, agachado, até a mira ficar no ninho `indice` (0 a 3).

        True se chegou; False se não chegou; None se, agachado, nem viu os 4 ninhos
        (a câmera virada para outro lado, por exemplo).
        """
        fundo.apertar("shift")
        time.sleep(0.5)
        historico, sem_ver, viu = [], 0, False
        try:
            for _ in range(15):
                if self.parar.is_set():
                    raise fundo.Desligado
                imagem = fundo.ver()
                ninhos = visao.achar_ninhos(imagem)
                if len(ninhos) != 4:
                    # algo passou na frente (mensagens do chat somem em 10 s): tenta de novo
                    historico.append(f"vi {len(ninhos)}")
                    sem_ver += 1
                    if sem_ver >= 4:
                        break
                    self.esperar(3.5)
                    continue
                viu = True
                mundo = tela.medidas(*imagem.size).mundo  # 1 na tela de referência
                erro = ninhos[indice]["x"] - visao.centro_da_mira(*imagem.size)[0]
                historico.append(round(erro))
                if abs(erro) <= TOLERANCIA * mundo:
                    return True
                tecla = "d" if erro > 0 else "a"
                fundo.apertar(tecla)
                time.sleep(min(0.3, max(0.05, abs(erro) / (PIXELS_POR_SEGUNDO * mundo))))
                fundo.soltar(tecla)
                time.sleep(0.35)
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
        if len(ninhos) < 4 and not self.sem_ninhos:
            # mensagens novas no chat (de uma venda, por exemplo) cobrem os ninhos por 10 s
            self.esperar(11)
            imagem, ninhos = self.olhar_pastures()
        if len(ninhos) < 4 and self.jogou_ha_pouco():
            print(f"  não vejo as 4 pastures (vejo {len(ninhos)}), mas você jogou há "
                  f"pouco (ou o bot acabou de ligar): espero {CORTESIA // 60} min sem você no jogo "
                  f"antes do {VOLTAR}")
            # você pode ter levado o personagem para outro lugar: conta tudo de novo
            self.sem_ninhos = min(self.sem_ninhos, 1)
            return None
        if len(ninhos) < 4:
            # o servidor manda todo mundo para o spawn de tempos em tempos
            if not self.sem_ninhos:
                print(f"  não vejo as 4 pastures (vejo {len(ninhos)})")
            imagem, ninhos = self.voltar()
            if len(ninhos) < 4:
                return self.ainda_longe()
        elif self.sem_ninhos:
            self.voltei()  # o teleporte demorou, ou você trouxe o personagem

        com_ovo = [i for i, n in enumerate(ninhos) if n["ovo"]]
        gravador.evento("ninhos (x, y, ovo): " + ", ".join(
            f"({n['x']:.0f}, {n['y']:.0f}, {'sim' if n['ovo'] else 'não'})" for n in ninhos))
        print(f"  ovos nas pastures: {[i + 1 for i in com_ovo] or 'nenhum'}")
        if com_ovo:
            self.ultimo_ovo = time.time()
        else:
            # "pastures" sem ovo por muito tempo: talvez sejam outras (no spawn, por exemplo)
            agora = time.time()
            if (agora - self.ultimo_ovo >= SEM_OVO_SUSPEITO
                    and agora - self.ultima_volta >= SEM_OVO_SUSPEITO
                    and not self.jogou_ha_pouco()):
                print(f"  {(agora - self.ultimo_ovo) / 60:.0f} min sem ovo: talvez eu não "
                      f"esteja nas suas pastures; uso o {VOLTAR}")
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
            if time.time() >= self.vendedor.proxima:
                print("  hora da venda: o resto dos ovos fica para a próxima rodada")
                break
            alinhado = self.alinhar(i)
            if not alinhado:
                print(f"  pasture {i + 1}: não consegui ficar na frente dela")
                if alinhado is None:
                    perdido = True  # os outros ninhos também não vai ver
                    break
                continue
            ultimo = i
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
                  f"uso o {VOLTAR} para voltar ao lugar marcado")
            self.sem_alinhar = 0
            self.voltar()
        return None

    def voltar_para_o_meio(self, ponta):
        """Com a mira num ninho da ponta (0 ou 3), a mão do personagem ou o painel do
        time podem cobrir o da outra ponta, e sem ver os 4 ninhos o bot não sabe onde
        está: nesse caso, anda um bloco para o meio."""
        if len(visao.achar_ninhos(fundo.ver())) == 4:
            return
        print(f"  daqui não vejo os 4 ninhos: ando um bloco para o meio das pastures")
        self.andar_de_lado("d" if ponta == 0 else "a", UM_BLOCO)

    def jogou_ha_pouco(self):
        """True se você esteve no Minecraft (ou o bot ligou) nos últimos 5 minutos.

        Ao ligar, conta como se você tivesse acabado de jogar: quase sempre você
        acabou de deixar o personagem lá, ou de jogar com ele em outro lugar.
        """
        return time.time() - max(self.jogou_em, self.ligou_em) < CORTESIA

    def voltar(self):
        """Usa o /home breed (de frente para as pastures) e espera o teleporte.

        Devolve (imagem, ninhos) do que viu depois. A resposta no chat ("Teleportando
        para a home breed...") não conta: o servidor responde mesmo sem teleportar.
        """
        self.ultima_volta = time.time()
        self.voltas += 1
        print(f"{hora()} {VOLTAR} ({self.voltas}ª vez nesta sessão)")
        if not fundo.limpar_tela():
            raise fundo.Parada(fundo.MENU_PRESO)
        fundo.tecla("t")
        time.sleep(0.6)
        fundo.escrever(VOLTAR)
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
        gravador.evento(f"depois do {VOLTAR}: vejo {len(ninhos)} ninhos")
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
        print("  de volta: vejo as 4 pastures")
        self.sem_ninhos = 0
        self.estado = "coletando os ovos"
        if self.vendedor.desativado is not None or self.vendedor.falhas:
            # o servidor desativou o /sts (ou nem respondia) e mandou todos para o spawn:
            # já reiniciou, então tenta o /sts agora
            self.vendedor.proxima = min(self.vendedor.proxima, time.time())

    def ainda_longe(self):
        """O /home breed não trouxe as pastures de volta: insiste (veja INSISTIR).

        Devolve o motivo para parar depois de mais de 1 hora assim, sem a opção de
        seguir só vendendo. Andar e clicar longe das pastures poderia mexer em outra
        coisa: até voltar, só vende.
        """
        self.sem_ninhos += 1
        print(f"  ainda não vejo as 4 pastures ({self.sem_ninhos}ª tentativa)")
        if self.sem_ninhos == 1:
            print(f"  depois de reiniciar, o servidor demora para o /home funcionar: insisto "
                  f"no {VOLTAR} até voltar, e sigo vendendo")
        elif self.sem_ninhos == 5:
            print(f"  se você não tem a home \"breed\", marque-a de frente para as "
                  f"pastures: /sethome breed")
        elif self.sem_ninhos == TENTATIVAS_SEGUIDAS:
            print(f"  daqui em diante, tento a cada {INSISTIR_DEPOIS // 60} min")
        if self.sem_ninhos >= DESISTIR and not self.vender_sem_pastures:
            return (f"não vejo as 4 pastures, nem depois do {VOLTAR} "
                    f"({self.sem_ninhos} tentativas, mais de 1 hora)")
        return None

    def ate_a_proxima(self):
        """Segundos até a próxima rodada: longe das pastures, insiste no /home."""
        if not self.sem_ninhos or self.jogou_ha_pouco():
            return INTERVALO
        return INSISTIR if self.sem_ninhos < TENTATIVAS_SEGUIDAS else INSISTIR_DEPOIS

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

    def reabastecer(self):
        """Traz Magikarps das Box 1, 2 e 3 do PC para o time."""
        print(hora(), "abrindo o PC")
        try:
            trazidos = pc.reabastecer(self.abrir_pc, conferir=not self.boxes_conferidas,
                                      vagas=self.vendedor.vagas)
        finally:
            self.voltar_do_pc()
        if trazidos is None:
            print("  não consegui abrir o PC; tento de novo depois da próxima venda")
        else:
            self.boxes_conferidas = True
            print(f"  trouxe {trazidos} Magikarp(s) das Box 1 a 3 para o time")
            if trazidos or self.vendedor.vendeu:
                self.sem_magikarps = False
            elif not self.sem_magikarps:
                self.sem_magikarps = True
                print("  AVISO: não achei Magikarp para trazer das Box 1 a 3; sigo tentando "
                      "a cada venda")
            if trazidos and not self.vendedor.vendeu:
                # não havia o que vender: tenta assim que os 2:05 da última venda passarem
                self.vendedor.proxima = max(self.vendedor.liberada() - ANTECEDENCIA,
                                            time.time())
        self.avisar_proxima_venda()

    def abrir_pc(self):
        """Abre o PC: pelo /pc e, se ele não funcionar, pelo PC ao lado das pastures.

        Devolve a imagem com o PC aberto, ou None. Depois de 2 vezes sem o /pc abrir
        (e sem nunca ter aberto), não tenta mais o /pc nesta ligada.
        """
        if self.comando_pc is not False:
            imagem = pc.abrir_pelo_comando()
            if imagem is not None:
                self.comando_pc = True
                return imagem
            print("  o /pc não abriu")
            if not fundo.limpar_tela():
                raise fundo.Parada(fundo.MENU_PRESO)
            # longe das pastures, pode ser só o servidor voltando do reinício
            if self.comando_pc is None and not self.sem_ninhos and not self.so_vender:
                self.falhas_do_comando += 1
                if self.falhas_do_comando >= 2:
                    self.comando_pc = False
                    print("  o /pc não funciona aqui (sem VIP?): daqui em diante uso só o PC "
                          "ao lado das pastures")
        if self.so_vender:
            print("  só vendendo, o PC abre só pelo /pc")
            return None
        if self.sem_ninhos:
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
            imagem = self._clicar_no_pc(lado)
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

    def _clicar_no_pc(self, lado):
        """Botão direito no PC que está na mira. A imagem com ele aberto, ou None."""
        fundo.clicar_direito()
        imagem = pc.esperar_abrir()
        if imagem is not None:
            print(f"  abri o PC {lado} das pastures")
            return imagem
        print(f"  o PC {lado} das pastures não abriu")
        if not fundo.limpar_tela():
            raise fundo.Parada(fundo.MENU_PRESO)
        return None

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
            f"Vendendo de verdade: {v.real}; opção \"seguir só vendendo\" marcada: "
            f"{self.vender_sem_pastures}; volta a agir depois que você sai do Minecraft: "
            f"{tempo_de_retomar(self.respiro)}; vende 100%: {self.vendedor.vender_100}; "
            f"só vender (sem coletar): {self.so_vender}",
            "Carteira: " + (f"começou com {carteira.texto(self.carteira_inicial)}, agora "
                            f"{carteira.texto(self.carteira)} (lida às "
                            + time.strftime("%H:%M:%S", time.localtime(self.carteira_em))
                            + ")" if self.carteira_inicial is not None
                            else f"ainda não lida ({self.falhas_carteira} falhas)"),
            f"Tentativas seguidas de voltar para as pastures sem conseguir: "
            f"{self.sem_ninhos}; {VOLTAR} nesta sessão: {self.voltas}",
            f"Último ovo visto: há {(agora - self.ultimo_ovo) / 60:.1f} min",
            f"Ovos coletados nesta sessão: {self.ovos}; /pc: "
            f"{ {None: 'ainda não sei', True: 'funciona', False: 'não funciona'}[self.comando_pc]}; "
            f"Box 1 a 3 conferidas: {self.boxes_conferidas}",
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
        ctypes.windll.kernel32.Beep(800, 600)

    def executar(self):
        gravador.iniciar_fotos(fundo.foto, lambda: f"{self.estado}; {fundo.estado_do_windows()}")
        try:
            self._executar()
        finally:
            gravador.parar_fotos()
            self.desligou_em = time.time()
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
        proxima_coleta = 0.0
        esperando = None
        try:
            while True:
                motivo = fundo.motivo_para_esperar()
                if motivo == fundo.EM_USO:
                    self.jogou_em = time.time()
                elif (not motivo
                      and time.time() - max(self.jogou_em, self.ligou_em) < self.respiro):
                    motivo = (saiu_ha_pouco(self.respiro) if self.jogou_em > self.ligou_em
                              else acabou_de_ligar(self.respiro))
                if motivo:
                    if motivo != esperando:
                        print(f"{hora()} esperando: {motivo}")
                        gravador.evento(f"esperando: {fundo.estado_do_windows()}")
                        esperando = motivo
                    self.estado = f"esperando: {motivo}"
                    self.esperar(1)
                    continue
                if esperando:
                    print(f"{hora()} retomando")
                    esperando = None
                    self.esperar(1)
                motivo = None
                agora = time.time()
                self.no_meio = True
                try:
                    if agora >= self.proxima_carteira and (
                            self.carteira_inicial is None
                            or self.vendedor.proxima - agora > 15):
                        # o primeiro comando da ligada; depois, longe da hora da venda
                        self.estado = f"conferindo a carteira ({carteira.COMANDO})"
                        self.conferir_carteira()
                    elif agora >= self.vendedor.proxima:
                        self.estado = "vendendo no /sts"
                        print(hora(), "abrindo o /sts")
                        motivo = self.vendedor.tentar()
                        if not motivo and self.vendedor.tem_vaga:
                            self.estado = "trazendo Magikarps das Box 1 a 3"
                            self.reabastecer()
                    elif (not self.so_vender and agora >= proxima_coleta
                          and self.vendedor.proxima - agora
                          > (FOLGA_VOLTAR if self.sem_ninhos else FOLGA_VENDA)):
                        if self.sem_ninhos:
                            self.estado = f"tentando voltar para as pastures ({VOLTAR})"
                        else:
                            self.estado = "coletando os ovos"
                            print(hora(), "coletando")
                        motivo = self.rodada()
                        proxima_coleta = time.time() + self.ate_a_proxima()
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
                elif self.sem_ninhos and self.jogou_ha_pouco():
                    self.estado = (f"fora das pastures: uso o {VOLTAR} depois de "
                                   f"{CORTESIA // 60} min sem você no jogo")
                elif self.sem_ninhos:
                    self.estado = f"fora das pastures: insistindo no {VOLTAR}"
                elif self.vendedor.desativado is not None:
                    self.estado = "o servidor desativou o /sts: só coletando os ovos"
                else:
                    self.estado = "aguardando a próxima coleta ou venda"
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
