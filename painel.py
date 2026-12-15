"""Painel do carsex: liga e desliga o bot sem usar o terminal.

Abra com dois cliques em "carsex.pyw" ou no atalho da área de trabalho.
Fechar a janela também desliga o bot. Tudo o que o bot escreve fica também em
registro.txt, nesta pasta, e a caixa-preta (gravador.py) grava tudo na pasta
"gravacao". "Salvar gravação" guarda o que houve nos últimos minutos.

Pelo terminal, "--ligar" já liga o bot e "--so-vendendo" marca a caixa de seguir
só vendendo. "--minimizado" abre o painel minimizado e, se ele tomar o foco ao
aparecer, devolve o foco a quem o tinha: para religar sem atrapalhar quem usa o PC.
"""

import ctypes
import json
import queue
import sys
import tempfile
import threading
import time
import tkinter as tk
import traceback
from ctypes import wintypes
from pathlib import Path
from tkinter import scrolledtext

import coletor
import fundo
import gravador
import lugares
import vendedor

ICONE = lugares.RECURSOS / "bot.ico"
REGISTRO = lugares.DADOS / "registro.txt"
# o que você escolhe no painel e fica para a próxima vez (o tempo para voltar a agir)
PREFERENCIAS = lugares.DADOS / "preferencias.json"
LIMITE_REGISTRO = 1_000_000  # bytes; acima disso, o registro vira registro_antigo.txt
MAX_LINHAS = 1000            # linhas que a janela guarda
TITULO = "carsex"
TITULO_ANTIGO = "Bot das pastures"  # o nome do bot até 14/12/2026
VERDE, AMARELO, VERMELHO, CINZA = "#2e7d32", "#e0a800", "#c62828", "#9e9e9e"
FUNDO_CARTAO, TEXTO_FRACO = "#eef3ee", "#5f6368"
MEDIA_DEPOIS = 5 * 60  # a média por hora só aparece depois disso: antes ela oscila demais

_trava_unica = None  # mantém o "já estou aberto" enquanto o painel existir

# uma cópia só deste módulo: os tipos daqui não mudam os do user32 dos outros módulos
_user32 = ctypes.WinDLL("user32")
_user32.GetForegroundWindow.restype = wintypes.HWND
_user32.SetForegroundWindow.argtypes = [wintypes.HWND]
_user32.IsWindow.argtypes = [wintypes.HWND]
_user32.FindWindowW.restype = wintypes.HWND
_user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
_user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]


def _ja_aberto(trazer=True):
    """True se outro painel já está aberto; nesse caso, traz ele para a frente (com
    `trazer`).

    Vale também para um painel de antes de o bot mudar de nome: dois bots ligados
    mexeriam no mesmo jogo. Por isso a trava continua com o nome antigo, que os dois
    conhecem (ela não aparece em lugar nenhum).
    """
    global _trava_unica
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.restype = wintypes.HANDLE
    _trava_unica = kernel32.CreateMutexW(None, False, "Local\\BotDasPastures")
    if ctypes.get_last_error() != 183:  # ERROR_ALREADY_EXISTS
        return False
    if not trazer:
        return True
    for titulo in (TITULO, TITULO_ANTIGO):
        # com a classe das janelas do Tk: uma pasta aberta pode ter o mesmo título
        janela = _user32.FindWindowW("TkTopLevel", titulo)
        if janela:
            _user32.ShowWindow(janela, 9)  # restaura se estiver minimizada
            _user32.SetForegroundWindow(janela)
            if titulo == TITULO_ANTIGO:
                ctypes.windll.user32.MessageBoxW(
                    None, f"O bot com o nome antigo ({TITULO_ANTIGO}) ainda está aberto. "
                          f"Feche a janela dele e abra o {TITULO} de novo.", TITULO, 0x40)
            break
    return True


