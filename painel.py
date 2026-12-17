"""Painel do carsex: liga e desliga o bot sem usar o terminal.

Abra com dois cliques em "carsex.pyw" ou no atalho da área de trabalho.
Fechar a janela também desliga o bot. Tudo o que o bot escreve fica também em
registro.txt, nesta pasta, e a caixa-preta (gravador.py) grava tudo na pasta
"gravacao". "Salvar gravação" guarda o que houve nos últimos minutos.

Três abas: Rendimento (quanto o bot rende, pela carteira que ele lê com o /carteira),
Registro (o que o bot escreve) e Configurações (o que o bot faz; as escolhas valem na
hora e ficam em preferencias.json). O botão do tema troca entre o claro e o escuro.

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
from tkinter import ttk

import carteira
import coletor
import fundo
import gravador
import lugares
import vendedor

ICONE = lugares.RECURSOS / "bot.ico"
REGISTRO = lugares.DADOS / "registro.txt"
# o que você escolhe no painel e fica para a próxima vez (as configurações e o tema)
PREFERENCIAS = lugares.DADOS / "preferencias.json"
LIMITE_REGISTRO = 1_000_000  # bytes; acima disso, o registro vira registro_antigo.txt
MAX_LINHAS = 1000            # linhas que a janela guarda
TITULO = "carsex"
TITULO_ANTIGO = "Bot das pastures"  # o nome do bot até 14/12/2026
# as cores dos dois temas
TEMAS = {
    "claro": {
        "fundo": "#f4f5f7", "superficie": "#ffffff", "aba": "#e7e9ed",
        "texto": "#1d2025", "fraco": "#5f6670", "borda": "#d8dce2", "caixa": "#8d949e",
        "botao": "#ffffff", "botao_ativo": "#eceef1", "desligado": "#a3a8b0",
        "escolhido": "#dcefe0", "registro": "#ffffff",
        "verde": "#2e7d32", "verde_ativo": "#276b2b", "sobre_verde": "#ffffff",
        "amarelo": "#d39e00", "vermelho": "#c62828", "cinza": "#9aa0a6",
    },
    "escuro": {
        "fundo": "#16181d", "superficie": "#1f2228", "aba": "#1b1d22",
        "texto": "#e6e8eb", "fraco": "#9aa0a8", "borda": "#30343c", "caixa": "#6a707b",
        "botao": "#262a31", "botao_ativo": "#30353e", "desligado": "#5d626b",
        "escolhido": "#24432b", "registro": "#1b1e23",
        "verde": "#5cbf68", "verde_ativo": "#6ccc78", "sobre_verde": "#0e1a10",
        "amarelo": "#e6b422", "vermelho": "#ef5350", "cinza": "#6b7078",
    },
}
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


def _barra_de_titulo(raiz, escura):
    """A barra de título da janela escura ou clara, como o tema (Windows 10 e 11)."""
    try:
        raiz.update_idletasks()
        janela = int(raiz.wm_frame(), 16)
        valor = ctypes.c_int(1 if escura else 0)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(janela, 20, ctypes.byref(valor), 4)
        # redesenha a barra agora: SWP_FRAMECHANGED, sem mover nem mudar o tamanho
        ctypes.windll.user32.SetWindowPos(janela, None, 0, 0, 0, 0, 0x0027)
    except (AttributeError, OSError, ValueError, tk.TclError):
        pass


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
        self.rotulos_quebrados = []      # (aba, rótulo, quanto descontar da largura dela)
        sys.stdout = sys.stderr = Saida(self.fila)

        preferencias = _preferencias()
        self.tema = preferencias.get("tema") if preferencias.get("tema") in TEMAS else "claro"
        self.estilo = ttk.Style(raiz)
        self.estilo.theme_use("clam")  # o tema do Tk que aceita todas as cores

        raiz.title(TITULO)
        if ICONE.exists():
            raiz.iconbitmap(default=str(ICONE))
        # medidas para 96 DPI (escala 100% do Windows), crescendo com a escala da tela,
        # mas sem passar do tamanho dela
        escala = max(1.0, raiz.winfo_fpixels("1i") / 96)

        def medida(largura, altura):
            return (min(round(largura * escala), raiz.winfo_screenwidth() - 40),
                    min(round(altura * escala), raiz.winfo_screenheight() - 80))
        raiz.geometry("%dx%d" % medida(720, 620))
        raiz.minsize(*medida(600, 610))
        raiz.protocol("WM_DELETE_WINDOW", self.fechar)

        # ----- em cima, sempre à vista: a situação e os botões -----
        topo = ttk.Frame(raiz, padding=(16, 14, 16, 10))
        topo.pack(fill="x")
        self.bolinha = tk.Canvas(topo, width=16, height=16, highlightthickness=0)
        self.bolinha.pack(side="left")
        self.ponto = self.bolinha.create_oval(2, 2, 14, 14, outline="")
        self.botao_tema = ttk.Button(topo, takefocus=0, style="Discreto.TButton",
                                     command=self._trocar_tema)
        self.botao_tema.pack(side="right")
        self.botao_desligar = ttk.Button(topo, text="Desligar", width=10, takefocus=0,
                                         command=self.desligar)
        self.botao_desligar.pack(side="right", padx=(0, 10))
        self.botao_ligar = ttk.Button(topo, text="Ligar", width=10, takefocus=0,
                                      style="Ligar.TButton", command=self.ligar)
        self.botao_ligar.pack(side="right", padx=(0, 8))
        self.situacao = ttk.Label(topo, text="Desligado", style="Situacao.TLabel",
                                  justify="left", wraplength=300)
        self.situacao.pack(side="left", padx=(8, 12), fill="x", expand=True)
        # um motivo de parada longo quebra em linhas, sem passar por baixo dos botões
        self.situacao.bind("<Configure>", lambda e: self._quebrar(self.situacao, e.width))

        abas = ttk.Notebook(raiz, takefocus=0)
        abas.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.abas = abas
        rendimento = ttk.Frame(abas, padding=(16, 14))
        registro = ttk.Frame(abas, padding=(10, 10))
        configuracoes = ttk.Frame(abas, padding=(16, 12))
        abas.add(rendimento, text="Rendimento")
        abas.add(registro, text="Registro")
        abas.add(configuracoes, text="Configurações")

        # ----- aba Rendimento: quanto o bot rende -----
        linha = ttk.Frame(rendimento)
        linha.pack(fill="x")
        self.ganho = ttk.Label(linha, text="—", style="Ganho.TLabel")
        self.ganho.pack(side="left")
        self.ganho_de = ttk.Label(linha, style="Fraco.TLabel")
        self.ganho_de.pack(side="left", padx=(10, 0), pady=(14, 0))
        self.na_carteira = ttk.Label(rendimento, justify="left")
        self.na_carteira.pack(fill="x", pady=(2, 0))
        self.media = ttk.Label(rendimento, justify="left", style="Fraco.TLabel")
        self.media.pack(fill="x", pady=(2, 0))
        ttk.Label(rendimento, text="PELAS VENDAS NO /STS", style="Secao.TLabel").pack(
            fill="x", pady=(16, 4))
        cartoes = ttk.Frame(rendimento)
        cartoes.pack(fill="x")
        self.cartoes = {}
        for coluna, (chave, titulo) in enumerate((
                ("hora", "Última hora"), ("hoje", "Hoje"),
                ("anterior", "Vez anterior ligado"), ("sempre", "Desde sempre"))):
            cartao = ttk.Frame(cartoes, style="Cartao.TFrame", padding=(10, 8))
            cartao.grid(row=0, column=coluna, sticky="nsew", padx=(0 if coluna == 0 else 8, 0))
            cartoes.columnconfigure(coluna, weight=1, uniform="cartoes")
            ttk.Label(cartao, text=titulo, style="CartaoFraco.TLabel").pack(fill="x")
            valor = ttk.Label(cartao, text="—", style="CartaoValor.TLabel")
            valor.pack(fill="x")
            detalhe = ttk.Label(cartao, style="CartaoFraco.TLabel", justify="left",
                                wraplength=120)
            detalhe.pack(fill="x")
            cartao.bind("<Configure>",
                        lambda e, d=detalhe: self._quebrar(d, e.width - 2 * 10))
            self.cartoes[chave] = (valor, detalhe)
        self.ritmo = ttk.Label(rendimento, justify="left")
        self.ritmo.pack(fill="x", pady=(14, 0))
        self.proxima = ttk.Label(rendimento, justify="left", style="Forte.TLabel")
        self.proxima.pack(fill="x", pady=(8, 0))
        for rotulo in (self.na_carteira, self.media, self.ritmo, self.proxima):
            self.rotulos_quebrados.append((rendimento, rotulo, 2 * 16))
        rendimento.bind("<Configure>", lambda e: self._quebrar_linhas(rendimento, e.width))

        # ----- aba Registro: só o que o bot escreve -----
        self.registro = tk.Text(registro, wrap="word", font=("Consolas", 9), relief="flat",
                                borderwidth=0, highlightthickness=0, padx=10, pady=8)
        rolagem = ttk.Scrollbar(registro, orient="vertical", command=self.registro.yview)
        self.registro.configure(yscrollcommand=rolagem.set)
        rolagem.pack(side="right", fill="y")
        self.registro.pack(side="left", fill="both", expand=True)
        self.registro.insert("end", f"carsex {lugares.VERSAO}. Clique em Ligar para começar.\n")
        self.registro.configure(state="disabled")

        # ----- aba Configurações: valem na hora, com o bot ligado, e ficam guardadas
        # para a próxima vez (preferencias.json) -----
        def secao(texto, primeira=False):
            ttk.Label(configuracoes, text=texto, style="Secao.TLabel").pack(
                fill="x", pady=(0 if primeira else 16, 4))

        def explicar(texto, recuo=24, dentro=None):
            rotulo = ttk.Label(dentro or configuracoes, text=texto, style="Fraco.TLabel",
                               justify="left")
            rotulo.pack(fill="x", padx=(recuo, 0))
            self.rotulos_quebrados.append((configuracoes, rotulo, 2 * 16 + recuo))
            return rotulo

        def opcao(variavel, texto, comando):
            ttk.Checkbutton(configuracoes, variable=variavel, text=texto, takefocus=0,
                            command=comando).pack(fill="x", pady=(4, 0))

        secao("VOLTAR A AGIR DEPOIS QUE VOCÊ SAI DO MINECRAFT", primeira=True)
        escolhido = preferencias.get("retomar")
        self.retomar = tk.IntVar(
            value=escolhido if escolhido in coletor.RETOMAR else coletor.RESPIRO)
        tempos = ttk.Frame(configuracoes)
        tempos.pack(fill="x")
        self.botoes_retomar = []
        for segundos in coletor.RETOMAR:
            botao = ttk.Radiobutton(
                tempos, variable=self.retomar, value=segundos, takefocus=0,
                style="Opcao.Toolbutton", command=self._mudou_retomar,
                text="Instantâneo" if segundos == 0 else coletor.tempo_de_retomar(segundos))
            botao.pack(side="left", padx=(0, 6))
            self.botoes_retomar.append(botao)
        explicar("O tempo sem você no jogo (e depois de Ligar) até o bot mexer nele.",
                 recuo=0).pack_configure(pady=(6, 0))

        secao("O QUE O BOT FAZ")
        self.so_vender = tk.BooleanVar(value=preferencias.get("so_vender") is True)
        opcao(self.so_vender, "Só vender, sem coletar os ovos nas pastures",
              self._mudou_so_vender)
        explicar(f"Vende no /sts e traz Magikarps das Box 1 a 3 pelo /pc, onde o personagem "
                 f"estiver: sem andar e sem o {coletor.VOLTAR}.")
        self.sem_pastures = tk.BooleanVar(value=preferencias.get("sem_pastures") is True)
        opcao(self.sem_pastures, "Seguir só vendendo se as pastures não voltarem",
              self._mudou_sem_pastures)
        explicar(f"Se em 1 hora o {coletor.VOLTAR} não trouxer as pastures de volta, o "
                 f"bot segue vendendo das Box 1 a 3 em vez de parar.")
        self.vender_100 = tk.BooleanVar(value=preferencias.get("vender_100") is True)
        opcao(self.vender_100, "Vender também os Magikarps 100%", self._mudou_vender_100)
        explicar("Shiny nunca é vendido, nem o Pokémon do slot 1.")

        secao("PROBLEMAS")
        problemas = ttk.Frame(configuracoes)
        problemas.pack(fill="x")
        self.botao_gravar = ttk.Button(problemas, text="Salvar gravação", takefocus=0,
                                       command=self.salvar_gravacao)
        self.botao_gravar.pack(side="left")
        rotulo = ttk.Label(problemas, style="Fraco.TLabel", justify="left",
                           text="Guarda o que houve nos últimos minutos, para descobrir "
                                "por que o bot parou.")
        rotulo.pack(side="left", padx=(10, 0), fill="x", expand=True)
        self.rotulos_quebrados.append((configuracoes, rotulo, 2 * 16 + 150))

        secao("ANTES DE LIGAR")
        self.lembrete = explicar(
            "Minecraft aberto e sem minimizar (maximizado é o melhor), a pausa ao perder o "
            "foco desligada (F3+P; o chat mostra \"Pause on lost focus: disabled\"), o "
            "personagem de frente para as 4 pastures (menos para só vender) e, no PC, as "
            "caixas \"Box 1\", \"Box 2\" e \"Box 3\" com esses nomes. Enquanto você estiver "
            "no Minecraft, o bot espera.", recuo=0)
        configuracoes.bind("<Configure>",
                           lambda e: self._quebrar_linhas(configuracoes, e.width))

        self._aplicar_tema()
        self.atualizar()

    # ----- aparência -----

    def cor(self, nome):
        return TEMAS[self.tema][nome]

    def _aplicar_tema(self):
        c = TEMAS[self.tema]
        s = self.estilo
        fonte = ("Segoe UI", 10)
        s.configure(".", background=c["fundo"], foreground=c["texto"], font=fonte,
                    bordercolor=c["borda"], lightcolor=c["fundo"], darkcolor=c["fundo"],
                    troughcolor=c["fundo"], focuscolor=c["fundo"], arrowcolor=c["fraco"],
                    selectbackground=c["escolhido"], selectforeground=c["texto"])
        s.configure("TFrame", background=c["fundo"])
        s.configure("TLabel", background=c["fundo"], foreground=c["texto"])
        s.configure("Fraco.TLabel", foreground=c["fraco"], font=("Segoe UI", 9))
        s.configure("Forte.TLabel", font=("Segoe UI", 10, "bold"))
        s.configure("Secao.TLabel", foreground=c["fraco"], font=("Segoe UI", 8, "bold"))
        s.configure("Situacao.TLabel", font=("Segoe UI", 12, "bold"))
        s.configure("Ganho.TLabel", font=("Segoe UI", 26, "bold"), foreground=c["verde"])
        s.configure("Cartao.TFrame", background=c["superficie"], bordercolor=c["borda"],
                    relief="solid", borderwidth=1)
        s.configure("CartaoFraco.TLabel", background=c["superficie"],
                    foreground=c["fraco"], font=("Segoe UI", 9))
        s.configure("CartaoValor.TLabel", background=c["superficie"],
                    font=("Segoe UI", 13, "bold"))
        s.configure("TNotebook", background=c["fundo"], bordercolor=c["borda"],
                    lightcolor=c["fundo"], darkcolor=c["fundo"], borderwidth=1,
                    tabmargins=(4, 0, 4, 0))
        s.configure("TNotebook.Tab", background=c["aba"], foreground=c["fraco"],
                    bordercolor=c["borda"], lightcolor=c["aba"], darkcolor=c["aba"],
                    padding=(16, 6), font=fonte)
        s.map("TNotebook.Tab",
              background=[("selected", c["fundo"]), ("active", c["botao_ativo"])],
              foreground=[("selected", c["texto"])],
              lightcolor=[("selected", c["fundo"])], darkcolor=[("selected", c["fundo"])],
              padding=[("selected", (16, 6))], expand=[("selected", (0, 0, 0, 0))])
        s.configure("TButton", background=c["botao"], foreground=c["texto"],
                    bordercolor=c["borda"], lightcolor=c["botao"], darkcolor=c["botao"],
                    padding=(12, 5), font=fonte)
        s.map("TButton",
              background=[("disabled", c["fundo"]), ("pressed", c["botao_ativo"]),
                          ("active", c["botao_ativo"])],
              lightcolor=[("disabled", c["fundo"]), ("active", c["botao_ativo"])],
              darkcolor=[("disabled", c["fundo"]), ("active", c["botao_ativo"])],
              foreground=[("disabled", c["desligado"])])
        s.configure("Ligar.TButton", background=c["verde"], foreground=c["sobre_verde"],
                    lightcolor=c["verde"], darkcolor=c["verde"], bordercolor=c["verde"],
                    font=("Segoe UI", 10, "bold"))
        s.map("Ligar.TButton",
              background=[("disabled", c["fundo"]), ("active", c["verde_ativo"])],
              lightcolor=[("disabled", c["fundo"]), ("active", c["verde_ativo"])],
              darkcolor=[("disabled", c["fundo"]), ("active", c["verde_ativo"])],
              bordercolor=[("disabled", c["borda"])],
              foreground=[("disabled", c["desligado"])])
        s.configure("Discreto.TButton", padding=(8, 5), font=("Segoe UI", 9))
        s.configure("Opcao.Toolbutton", background=c["botao"], foreground=c["texto"],
                    bordercolor=c["borda"], lightcolor=c["botao"], darkcolor=c["botao"],
                    padding=(12, 5), font=("Segoe UI", 9), relief="solid", borderwidth=1)
        s.map("Opcao.Toolbutton",
              background=[("selected", c["escolhido"]), ("active", c["botao_ativo"])],
              lightcolor=[("selected", c["escolhido"]), ("active", c["botao_ativo"])],
              darkcolor=[("selected", c["escolhido"]), ("active", c["botao_ativo"])],
              bordercolor=[("selected", c["verde"])],
              foreground=[("selected", c["texto"])])
        s.configure("TCheckbutton", background=c["fundo"], foreground=c["texto"],
                    indicatorbackground=c["superficie"], indicatorforeground=c["verde"],
                    upperbordercolor=c["caixa"], lowerbordercolor=c["caixa"],
                    indicatorsize=15, indicatormargin=(0, 0, 8, 0), font=fonte)
        s.map("TCheckbutton", background=[("active", c["fundo"])],
              indicatorbackground=[("pressed", c["botao_ativo"]),
                                   ("active", c["superficie"])])
        s.configure("Vertical.TScrollbar", background=c["botao"], troughcolor=c["registro"],
                    bordercolor=c["registro"], lightcolor=c["botao"], darkcolor=c["botao"],
                    arrowcolor=c["fraco"])
        s.map("Vertical.TScrollbar", background=[("active", c["botao_ativo"])])
        self.raiz.configure(background=c["fundo"])
        self.bolinha.configure(background=c["fundo"])
        self.registro.configure(background=c["registro"], foreground=c["texto"],
                                insertbackground=c["texto"],
                                selectbackground=c["escolhido"], selectforeground=c["texto"])
        self.botao_tema.configure(text="Tema escuro" if self.tema == "claro" else "Tema claro")
        _barra_de_titulo(self.raiz, escura=self.tema == "escuro")

    def _trocar_tema(self):
        self.tema = "escuro" if self.tema == "claro" else "claro"
        _guardar_preferencia("tema", self.tema)
        self._aplicar_tema()
        self.atualizar(de_novo=False)

    def _quebrar_linhas(self, aba, largura):
        for dela, rotulo, desconto in self.rotulos_quebrados:
            if dela is aba:
                self._quebrar(rotulo, largura - desconto)

    @staticmethod
    def _quebrar(rotulo, largura):
        """O texto do rótulo quebra em linhas nessa largura (só muda se precisar)."""
        largura = max(60, largura - 4)
        if str(rotulo.cget("wraplength")) != str(largura):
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
                               respiro=self.retomar.get(),
                               vender_100=self.vender_100.get(),
                               so_vender=self.so_vender.get())
        print(f"\n===== {time.strftime('%d/%m/%Y')} (carsex {lugares.VERSAO}) =====")
        escolhas = []
        if self.so_vender.get():
            escolhas.append("só vender, sem coletar")
        if self.vender_100.get():
            escolhas.append("vender também os 100%")
        if self.sem_pastures.get():
            escolhas.append("seguir só vendendo se as pastures não voltarem")
        if escolhas:
            print("escolhido no painel: " + "; ".join(escolhas))
        self.linha = threading.Thread(target=self._rodar, name="bot", daemon=True)
        self.linha.start()

    def _mudou_sem_pastures(self):
        marcado = self.sem_pastures.get()
        if self.bot:
            self.bot.vender_sem_pastures = marcado
        _guardar_preferencia("sem_pastures", marcado)

    def _mudou_so_vender(self):
        marcado = self.so_vender.get()
        if self.bot:
            self.bot.so_vender = marcado
        _guardar_preferencia("so_vender", marcado)
        print(f"{coletor.hora()} escolhido no painel: "
              + ("só vender, sem coletar os ovos nas pastures" if marcado
                 else "coletar os ovos nas pastures e vender"))

    def _mudou_vender_100(self):
        marcado = self.vender_100.get()
        if self.bot:
            self.bot.vendedor.vender_100 = marcado
        _guardar_preferencia("vender_100", marcado)
        print(f"{coletor.hora()} escolhido no painel: "
              + ("vender também os Magikarps 100% (shiny nunca)" if marcado
                 else "não vender os Magikarps 100%"))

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

    def atualizar(self, de_novo=True):
        self._mostrar_registro()
        rodando = self.rodando()
        if rodando and self.parar.is_set():
            cor, texto = "amarelo", "Desligando: termina o passo atual..."
        elif rodando:
            estado = self.bot.estado
            if estado.startswith("esperando"):
                cor, texto = "amarelo", estado[0].upper() + estado[1:]
            else:
                cor, texto = "verde", f"Ligado: {estado}"
        elif self.bot and self.bot.motivo_parada:
            cor, texto = "vermelho", f"Parou: {self.bot.motivo_parada}"
        else:
            cor, texto = "cinza", "Desligado"
        self.bolinha.itemconfigure(self.ponto, fill=self.cor(cor))
        self.situacao.configure(
            text=texto, foreground=self.cor("vermelho" if cor == "vermelho" else "texto"))
        self.botao_ligar.configure(state="disabled" if rodando else "normal")
        self.botao_desligar.configure(
            state="normal" if rodando and not self.parar.is_set() else "disabled")
        self._mostrar_ganhos(rodando)
        if not de_novo:
            return

        if self.fechando and (not rodando or time.time() - self.pediu_em > 60):
            fundo.soltar_tudo()
            self.raiz.destroy()
            return
        self.raiz.after(250, self.atualizar)

    def _mostrar_ganhos(self, rodando):
        """Quanto o bot rende: a vez ligada em destaque (pela carteira, se leu), os
        cartões (pelas vendas) e o ritmo."""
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
            v, b = self.bot.vendedor, self.bot
            vez = {"inicio": b.ligou_em,
                   "fim": agora if rodando else (b.desligou_em or agora),
                   "vendas": v.quantidade, "moedas": v.total, "ovos": b.ovos,
                   "carteira_inicio": b.carteira_inicial,
                   "carteira_inicio_em": b.carteira_inicial_em,
                   "carteira_fim": b.carteira, "carteira_fim_em": b.carteira_em}
            antes = [s for s in self.sessoes if s["fim"] <= vez["inicio"] + 1]
            quando = "desde que ligou" if rodando else "da última vez ligado"
        elif self.sessoes:
            vez, antes = dict(self.sessoes[-1]), self.sessoes[:-1]
            vez["carteira_inicio_em"], vez["carteira_fim_em"] = vez["inicio"], vez["fim"]
            quando = ("da última vez ligado ("
                      + time.strftime("%d/%m às %H:%M", time.localtime(vez["inicio"])) + ")")
        por_hora = None
        if vez is None:
            self.ganho.configure(text="—", foreground=self.cor("verde"))
            self.ganho_de.configure(text="o bot ainda não ficou ligado vendendo")
            self.na_carteira.configure(text="")
            self.media.configure(text="")
        else:
            ligado = max(0.0, vez["fim"] - vez["inicio"])
            if vez["carteira_inicio"] is not None and vez["carteira_fim"] is not None:
                ganho = vez["carteira_fim"] - vez["carteira_inicio"]
                medido = vez["carteira_fim_em"] - vez["carteira_inicio_em"]
                de = f"na carteira {quando}"
                inicio = carteira.texto(vez["carteira_inicio"])
                if self.bot and vez["carteira_fim_em"] == vez["carteira_inicio_em"]:
                    texto = f"Você começou a executar com {inicio} na carteira."
                    if rodando:
                        texto += (" Confiro de novo às " + time.strftime(
                            "%H:%M", time.localtime(self.bot.proxima_carteira)) + ".")
                else:
                    texto = (f"Começou com {inicio} na carteira · "
                             f"{'agora' if rodando else 'terminou com'} "
                             f"{carteira.texto(vez['carteira_fim'])}")
                    if self.bot:
                        texto += " (lida às " + time.strftime(
                            "%H:%M", time.localtime(vez["carteira_fim_em"])) + ")"
                self.na_carteira.configure(text=texto)
            else:
                ganho, medido = vez["moedas"], ligado
                de = f"pelas vendas {quando}"
                self.na_carteira.configure(
                    text="Ainda sem ler a carteira (/carteira): o rendimento sai pelas vendas."
                    if rodando else "Sem leitura da carteira nessa vez: o rendimento saiu "
                                    "pelas vendas.")
            sinal = "+" if ganho >= 0 else "−"
            self.ganho.configure(text=f"{sinal}{_moedas(abs(ganho))}",
                                 foreground=self.cor("verde" if ganho >= 0 else "vermelho"))
            self.ganho_de.configure(text=de)
            texto = f"{_vendas(vez['vendas'])} em {_duracao(ligado)}"
            por_hora = ganho / medido * 3600 if medido >= MEDIA_DEPOIS else None
            if por_hora is None:
                texto += " · a média por hora aparece com 5 min medindo"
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
            if anterior["carteira_inicio"] is not None and anterior["carteira_fim"] is not None:
                ganho_anterior = anterior["carteira_fim"] - anterior["carteira_inicio"]
                de_onde = "na carteira · "
            else:
                ganho_anterior, de_onde = anterior["moedas"], ""
            anterior_por_hora = ganho_anterior / duracao * 3600
            valor.configure(text=("" if ganho_anterior >= 0 else "−")
                            + _moedas(abs(ganho_anterior)))
            detalhe.configure(text=f"{de_onde}{_vendas(anterior['vendas'])} em "
                                   f"{_duracao(duracao)}\n{_curto(max(0, anterior_por_hora))} "
                                   f"por hora")
        else:
            valor.configure(text="—")
            detalhe.configure(text="ainda não anotada")

        linhas = []
        if vez is not None and por_hora is not None:
            dia = _curto(max(0, por_hora) * 24)
            if rodando:
                texto = f"Nesse ritmo, o bot rende uns {dia} por dia ligado"
            else:
                texto = f"Naquele ritmo, o bot rendia uns {dia} por dia ligado"
            if anterior_por_hora and anterior_por_hora > 0:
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
            nao_vende = "shiny" if self.bot.vendedor.vender_100 else "100%, shiny"
            self.proxima.configure(
                foreground=self.cor("vermelho"),
                text=f"O time só tem Pokémon que o bot não vende ({nao_vende} ou não "
                     f"reconhecido): tire algum do time para as vendas voltarem.")
        elif (rodando and not self.parar.is_set()
              and self.bot.vendedor.desativado is not None):
            desde = time.strftime("%H:%M", time.localtime(self.bot.vendedor.desativado))
            de_novo = time.strftime("%H:%M:%S", time.localtime(self.bot.proxima_venda()))
            if self.bot.so_vender:
                enquanto = "espera"
            elif self.bot.sem_ninhos:
                enquanto = f"insiste no {coletor.VOLTAR}"
            else:
                enquanto = "segue coletando os ovos"
            self.proxima.configure(
                foreground=self.cor("texto"),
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
            self.proxima.configure(foreground=self.cor("texto"), text=texto)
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