def _devolver_foco(raiz, anterior):
    """Com --minimizado: se o painel tomou o foco ao aparecer, devolve para a janela que
    o tinha antes. O Tk ignora o "abrir minimizado e sem foco" de quem abre o programa, e
    o Windows deixa o painel novo tomar o foco até do jogo; quem está em foco pode
    passá-lo de volta."""
    try:
        meu = int(raiz.wm_frame(), 16)
    except (tk.TclError, ValueError):
        return
    if anterior and anterior != meu and _user32.GetForegroundWindow() == meu \
            and _user32.IsWindow(anterior):
        _user32.SetForegroundWindow(anterior)


def _abrir_minimizado(raiz, anterior):
    """--minimizado: a janela aparece minimizada e, se tomar o foco, devolve.

    Mesmo minimizado, o Tk ativa a janela quando ela aparece (logo depois de o mainloop
    começar): conferir a cada 30 ms nos 2 primeiros segundos deixa o painel com o foco
    só por um instante.
    """
    raiz.iconify()
    fim = time.time() + 2

    def conferir():
        _devolver_foco(raiz, anterior)
        if time.time() < fim:
            raiz.after(30, conferir)

    raiz.after(0, conferir)


def _preferencias():
    try:
        dados = json.loads(PREFERENCIAS.read_text(encoding="utf-8"))
        return dados if isinstance(dados, dict) else {}
    except (OSError, ValueError):
        return {}


def _guardar_preferencia(chave, valor):
    dados = _preferencias()
    dados[chave] = valor
    try:
        PREFERENCIAS.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    except OSError as erro:  # o OneDrive segurando o arquivo, por exemplo: vale até fechar
        print(f"  não consegui guardar a escolha para a próxima vez: {erro}")


def _moedas(valor):
    """1234567 -> "1.234.567"."""
    return f"{int(round(valor)):,}".replace(",", ".")


def _curto(valor):
    """Um valor grande, arredondado e por extenso: "288 mil", "6,9 milhões"."""
    for limite, um, varios in ((1e9, "bilhão", "bilhões"), (1e6, "milhão", "milhões")):
        if valor >= limite:
            numero = f"{valor / limite:.1f}".replace(".", ",")
            return f"{numero} {um if valor < 2 * limite else varios}"
    if valor >= 10_000:
        return f"{valor / 1000:.0f} mil"
    return _moedas(valor)


def _duracao(segundos):
    """Quanto tempo, do jeito que se fala: "35 min", "2 h 05 min", "3 dias e 4 h"."""
    minutos = int(segundos // 60)
    if minutos < 60:
        return f"{minutos} min"
    horas, minutos = divmod(minutos, 60)
    if horas < 24:
        return f"{horas} h {minutos:02d} min"
    dias, horas = divmod(horas, 24)
    return f"{dias} {'dia' if dias == 1 else 'dias'} e {horas} h"


def _vendas(quantas):
    return f"{quantas} {'venda' if quantas == 1 else 'vendas'}"


def _meia_noite(agora):
    return time.mktime(time.strptime(time.strftime("%Y-%m-%d", time.localtime(agora)),
                                     "%Y-%m-%d"))


class Saida:
    """Recebe o que o bot escreve: vai para a janela e para o registro.txt."""

    def __init__(self, fila):
        self.fila = fila
        self.trava = threading.Lock()
        self.comecos = {}  # por thread: o começo de uma linha que ainda não terminou

    def write(self, texto):
        if not texto:
            return 0
        with self.trava:
            # o print() escreve o texto e o fim da linha separados: junta as linhas de
            # cada thread, para o painel e o bot escrevendo juntos não grudarem linhas
            thread = threading.get_ident()
            junto = self.comecos.pop(thread, "") + texto
            corte = junto.rfind("\n") + 1
            if corte < len(junto):
                self.comecos[thread] = junto[corte:]
            pronto = junto[:corte]
            if not pronto:
                return len(texto)
            self.fila.put(pronto)
            gravador.saida(pronto)
            try:
                if REGISTRO.exists() and REGISTRO.stat().st_size > LIMITE_REGISTRO:
                    REGISTRO.replace(REGISTRO.with_name("registro_antigo.txt"))
                with REGISTRO.open("a", encoding="utf-8") as arquivo:
                    arquivo.write(pronto)
            except OSError:
                pass
        return len(texto)

    def flush(self):
        pass


class Painel:
    def __init__(self, raiz):
        self.raiz = raiz
        self.fila = queue.Queue()
        self.bot = None
        self.parar = threading.Event()
        self.linha = None       # a thread em que o bot roda
        self.fechando = False
        self.pediu_em = 0.0     # quando apertaram Desligar
        self.contas = vendedor.Contas()  # as vendas do vendas.csv, lidas aos poucos
        self.contas_lidas_em = 0.0
        self.sessoes = []                # as vezes que o bot ficou ligado (sessoes.csv)
        self.sessoes_lidas_em = 0.0
        sys.stdout = sys.stderr = Saida(self.fila)

        raiz.title(TITULO)
        if ICONE.exists():
            raiz.iconbitmap(default=str(ICONE))
        # medidas para 96 DPI (escala 100% do Windows), crescendo com a escala da tela,
        # mas sem passar do tamanho dela
        escala = max(1.0, raiz.winfo_fpixels("1i") / 96)

        def medida(largura, altura):
            return (min(round(largura * escala), raiz.winfo_screenwidth() - 40),
                    min(round(altura * escala), raiz.winfo_screenheight() - 80))
        raiz.geometry("%dx%d" % medida(720, 690))
        raiz.minsize(*medida(600, 590))
        raiz.protocol("WM_DELETE_WINDOW", self.fechar)

        topo = tk.Frame(raiz, padx=16, pady=14)
        topo.pack(fill="x")
        self.bolinha = tk.Canvas(topo, width=16, height=16, highlightthickness=0)
        self.bolinha.pack(side="left")
        self.ponto = self.bolinha.create_oval(2, 2, 14, 14, fill=CINZA, outline="")
        self.botao_desligar = tk.Button(topo, text="Desligar", width=11, takefocus=0,
                                        font=("Segoe UI", 10), command=self.desligar)
        self.botao_desligar.pack(side="right")
        self.botao_gravar = tk.Button(topo, text="Salvar gravação", takefocus=0,
                                      font=("Segoe UI", 9), command=self.salvar_gravacao)
        self.botao_gravar.pack(side="right", padx=(0, 8))
        self.botao_ligar = tk.Button(topo, text="Ligar", width=11, takefocus=0,
                                     font=("Segoe UI", 10, "bold"), command=self.ligar)
        self.botao_ligar.pack(side="right", padx=(0, 8))
        self.situacao = tk.Label(topo, text="Desligado", anchor="w", justify="left",
                                 font=("Segoe UI", 12, "bold"), wraplength=300)
        self.situacao.pack(side="left", padx=(8, 12), fill="x", expand=True)
        # um motivo de parada longo quebra em linhas, sem passar por baixo dos botões
        self.situacao.bind("<Configure>", lambda e: self._quebrar(self.situacao, e.width))

        # ----- quanto o bot rende -----
        rendimento = tk.Frame(raiz, padx=16)
        rendimento.pack(fill="x")
        linha = tk.Frame(rendimento)
        linha.pack(fill="x")
        self.ganho = tk.Label(linha, text="—", font=("Segoe UI", 24, "bold"), fg=VERDE)
        self.ganho.pack(side="left")
        self.ganho_de = tk.Label(linha, font=("Segoe UI", 11), fg=TEXTO_FRACO)
        self.ganho_de.pack(side="left", padx=(10, 0), pady=(12, 0))
        self.media = tk.Label(rendimento, anchor="w", justify="left", font=("Segoe UI", 10))
        self.media.pack(fill="x")
        cartoes = tk.Frame(rendimento)
        cartoes.pack(fill="x", pady=(10, 0))
        self.cartoes = {}
        for coluna, (chave, titulo) in enumerate((
                ("hora", "Última hora"), ("hoje", "Hoje"),
                ("anterior", "Vez anterior ligado"), ("sempre", "Desde sempre"))):
            cartao = tk.Frame(cartoes, bg=FUNDO_CARTAO, padx=10, pady=7)
            cartao.grid(row=0, column=coluna, sticky="nsew", padx=(0 if coluna == 0 else 8, 0))
            cartoes.columnconfigure(coluna, weight=1, uniform="cartoes")
            tk.Label(cartao, text=titulo, bg=FUNDO_CARTAO, fg=TEXTO_FRACO, anchor="w",
                     font=("Segoe UI", 9)).pack(fill="x")
            valor = tk.Label(cartao, text="—", bg=FUNDO_CARTAO, anchor="w",
                             font=("Segoe UI", 13, "bold"))
            valor.pack(fill="x")
            detalhe = tk.Label(cartao, bg=FUNDO_CARTAO, fg=TEXTO_FRACO, anchor="w",
                               justify="left", font=("Segoe UI", 9), wraplength=120)
            detalhe.pack(fill="x")
            cartao.bind("<Configure>",
                        lambda e, d=detalhe: self._quebrar(d, e.width - 2 * 10))
            self.cartoes[chave] = (valor, detalhe)
        self.ritmo = tk.Label(rendimento, anchor="w", justify="left", font=("Segoe UI", 10))
        self.ritmo.pack(fill="x", pady=(8, 0))
        self.proxima = tk.Label(rendimento, anchor="w", justify="left",
                                font=("Segoe UI", 10, "bold"))
        self.proxima.pack(fill="x")

        meio = tk.Frame(raiz, padx=16)
        meio.pack(fill="x")
        self.lembrete = tk.Label(
            meio, anchor="w", justify="left", fg="#666666", font=("Segoe UI", 9),
            text="Antes de ligar: Minecraft aberto e sem minimizar (maximizado é o melhor), "
                 "a pausa ao perder o foco desligada (F3+P; o chat mostra "
                 "\"Pause on lost focus: disabled\"), o personagem de frente para as 4 "
                 "pastures e, no PC, as caixas \"Box 1\", \"Box 2\" e \"Box 3\" com esses "
                 "nomes. Enquanto você estiver no Minecraft, o bot espera.")
        self.lembrete.pack(fill="x", pady=(8, 0))
        # vale também com o bot ligado
        self.sem_pastures = tk.BooleanVar(value=False)
        tk.Checkbutton(
            meio, variable=self.sem_pastures, anchor="w", takefocus=0,
            font=("Segoe UI", 9), command=self._mudou_sem_pastures,
            text=f"Se em 1 hora o {coletor.VOLTAR} não trouxer as pastures de volta, "
                 f"seguir só vendendo em vez de parar").pack(fill="x", pady=(6, 0))
        # quanto tempo você fica fora do Minecraft até o bot voltar a mexer nele (e depois
        # de Ligar): vale também com o bot ligado, e fica guardado para a próxima vez
        escolhido = _preferencias().get("retomar")
        self.retomar = tk.IntVar(
            value=escolhido if escolhido in coletor.RETOMAR else coletor.RESPIRO)
        tempos = tk.Frame(meio)
        tempos.pack(fill="x", pady=(6, 0))
        tk.Label(tempos, text="Voltar a agir depois que você sai do Minecraft:",
                 font=("Segoe UI", 9)).pack(side="left")
        self.botoes_retomar = []
        for segundos in coletor.RETOMAR:
            botao = tk.Radiobutton(
                tempos, variable=self.retomar, value=segundos, indicatoron=False,
                takefocus=0, font=("Segoe UI", 9), padx=7, selectcolor="#cfe8d3",
                command=self._mudou_retomar,
                text="Instantâneo" if segundos == 0 else coletor.tempo_de_retomar(segundos))
            botao.pack(side="left", padx=(8 if not self.botoes_retomar else 3, 0))
            self.botoes_retomar.append(botao)
        rendimento.bind("<Configure>", lambda e: self._quebrar_linhas(e.width))

        self.registro = scrolledtext.ScrolledText(
            raiz, height=16, wrap="word", font=("Consolas", 9), relief="flat",
            background="#f4f4f4", padx=8, pady=6)
        self.registro.pack(fill="both", expand=True, padx=16, pady=(10, 16))
        self.registro.insert("end", f"carsex {lugares.VERSAO}. Clique em Ligar para começar.\n")
        self.registro.configure(state="disabled")

        self.atualizar()

    def _quebrar_linhas(self, largura):
        # a largura do quadro inclui as margens de 16 px dos dois lados
        for rotulo in (self.media, self.ritmo, self.proxima, self.lembrete):
            self._quebrar(rotulo, largura - 2 * 16 - 2)

    @staticmethod
    def _quebrar(rotulo, largura):
        """O texto do rótulo quebra em linhas nessa largura (só muda se precisar)."""
        largura = max(60, largura - 4)
        if int(rotulo.cget("wraplength")) != largura:
            rotulo.configure(wraplength=largura)

    # ----- botões -----

    def rodando(self):
        return self.linha is not None and self.linha.is_alive()

    def ligar(self):
        if self.rodando():
            return
        self.parar = threading.Event()
        self.bot = coletor.Bot(vender_de_verdade=True, parar=self.parar,
                               vender_sem_pastures=self.sem_pastures.get(),
                               respiro=self.retomar.get())
        print(f"\n===== {time.strftime('%d/%m/%Y')} (carsex {lugares.VERSAO}) =====")
        self.linha = threading.Thread(target=self._rodar, name="bot", daemon=True)
        self.linha.start()

    def _mudou_sem_pastures(self):
        if self.bot:
            self.bot.vender_sem_pastures = self.sem_pastures.get()

    def _mudou_retomar(self):
        segundos = self.retomar.get()
        if self.bot:
            self.bot.respiro = segundos
        _guardar_preferencia("retomar", segundos)
        quando = "na hora" if segundos <= 0 else f"{coletor.tempo_de_retomar(segundos)} depois"
        print(f"{coletor.hora()} escolhido no painel: voltar a agir {quando} que você sai do "
              f"Minecraft")

    def _rodar(self):
        try:
            self.bot.executar()
        except Exception:  # erro que o bot não esperava: registra e para
            self.bot.motivo_parada = "erro inesperado (detalhes no registro.txt)"
            print(traceback.format_exc())
            fundo.soltar_tudo()
            pasta = gravador.salvar("erro inesperado", self.bot.resumo())
            if pasta:
                print(f"  o que houve está gravado em: {coletor.onde(pasta)}")

    def salvar_gravacao(self):
        """Guarda agora o que houve nos últimos minutos (sem desligar o bot)."""
        self.botao_gravar.configure(state="disabled")

        def salvar():
            try:
                resumo = self.bot.resumo() if self.bot else "O bot não foi ligado."
            except Exception as erro:
                resumo = f"(resumo indisponível: {erro})"
            pasta = gravador.salvar("pedido no painel", resumo)
            print(f"{coletor.hora()} gravação salva em: {coletor.onde(pasta)}"
                  if pasta else f"{coletor.hora()} não consegui salvar a gravação")
            self.raiz.after(0, lambda: self.botao_gravar.configure(state="normal"))

        threading.Thread(target=salvar, name="salvar gravação", daemon=True).start()

    def desligar(self):
        if self.rodando() and not self.parar.is_set():
            self.parar.set()
            self.pediu_em = time.time()
            print(f"{coletor.hora()} desligando...")

    def fechar(self):
        """Fechar a janela desliga o bot antes."""
        self.fechando = True
        if self.rodando():
            self.desligar()
        else:
            self.raiz.destroy()

    # ----- tela -----

    def atualizar(self):
        self._mostrar_registro()
        rodando = self.rodando()
        if rodando and self.parar.is_set():
            cor, texto = AMARELO, "Desligando: termina o passo atual..."
        elif rodando:
            estado = self.bot.estado
            if estado.startswith("esperando"):
                cor, texto = AMARELO, estado[0].upper() + estado[1:]
            else:
                cor, texto = VERDE, f"Ligado: {estado}"
        elif self.bot and self.bot.motivo_parada:
            cor, texto = VERMELHO, f"Parou: {self.bot.motivo_parada}"
        else:
            cor, texto = CINZA, "Desligado"
        self.bolinha.itemconfigure(self.ponto, fill=cor)
        self.situacao.configure(text=texto, fg=VERMELHO if cor == VERMELHO else "black")
        self.botao_ligar.configure(state="disabled" if rodando else "normal")
        self.botao_desligar.configure(
            state="normal" if rodando and not self.parar.is_set() else "disabled")
        self._mostrar_ganhos(rodando)

        if self.fechando and (not rodando or time.time() - self.pediu_em > 60):
            fundo.soltar_tudo()
            self.raiz.destroy()
            return
        self.raiz.after(250, self.atualizar)

    def _mostrar_ganhos(self, rodando):
        """Quanto o bot rende: a vez ligada em destaque, os cartões e o ritmo."""
        agora = time.time()
        if agora - self.contas_lidas_em > 2:
            try:
                self.contas.atualizar()
            except (OSError, ValueError):
                pass  # o OneDrive segurava o vendas.csv: lê de novo daqui a pouco
            self.contas_lidas_em = agora
        if agora - self.sessoes_lidas_em > 10:
            try:
                self.sessoes = vendedor.sessoes()
            except (OSError, ValueError):
                pass
            self.sessoes_lidas_em = agora

        # em destaque: a vez ligada agora, a última deste painel ou a última anotada
        vez = None
        if self.bot:
            v = self.bot.vendedor
            vez = {"inicio": self.bot.ligou_em,
                   "fim": agora if rodando else (self.bot.desligou_em or agora),
                   "vendas": v.quantidade, "moedas": v.total, "ovos": self.bot.ovos}
            antes = [s for s in self.sessoes if s["fim"] <= vez["inicio"] + 1]
            de = "moedas desde que ligou" if rodando else "moedas da última vez ligado"
        elif self.sessoes:
            vez, antes = self.sessoes[-1], self.sessoes[:-1]
            de = ("moedas da última vez ligado ("
                  + time.strftime("%d/%m às %H:%M", time.localtime(vez["inicio"])) + ")")
        if vez is None:
            self.ganho.configure(text="—")
            self.ganho_de.configure(text="o bot ainda não ficou ligado vendendo")
            self.media.configure(text="")
            por_hora = None
        else:
            self.ganho.configure(text=f"+{_moedas(vez['moedas'])}")
            self.ganho_de.configure(text=de)
            ligado = max(0.0, vez["fim"] - vez["inicio"])
            texto = f"{_vendas(vez['vendas'])} em {_duracao(ligado)}"
            por_hora = vez["moedas"] / ligado * 3600 if ligado >= MEDIA_DEPOIS else None
            if por_hora is None:
                texto += " · a média por hora aparece com 5 min ligado"
            else:
                texto += (f" · média de {_moedas(por_hora)} por hora · "
                          f"{_moedas(por_hora / 60)} por minuto")
            self.media.configure(text=texto)

        c = self.contas
        cartoes = {
            "hora": (c.desde(agora - 3600), ""),
            "hoje": (c.desde(_meia_noite(agora)), ""),
            "sempre": ((len(c.vendas), c.total),
                       " desde " + time.strftime("%d/%m/%Y", time.localtime(c.vendas[0][0]))
                       if c.vendas else ""),
        }
        for chave, ((vendas, moedas), mais) in cartoes.items():
            valor, detalhe = self.cartoes[chave]
            valor.configure(text=_moedas(moedas))
            detalhe.configure(text=_vendas(vendas) + mais)
        valor, detalhe = self.cartoes["anterior"]
        anterior_por_hora = None
        if vez is not None and antes:
            anterior = antes[-1]
            duracao = max(60.0, anterior["fim"] - anterior["inicio"])
            anterior_por_hora = anterior["moedas"] / duracao * 3600
            valor.configure(text=_moedas(anterior["moedas"]))
            detalhe.configure(text=f"{_vendas(anterior['vendas'])} em {_duracao(duracao)}\n"
                                   f"{_curto(anterior_por_hora)} por hora")
        else:
            valor.configure(text="—")
            detalhe.configure(text="ainda não anotada")

        linhas = []
        if vez is not None and por_hora is not None:
            if rodando:
                texto = f"Nesse ritmo, o bot rende uns {_curto(por_hora * 24)} por dia ligado"
            else:
                texto = f"Naquele ritmo, o bot rendia uns {_curto(por_hora * 24)} por dia ligado"
            if anterior_por_hora:
                diferenca = round(100 * (por_hora / anterior_por_hora - 1))
                if diferenca:
                    texto += (f" ({'+' if diferenca > 0 else '−'}{abs(diferenca)}% por hora "
                              f"que da vez anterior)")
                else:
                    texto += " (o mesmo por hora que da vez anterior)"
            linhas.append(texto + ".")
            possiveis = max(1.0, (vez["fim"] - vez["inicio"]) / vendedor.ESPERA_VENDA)
            aproveitamento = min(100, round(100 * vez["vendas"] / possiveis))
            linhas.append(f"Aproveitamento: {aproveitamento}% das vendas possíveis (o máximo é "
                          f"1 venda a cada 2:05) · {vez['ovos']} ovos coletados")
        elif vez is not None:
            linhas.append(f"{vez['ovos']} ovos coletados")
        self.ritmo.configure(text="\n".join(linhas))

        if rodando and not self.parar.is_set() and self.bot.vendedor.bloqueado:
            self.proxima.configure(
                fg=VERMELHO,
                text="O time só tem Pokémon que o bot não vende (100%, shiny ou não "
                     "reconhecido): tire algum do time para as vendas voltarem.")
        elif (rodando and not self.parar.is_set()
              and self.bot.vendedor.desativado is not None):
            desde = time.strftime("%H:%M", time.localtime(self.bot.vendedor.desativado))
            de_novo = time.strftime("%H:%M:%S", time.localtime(self.bot.proxima_venda()))
            enquanto = (f"insiste no {coletor.VOLTAR}" if self.bot.sem_ninhos
                        else "segue coletando os ovos")
            self.proxima.configure(
                fg="black",
                text=f"O servidor desativou o /sts às {desde} (faz isso antes de reiniciar): "
                     f"o bot {enquanto} e tenta vender de novo às {de_novo}, "
                     f"ou logo que voltar do spawn.")
        elif rodando and not self.parar.is_set():
            quando = self.bot.proxima_venda()
            falta = quando - agora
            if falta <= 0:
                texto = "Próxima venda: agora."
            else:
                minutos, segundos = divmod(int(falta + 0.999), 60)
                texto = (f"Próxima venda em {minutos}:{segundos:02d} (às "
                         f"{time.strftime('%H:%M:%S', time.localtime(quando))}).")
            self.proxima.configure(fg="black", text=texto)
        else:
            self.proxima.configure(text="")

    def _mostrar_registro(self):
        partes = []
        while True:
            try:
                partes.append(self.fila.get_nowait())
            except queue.Empty:
                break
        if not partes:
            return
        no_fim = self.registro.yview()[1] >= 0.999
        self.registro.configure(state="normal")
        self.registro.insert("end", "".join(partes))
        linhas = int(self.registro.index("end-1c").split(".")[0])
        if linhas > MAX_LINHAS:
            self.registro.delete("1.0", f"{linhas - MAX_LINHAS}.0")
        self.registro.configure(state="disabled")
        if no_fim:
            self.registro.see("end")


def _dentro_do_zip():
    """True se o exe foi aberto de dentro do zip, sem extrair: o Windows o copia para
    uma pasta temporária, que some depois (e as vendas anotadas com ela)."""
    if not lugares.EXE:
        return False
    temporaria = Path(tempfile.gettempdir()).resolve()
    return (lugares.DADOS == temporaria or temporaria in lugares.DADOS.parents
            or any(parte.lower().endswith(".zip") for parte in lugares.DADOS.parts))


def verificar(arquivo):
    """Confere um bot gerado (o exe): carrega tudo, desenha o painel numa área de
    trabalho escondida (não aparece na tela nem tira o foco de ninguém) e anota o
    resultado em `arquivo`, com a imagem do painel ao lado (.png)."""
    linhas = []
    try:
        import captura
        import leitor
        import pc
        linhas.append(f"carsex {lugares.VERSAO}, versão {gravador.CARREGADA}; "
                      f"exe: {lugares.EXE}")
        linhas.append(f"dados em {lugares.DADOS}; recursos em {lugares.RECURSOS}")
        linhas.append(f"fontes: {', '.join(leitor.FONTES)}; referências do PC: " + ", ".join(
            f"{nome} {len(pc._referencia(nome)[0])}x{len(pc._referencia(nome))}"
            for nome in pc.TEXTOS))
        linhas.append(f"ícone: {ICONE.exists()}; aberto de dentro do zip: {_dentro_do_zip()}")
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.CreateDesktopW.restype = wintypes.HANDLE
        user32.CreateDesktopW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_void_p,
                                          wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
        user32.SetThreadDesktop.argtypes = [wintypes.HANDLE]
        mesa = user32.CreateDesktopW("ConferenciaDoBot", None, None, 0, 0x10000000, None)
        if not mesa or not user32.SetThreadDesktop(mesa):
            raise OSError(f"sem a área de trabalho escondida (erro {ctypes.get_last_error()})")
        raiz = tk.Tk()
        Painel(raiz)
        raiz.geometry("+40+40")
        for _ in range(10):
            raiz.update()
            time.sleep(0.1)
        imagem = captura.capturar(int(raiz.wm_frame(), 16))
        imagem.save(Path(arquivo).with_suffix(".png"))
        linhas.append(f"painel desenhado: {imagem.size}")
        raiz.destroy()
        linhas.append("TUDO CERTO")
    except Exception:
        linhas.append(traceback.format_exc())
    Path(arquivo).write_text("\n".join(linhas) + "\n", encoding="utf-8")


def main():
    ctypes.windll.user32.SetProcessDPIAware()  # as posições do bot são em pixels reais
    if "--verificar" in sys.argv[1:]:
        # antes da trava de "já aberto": o painel de verdade pode estar aberto
        verificar(sys.argv[sys.argv.index("--verificar") + 1])
        return
    if _dentro_do_zip():
        ctypes.windll.user32.MessageBoxW(
            None, "Extraia o zip antes de abrir o bot: clique com o botão direito em "
                  "'carsex.zip', escolha 'Extrair tudo' e abra o bot pela pasta "
                  "que aparecer. Aberto de dentro do zip, ele não consegue guardar as "
                  "vendas.", TITULO, 0x30)
        return
    try:
        # o ícone do ovo também na barra de tarefas
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("carsex.Painel")
    except (AttributeError, OSError):
        pass
    minimizado = "--minimizado" in sys.argv[1:]
    if _ja_aberto(trazer=not minimizado):
        return
    anterior = _user32.GetForegroundWindow()  # quem tinha o foco antes do painel aparecer
    raiz = tk.Tk()
    painel = Painel(raiz)
    if minimizado:
        _abrir_minimizado(raiz, anterior)
    if "--so-vendendo" in sys.argv[1:]:
        painel.sem_pastures.set(True)
    if "--ligar" in sys.argv[1:]:
        raiz.after(500, painel.ligar)
    raiz.mainloop()


if __name__ == "__main__":
    main()
