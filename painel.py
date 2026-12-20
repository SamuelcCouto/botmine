"""Painel do carsex: liga e desliga o bot sem usar o terminal.

Abra com dois cliques em "carsex.pyw" ou no atalho da área de trabalho.
Fechar a janela também desliga o bot. Tudo o que o bot escreve fica também em
registro.txt, nesta pasta, e a caixa-preta (gravador.py) grava tudo na pasta
"gravacao". "Salvar gravação" guarda o que houve nos últimos minutos.

Três abas: Rendimento (quanto o bot rende, pela carteira que ele lê com o /carteira, e
a contagem até a próxima venda), Configurações (o que o bot faz, e a chave VIP; as
escolhas valem na hora e ficam em preferencias.json) e Registro (o que o bot escreve).
O botão do tema troca entre o claro e o escuro. "Pausar" (ou Ctrl+Alt+P, de qualquer
lugar, até de dentro do jogo) deixa o bot parado 15 min; de novo, retoma. Minimizado, o
painel vai para a bandeja do Windows, perto do relógio (bandeja.py): um clique no ícone
o abre de novo. Com uma versão nova no GitHub, uma faixa em cima avisa.

Modo desenvolvedor, para testar cada parte do bot na hora: Ctrl+Shift+clique na bolinha
da situação (no canto de cima, à esquerda) ou Ctrl+Shift+D. Abre uma janela com um
botão por ação; com o bot ligado, ele faz a ação na próxima volta, sem esperar os
tempos dele.

Pelo terminal, "--ligar" já liga o bot. "--minimizado" abre o painel minimizado e, se
ele tomar o foco ao aparecer, devolve o foco a quem o tinha: para religar sem atrapalhar
quem usa o PC. ("--so-vendendo", das versões antigas, não faz mais nada: fora das
pastures, o bot sempre segue vendendo.)
"""

import ctypes
import json
import os
import queue
import sys
import tempfile
import threading
import time
import tkinter as tk
import traceback
import webbrowser
from ctypes import wintypes
from pathlib import Path
from tkinter import messagebox, ttk

import bandeja
import coletor
import fundo
import gravador
import lugares
import pc
import reinicio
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
MEDIA_DEPOIS = 5 * 60  # a média por minuto só aparece depois disso: antes ela oscila demais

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
    icone = _user32.FindWindowW("carsex.Bandeja", None)
    if icone:
        # o painel pode estar escondido na bandeja: pede para ele aparecer, como um clique
        # no ícone
        _user32.PostMessageW(icone, bandeja.WM_BANDEJA, 0, bandeja.WM_LBUTTONUP)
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
    em_foco = _user32.GetForegroundWindow()
    dono = wintypes.DWORD()
    _user32.GetWindowThreadProcessId(em_foco, ctypes.byref(dono))
    # o painel ou outra janela dele (o aviso na tela) com o foco
    if anterior and anterior != meu and em_foco and dono.value == os.getpid() \
            and _user32.IsWindow(anterior):
        _user32.SetForegroundWindow(anterior)


def _abrir_minimizado(raiz, anterior, na_bandeja=False):
    """--minimizado: a janela aparece minimizada e, se tomar o foco, devolve.

    Mesmo minimizado, o Tk ativa a janela quando ela aparece (logo depois de o mainloop
    começar): conferir a cada 30 ms nos 2 primeiros segundos deixa o painel com o foco
    só por um instante. Com o ícone na bandeja (`na_bandeja`), o painel vai direto para
    lá, sem aparecer.
    """
    if na_bandeja:
        raiz.withdraw()
    else:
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
        # redesenha a barra agora: SWP_FRAMECHANGED, sem mover, sem mudar o tamanho e sem
        # ativar a janela (SWP_NOACTIVATE: senão o painel toma o foco de quem usa o PC)
        ctypes.windll.user32.SetWindowPos(janela, None, 0, 0, 0, 0, 0x0037)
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


def _caixas_das_preferencias(preferencias):
    """As boxes do PC guardadas no preferencias.json (sem nada: pega das Box 1 a 3 e
    não guarda)."""
    dados = preferencias.get("caixas")
    if not isinstance(dados, dict):
        return pc.Caixas()
    try:
        return pc.Caixas(dados.get("nomes") or {}, dados.get("ativas") or (1, 2, 3),
                         dados.get("guardar"))
    except (TypeError, ValueError, AttributeError):
        return pc.Caixas()


def _moedas(valor):
    """1234567 -> "1.234.567"."""
    return f"{int(round(valor)):,}".replace(",", ".")


def _vendas(quantas):
    return f"{quantas} {'venda' if quantas == 1 else 'vendas'}"


class Chave(tk.Canvas):
    """Uma chave de ligar e desligar, desenhada (a do VIP): um clique troca."""

    def __init__(self, pai, variavel, comando, escala):
        self.largura, self.altura = round(38 * escala), round(20 * escala)
        super().__init__(pai, width=self.largura, height=self.altura, highlightthickness=0,
                         borderwidth=0, cursor="hand2", takefocus=0)
        self.variavel, self.comando, self.cores = variavel, comando, None
        self.bind("<Button-1>", self.trocar)

    def trocar(self, _evento=None):
        self.variavel.set(not self.variavel.get())
        self.desenhar()
        self.comando()

    def desenhar(self, cores=None):
        """Desenha a chave como a variável está (com `cores`, as do tema novo)."""
        self.cores = cores or self.cores
        if self.cores is None:
            return
        c, l, a = self.cores, self.largura, self.altura
        ligada = self.variavel.get()
        trilho = c["verde"] if ligada else c["caixa"]
        self.delete("all")
        self.configure(background=c["fundo"])
        self.create_oval(0, 0, a - 1, a - 1, fill=trilho, outline=trilho)
        self.create_oval(l - a, 0, l - 1, a - 1, fill=trilho, outline=trilho)
        self.create_rectangle(a / 2, 0, l - a / 2, a - 1, fill=trilho, outline=trilho)
        margem = max(2, round(a * 0.15))
        x = l - a + margem if ligada else margem
        self.create_oval(x, margem, x + a - 2 * margem - 1, a - margem - 1,
                         fill="#ffffff", outline="#ffffff")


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
        self.bandeja = None              # o ícone perto do relógio (só no painel de verdade)
        self.aviso_na_tela = None        # o aviso antes do /sts, com você jogando
        self.avisou_bandeja = False      # já disse que o painel foi para a bandeja
        self.versao_nova = None          # (versão, página), se houver uma no GitHub
        self.teste = None                # a thread do "Testar configuração", com o bot desligado
        self.notificou_em = 0.0          # a última notificação do Windows
        self.jogo_aberto = None          # o Minecraft aberto na última olhada (None: ainda não olhou)
        self.olhar_o_jogo_em = 0.0
        # "Atualizar agora": None = parado; "baixando", "baixou", "falhou"
        self.atualizacao = None
        self.baixado = (0, 0)            # (bytes baixados, total)
        self.ligar_depois = False        # estava ligado: o exe novo abre ligado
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
        self.escala = escala

        def medida(largura, altura):
            return (min(round(largura * escala), raiz.winfo_screenwidth() - 40),
                    min(round(altura * escala), raiz.winfo_screenheight() - 80))
        raiz.geometry("%dx%d" % medida(720, 750))
        raiz.minsize(*medida(600, 740))
        raiz.protocol("WM_DELETE_WINDOW", self.fechar)

        # ----- em cima, sempre à vista: a situação e os botões -----
        topo = ttk.Frame(raiz, padding=(16, 14, 16, 10))
        topo.pack(fill="x")
        self.bolinha = tk.Canvas(topo, width=16, height=16, highlightthickness=0)
        self.bolinha.pack(side="left")
        self.ponto = self.bolinha.create_oval(2, 2, 14, 14, outline="")
        # o botão escondido do modo desenvolvedor: Ctrl+Shift+clique na bolinha
        self.bolinha.bind("<Control-Shift-Button-1>", lambda e: self.abrir_desenvolvedor())
        raiz.bind_all("<Control-Shift-KeyPress-D>", lambda e: self.abrir_desenvolvedor())
        raiz.bind_all("<Control-Shift-KeyPress-d>", lambda e: self.abrir_desenvolvedor())
        self.desenvolvedor = None  # a janela do modo desenvolvedor, se aberta
        self.botao_tema = ttk.Button(topo, takefocus=0, style="Discreto.TButton",
                                     command=self._trocar_tema)
        self.botao_tema.pack(side="right")
        self.botao_pausar = ttk.Button(topo, text="Pausar", width=9, takefocus=0,
                                       command=self.pausar)
        self.botao_pausar.pack(side="right", padx=(0, 10))
        self.botao_desligar = ttk.Button(topo, text="Desligar", width=10, takefocus=0,
                                         command=self.desligar)
        self.botao_desligar.pack(side="right", padx=(0, 8))
        self.botao_ligar = ttk.Button(topo, text="Ligar", width=10, takefocus=0,
                                      style="Ligar.TButton", command=self.ligar)
        self.botao_ligar.pack(side="right", padx=(0, 8))
        self.situacao = ttk.Label(topo, text="Desligado", style="Situacao.TLabel",
                                  justify="left", wraplength=300)
        self.situacao.pack(side="left", padx=(8, 12), fill="x", expand=True)
        # um motivo de parada longo quebra em linhas, sem passar por baixo dos botões
        self.situacao.bind("<Configure>", lambda e: self._quebrar(self.situacao, e.width))

        self.faixa_versao = ttk.Frame(raiz, style="Cartao.TFrame", padding=(12, 2))
        self.texto_versao = ttk.Label(self.faixa_versao, style="CartaoTexto.TLabel")
        self.texto_versao.pack(side="left")
        # no exe, atualiza sozinho; pelo código (o dono), abre a página da versão
        self.botao_versao = ttk.Button(
            self.faixa_versao, text="Atualizar agora" if lugares.EXE else "Baixar",
            takefocus=0, command=self.atualizar_agora)
        self.botao_versao.pack(side="right")

        abas = ttk.Notebook(raiz, takefocus=0)
        abas.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.abas = abas
        rendimento = ttk.Frame(abas, padding=(16, 14))
        configuracoes = ttk.Frame(abas, padding=(16, 12))
        registro = ttk.Frame(abas, padding=(10, 10))
        abas.add(rendimento, text="Rendimento")
        abas.add(configuracoes, text="Configurações")
        abas.add(registro, text="Registro")

        # ----- aba Rendimento: quanto o bot rende e quando é a próxima venda -----
        linha = ttk.Frame(rendimento)
        linha.pack(fill="x")
        self.ganho = ttk.Label(linha, text="—", style="Ganho.TLabel")
        self.ganho.pack(side="left")
        self.ganho_de = ttk.Label(linha, style="Fraco.TLabel")
        self.ganho_de.pack(side="left", padx=(10, 0), pady=(14, 0))

        # a próxima venda, em destaque: a contagem grande
        proxima = ttk.Frame(rendimento, style="Cartao.TFrame", padding=(14, 10))
        proxima.pack(fill="x", pady=(14, 0))
        ttk.Label(proxima, text="PRÓXIMA VENDA", style="CartaoSecao.TLabel").pack(fill="x")
        dentro = ttk.Frame(proxima, style="Dentro.TFrame")
        dentro.pack(fill="x")
        self.contagem = ttk.Label(dentro, text="—", style="Contagem.TLabel")
        self.contagem.pack(side="left")
        self.contagem_quando = ttk.Label(dentro, style="CartaoQuando.TLabel")
        self.contagem_quando.pack(side="left", padx=(14, 0), pady=(16, 0))
        # o aviso no lugar da contagem: o /sts desativado, ou o time sem o que vender
        self.proxima = ttk.Label(proxima, style="CartaoTexto.TLabel", justify="left")
        self.proxima_visivel = False
        self.rotulos_quebrados.append((rendimento, self.proxima, 2 * 16 + 2 * 14))

        ttk.Label(rendimento, text="PELAS VENDAS NO /STS", style="Secao.TLabel").pack(
            fill="x", pady=(16, 4))
        cartoes = ttk.Frame(rendimento)
        cartoes.pack(fill="x")
        self.cartoes = {}
        for coluna, (chave, titulo) in enumerate((("hora", "Última hora"),
                                                  ("minuto", "Média por minuto"))):
            cartao = ttk.Frame(cartoes, style="Cartao.TFrame", padding=(10, 8))
            cartao.grid(row=0, column=coluna, sticky="nsew", padx=(0 if coluna == 0 else 8, 0))
            cartoes.columnconfigure(coluna, weight=1, uniform="cartoes")
            ttk.Label(cartao, text=titulo, style="CartaoFraco.TLabel").pack(fill="x")
            valor = ttk.Label(cartao, text="—", style="CartaoValor.TLabel")
            valor.pack(fill="x")
            detalhe = ttk.Label(cartao, style="CartaoFraco.TLabel", justify="left")
            detalhe.pack(fill="x")
            self.cartoes[chave] = (valor, detalhe)
        self.ovos = ttk.Label(rendimento, justify="left", style="Fraco.TLabel")
        self.ovos.pack(fill="x", pady=(12, 0))
        self.rotulos_quebrados.append((rendimento, self.ovos, 2 * 16))
        # quantos Magikarps as caixas de pegar ainda têm, e até quando dão
        self.estoque = ttk.Label(rendimento, justify="left", style="Fraco.TLabel")
        self.estoque.pack(fill="x", pady=(4, 0))
        self.rotulos_quebrados.append((rendimento, self.estoque, 2 * 16))
        # o próximo reinício do servidor, pelo /uar tempo (reinicio.py)
        self.reinicio = ttk.Label(rendimento, justify="left", style="Fraco.TLabel")
        self.reinicio.pack(fill="x", pady=(4, 0))
        self.rotulos_quebrados.append((rendimento, self.reinicio, 2 * 16))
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
            botao = ttk.Checkbutton(configuracoes, variable=variavel, text=texto,
                                    takefocus=0, command=comando)
            botao.pack(fill="x", pady=(4, 0))
            return botao

        secao("VOLTAR A AGIR DEPOIS QUE VOCÊ SAI DO JOGO", primeira=True)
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

        secao("O QUE O BOT FAZ")
        # a chave VIP: com VIP, o PC abre pelo /pc; sem, pelo PC ao lado das pastures
        self.vip = tk.BooleanVar(value=preferencias.get("vip") is not False)
        vip = ttk.Frame(configuracoes)
        vip.pack(fill="x", pady=(4, 2))
        self.chave_vip = Chave(vip, self.vip, self._mudou_vip, escala)
        self.chave_vip.pack(side="left")
        rotulo = ttk.Label(vip, text="VIP", style="Forte.TLabel", cursor="hand2")
        rotulo.pack(side="left", padx=(8, 0))
        rotulo.bind("<Button-1>", self.chave_vip.trocar)
        self.dica_vip = ttk.Label(vip, style="Fraco.TLabel")
        self.dica_vip.pack(side="left", padx=(8, 0))
        # o modo exploração: num clique, "Só vender" e "/sts enquanto você joga"; de novo,
        # volta como estava (o que estava fica em preferencias.json)
        self.exploracao = tk.BooleanVar(value=isinstance(preferencias.get("exploracao"), dict))
        self.botao_exploracao = ttk.Checkbutton(
            vip, text="Modo exploração", variable=self.exploracao, takefocus=0,
            style="Opcao.Toolbutton", command=self._mudou_exploracao)
        self.botao_exploracao.pack(side="right")
        self.so_vender = tk.BooleanVar(value=preferencias.get("so_vender") is True)
        opcao(self.so_vender, "Só vender, sem coletar os ovos", self._mudou_so_vender)
        self.vender_100 = tk.BooleanVar(value=preferencias.get("vender_100") is True)
        opcao(self.vender_100, "Vender também os Magikarps 100%", self._mudou_vender_100)
        # o /sts enquanto você joga: vende com você no jogo (só Magikarp, como sempre)
        # só com VIP: sem o /pc, explorando, não haveria de onde trazer Magikarps (v5.4)
        self.vender_jogando = tk.BooleanVar(value=preferencias.get("vender_jogando") is True
                                            and self.vip.get())
        self.botao_jogando = opcao(self.vender_jogando,
                                   "/sts enquanto você joga (só VIP; vende só Magikarp)",
                                   self._mudou_vender_jogando)
        # abrir com o Windows: perto do relógio, sem ligar; o "Vai breedar hoje?" ao
        # abrir o Minecraft lembra que ele está ali
        self.com_windows = tk.BooleanVar(value=bandeja.abre_com_windows() is not None)
        opcao(self.com_windows, "Abrir com o Windows (perto do relógio, sem ligar)",
              self._mudou_com_windows)
        self._so_com_vip()

        secao("HOMES (O NOME DE CADA UMA)")
        homes = ttk.Frame(configuracoes)
        homes.pack(fill="x")
        self.homes = {}
        for linha, (chave, texto, padrao) in enumerate((
                ("home_pastures", "De frente para as pastures", coletor.HOME_PASTURES),
                ("home_pc", "De frente para o PC", coletor.HOME_PC))):
            ttk.Label(homes, text=texto).grid(row=linha, column=0, sticky="w", pady=2)
            ttk.Label(homes, text="/home", style="Fraco.TLabel").grid(
                row=linha, column=1, sticky="e", padx=(14, 4))
            nome = tk.StringVar(value=coletor.nome_de_home(preferencias.get(chave), padrao))
            entrada = ttk.Entry(homes, textvariable=nome, width=16)
            entrada.grid(row=linha, column=2, sticky="w", pady=2)
            entrada.bind("<FocusOut>", lambda e, k=chave: self._mudou_home(k))
            entrada.bind("<Return>", lambda e, k=chave: self._mudou_home(k))
            self.homes[chave] = (nome, padrao, entrada)

        secao("BOXES DO PC")
        caixas = ttk.Frame(configuracoes)
        caixas.pack(fill="x")
        self.caixas = _caixas_das_preferencias(preferencias)
        ttk.Button(caixas, text="Nomear boxes", takefocus=0,
                   command=self.abrir_caixas).pack(side="left")
        self.resumo_caixas = ttk.Label(caixas, style="Fraco.TLabel", justify="left")
        self.resumo_caixas.pack(side="left", padx=(10, 0), fill="x", expand=True)
        self.rotulos_quebrados.append((configuracoes, self.resumo_caixas, 2 * 16 + 140))
        self.janela_caixas = None
        self._mostrar_caixas()

        secao("CONFERIR E PROBLEMAS")
        problemas = ttk.Frame(configuracoes)
        problemas.pack(fill="x")
        self.botao_testar = ttk.Button(problemas, text="Testar configuração", takefocus=0,
                                       command=self.testar)
        self.botao_testar.pack(side="left")
        self.botao_gravar = ttk.Button(problemas, text="Salvar gravação", takefocus=0,
                                       command=self.salvar_gravacao)
        self.botao_gravar.pack(side="left", padx=(8, 0))
        rotulo = ttk.Label(problemas, style="Fraco.TLabel", justify="left",
                           text="Testar: o jogo, o /sts e o PC, sem vender. Gravação: os "
                                "últimos minutos, para ver por que o bot parou.")
        rotulo.pack(side="left", padx=(10, 0), fill="x", expand=True)
        self.rotulos_quebrados.append((configuracoes, rotulo, 2 * 16 + 300))

        secao("ANTES DE LIGAR")
        self.lembrete = explicar(
            "Minecraft aberto e sem minimizar, com F3+P (pausa ao perder o foco desligada); "
            "o personagem de frente para as 4 pastures; no PC, as boxes de \"Nomear boxes\" "
            "(de começo, \"Box 1\" a \"Box 3\"; com o jogo em português, \"Pasta 1\" a "
            "\"Pasta 3\").",
            recuo=0)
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
        s.configure("Dentro.TFrame", background=c["superficie"])
        s.configure("CartaoSecao.TLabel", background=c["superficie"], foreground=c["fraco"],
                    font=("Segoe UI", 8, "bold"))
        s.configure("Contagem.TLabel", background=c["superficie"],
                    font=("Segoe UI", 30, "bold"))
        s.configure("CartaoQuando.TLabel", background=c["superficie"],
                    foreground=c["fraco"], font=("Segoe UI", 11))
        s.configure("CartaoTexto.TLabel", background=c["superficie"], font=fonte)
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
        s.configure("TRadiobutton", background=c["fundo"], foreground=c["texto"],
                    indicatorbackground=c["superficie"], indicatorforeground=c["verde"],
                    upperbordercolor=c["caixa"], lowerbordercolor=c["caixa"],
                    indicatorsize=15, indicatormargin=(0, 0, 6, 0), font=fonte)
        s.map("TRadiobutton", background=[("active", c["fundo"])],
              indicatorbackground=[("pressed", c["botao_ativo"]),
                                   ("active", c["superficie"])])
        s.configure("TEntry", fieldbackground=c["superficie"], foreground=c["texto"],
                    insertcolor=c["texto"], bordercolor=c["borda"], lightcolor=c["superficie"],
                    darkcolor=c["superficie"], padding=(6, 3))
        s.map("TEntry", bordercolor=[("focus", c["verde"])],
              lightcolor=[("focus", c["superficie"])])
        s.configure("Vertical.TScrollbar", background=c["botao"], troughcolor=c["registro"],
                    bordercolor=c["registro"], lightcolor=c["botao"], darkcolor=c["botao"],
                    arrowcolor=c["fraco"])
        s.map("Vertical.TScrollbar", background=[("active", c["botao_ativo"])])
        self.raiz.configure(background=c["fundo"])
        self.bolinha.configure(background=c["fundo"])
        self.registro.configure(background=c["registro"], foreground=c["texto"],
                                insertbackground=c["texto"],
                                selectbackground=c["escolhido"], selectforeground=c["texto"])
        self.chave_vip.desenhar(c)
        self.dica_vip.configure(text=self._dica_vip())
        if self.desenvolvedor is not None:
            self.desenvolvedor.configure(background=c["fundo"])
        if self.janela_caixas is not None:
            self.janela_caixas.configure(background=c["fundo"])
            self.lista_caixas.configure(background=c["fundo"])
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
                               respiro=self.retomar.get(),
                               vender_100=self.vender_100.get(),
                               so_vender=self.so_vender.get(),
                               vip=self.vip.get(),
                               home_pastures=self._home("home_pastures"),
                               home_pc=self._home("home_pc"),
                               caixas=self.caixas,
                               vender_jogando=self.vender_jogando.get(),
                               notificar=self.notificar)
        print(f"\n===== {time.strftime('%d/%m/%Y')} (carsex {lugares.VERSAO}) =====")
        escolhas = []
        if not self.vip.get():
            escolhas.append(f"sem VIP ({self._dica_vip()})")
        if (self._home("home_pastures"), self._home("home_pc")) != (
                coletor.HOME_PASTURES, coletor.HOME_PC):
            escolhas.append(f"homes: /home {self._home('home_pastures')} (pastures) e "
                            f"/home {self._home('home_pc')} (PC)")
        if self.caixas != pc.Caixas():
            escolhas.append(self._texto_caixas())
        if self.so_vender.get():
            escolhas.append("só vender, sem coletar")
        if self.vender_100.get():
            escolhas.append("vender também os 100%")
        if self.vender_jogando.get():
            escolhas.append("/sts enquanto você joga")
        if escolhas:
            print("escolhido no painel: " + "; ".join(escolhas))
        self.linha = threading.Thread(target=self._rodar, name="bot", daemon=True)
        self.linha.start()

    def _mudou_com_windows(self):
        ligado = self.com_windows.get()
        if not bandeja.abrir_com_windows(ligado):
            self.com_windows.set(not ligado)
            print(f"{coletor.hora()} não consegui mudar o abrir com o Windows")
            return
        print(f"{coletor.hora()} escolhido no painel: "
              + ("abrir com o Windows, perto do relógio e sem ligar; quando você abrir o "
                 "Minecraft, uma notificação lembra que o carsex está ali" if ligado
                 else "não abrir com o Windows"))

    def _vigiar_o_jogo(self, rodando):
        """A cada 5 s, com o bot desligado e o painel escondido perto do relógio: ao abrir
        o Minecraft, a notificação "Vai breedar hoje?" (uma vez por abertura do jogo)."""
        if time.time() < self.olhar_o_jogo_em:
            return
        self.olhar_o_jogo_em = time.time() + 5
        aberto = bool(fundo._janelas())
        escondido = self.raiz.state() in ("withdrawn", "iconic")
        if (aberto and self.jogo_aberto is False and not rodando and escondido):
            self.notificar("Vai breedar hoje?",
                           "O carsex está aqui perto do relógio. Clique para abrir o painel "
                           "e ligar.", "rendimento")
        self.jogo_aberto = aberto

    def _so_com_vip(self):
        """O "/sts enquanto você joga" e o modo exploração ficam apagados sem VIP."""
        estado = ["!disabled"] if self.vip.get() else ["disabled"]
        self.botao_jogando.state(estado)
        self.botao_exploracao.state(estado)

    def _dica_vip(self):
        if self.vip.get():
            return "o PC abre pelo /pc"
        return ("o PC na frente do personagem" if self.so_vender.get()
                else "o PC ao lado das pastures")

    def _home(self, chave):
        nome, padrao, _ = self.homes[chave]
        return coletor.nome_de_home(nome.get(), padrao)

    def _mudou_home(self, chave):
        nome, padrao, _ = self.homes[chave]
        escolhido = coletor.nome_de_home(nome.get(), padrao)
        nome.set(escolhido)
        if escolhido == coletor.nome_de_home(_preferencias().get(chave), padrao):
            return
        _guardar_preferencia(chave, escolhido)
        if self.bot:
            setattr(self.bot, chave, escolhido)
        print(f"{coletor.hora()} escolhido no painel: a home de frente para "
              + ("as pastures" if chave == "home_pastures" else "o PC")
              + f" é a /home {escolhido}")

    def _mudou_vender_jogando(self):
        if not self.vip.get():
            self.vender_jogando.set(False)
            return
        self._sair_da_exploracao()
        self._aplicar_vender_jogando(self.vender_jogando.get())

    def _aplicar_vender_jogando(self, ligado):
        self.vender_jogando.set(ligado)
        _guardar_preferencia("vender_jogando", ligado)
        if self.bot:
            self.bot.vender_jogando = ligado
            self.bot.proxima_com_voce = 0.0
        if ligado:
            print(f"{coletor.hora()} escolhido no painel: /sts enquanto você joga. Numa "
                  "pausa sua, sem menu nem chat aberto, o bot vende um Magikarp a cada 2:05 "
                  "e traz outros pelo /pc; se você vender à mão no aviso, ele percebe e "
                  "segue. Só Magikarp: os outros Pokémon do time nunca são vendidos.")
        else:
            print(f"{coletor.hora()} escolhido no painel: com você no jogo, o bot espera")

    def _mudou_exploracao(self):
        """O modo exploração: liga "Só vender" e "/sts enquanto você joga" num clique, para
        você sair explorando; desligado, volta como estava antes."""
        if self.exploracao.get() and not self.vip.get():
            self.exploracao.set(False)
            return
        if self.exploracao.get():
            _guardar_preferencia("exploracao", {"so_vender": self.so_vender.get(),
                                                "vender_jogando": self.vender_jogando.get()})
            print(f"{coletor.hora()} modo exploração: só vender e /sts enquanto você joga "
                  "(clique de novo para voltar como estava)")
            self._aplicar_so_vender(True)
            self._aplicar_vender_jogando(True)
            return
        antes = _preferencias().get("exploracao")
        antes = antes if isinstance(antes, dict) else {}
        _guardar_preferencia("exploracao", None)
        print(f"{coletor.hora()} fim do modo exploração: as opções voltam como estavam")
        self._aplicar_so_vender(antes.get("so_vender") is True)
        self._aplicar_vender_jogando(antes.get("vender_jogando") is True)

    def trocar_exploracao(self):
        """O item do menu do ícone: liga ou desliga o modo exploração."""
        self.exploracao.set(not self.exploracao.get())
        self._mudou_exploracao()

    def _sair_da_exploracao(self):
        """Mexeu à mão numa das duas opções: o modo exploração acaba, com as opções como
        você deixou."""
        if self.exploracao.get():
            self.exploracao.set(False)
            _guardar_preferencia("exploracao", None)

    # ----- as boxes do PC: os nomes, de quais pega e em qual guarda -----

    def _texto_caixas(self):
        c = self.caixas
        return (f"pega de {c.descricao()}; guarda os que ficam (100%, shiny, HA) "
                + (f"na {c.nome(c.guardar)}" if c.guardar else ": em nenhuma"))

    def _mostrar_caixas(self):
        self.resumo_caixas.configure(text=self._texto_caixas()[0].upper()
                                     + self._texto_caixas()[1:] + ".")

    def abrir_caixas(self):
        """A janela "Nomear boxes": as 50 caixas do PC, com o nome de cada uma no jogo e
        se o bot pega os Magikarps dela, e a caixa em que guarda os que ficam."""
        if self.janela_caixas is not None and self.janela_caixas.winfo_exists():
            self.janela_caixas.deiconify()
            self.janela_caixas.lift()
            return
        c = self.caixas
        janela = tk.Toplevel(self.raiz)
        janela.title(f"{TITULO} · boxes do PC")
        janela.configure(background=self.cor("fundo"))
        janela.geometry("%dx%d" % (round(520 * self.escala), round(600 * self.escala)))
        janela.minsize(round(460 * self.escala), round(360 * self.escala))
        self.janela_caixas = janela
        topo = ttk.Frame(janela, padding=(16, 14, 16, 6))
        topo.pack(fill="x")
        ttk.Label(topo, text="BOXES DO PC", style="Secao.TLabel").pack(anchor="w")
        ttk.Label(topo, style="Fraco.TLabel", justify="left", wraplength=460 * self.escala,
                  text="Marque de quais boxes o bot pega os Magikarps para vender (ele passa "
                       "para a seguinte quando uma acaba) e em qual guarda os que ficam "
                       "(100%, shiny, HA) quando o time enche deles. O nome é o da box no "
                       "seu jogo; vazio, o de fábrica (Box 7, ou Pasta 7 com o jogo em "
                       "português).").pack(anchor="w", pady=(2, 0))
        meio = ttk.Frame(janela, padding=(16, 6, 0, 0))
        meio.pack(fill="both", expand=True)
        lista = tk.Canvas(meio, highlightthickness=0, background=self.cor("fundo"))
        barra = ttk.Scrollbar(meio, orient="vertical", command=lista.yview)
        lista.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        lista.pack(side="left", fill="both", expand=True)
        self.lista_caixas = lista
        linhas = ttk.Frame(lista)
        lista.create_window(0, 0, window=linhas, anchor="nw")
        linhas.bind("<Configure>", lambda e: lista.configure(scrollregion=lista.bbox("all")))

        def rolar(evento):
            lista.yview_scroll(-1 if evento.delta > 0 else 1, "units")
        janela.bind("<MouseWheel>", rolar)

        for coluna, texto in enumerate(("BOX", "NOME NO JOGO", "PEGAR", "GUARDAR")):
            ttk.Label(linhas, text=texto, style="Secao.TLabel").grid(
                row=0, column=coluna, sticky="w", padx=(0, 12), pady=(0, 4))
        self.guardar_em = tk.IntVar(value=c.guardar or 0)
        self.campos_caixas = {}
        ttk.Radiobutton(linhas, text="nenhuma", variable=self.guardar_em, value=0,
                        takefocus=0).grid(row=1, column=3, sticky="w", pady=(0, 4))
        for n in range(1, pc.N_CAIXAS + 1):
            linha = n + 1
            ttk.Label(linhas, text=f"Box {n}").grid(row=linha, column=0, sticky="w",
                                                     padx=(0, 12))
            nome = tk.StringVar(value=c.nomes.get(n, ""))
            ttk.Entry(linhas, textvariable=nome, width=24).grid(
                row=linha, column=1, sticky="w", padx=(0, 12), pady=1)
            pegar = tk.BooleanVar(value=n in c.ativas)
            ttk.Checkbutton(linhas, variable=pegar, takefocus=0).grid(
                row=linha, column=2, sticky="w", padx=(10, 12))
            ttk.Radiobutton(linhas, variable=self.guardar_em, value=n, takefocus=0).grid(
                row=linha, column=3, sticky="w", padx=(14, 0))
            self.campos_caixas[n] = (nome, pegar)
        botoes = ttk.Frame(janela, padding=(16, 10))
        botoes.pack(fill="x")
        ttk.Button(botoes, text="Salvar", style="Ligar.TButton", takefocus=0,
                   command=self._salvar_caixas).pack(side="right")
        ttk.Button(botoes, text="Cancelar", takefocus=0,
                   command=self._fechar_caixas).pack(side="right", padx=(0, 8))
        janela.protocol("WM_DELETE_WINDOW", self._fechar_caixas)
        _barra_de_titulo(janela, escura=self.tema == "escuro")

    def _fechar_caixas(self):
        if self.janela_caixas is not None:
            self.janela_caixas.destroy()
        self.janela_caixas = None

    def _caixas_da_janela(self):
        """As escolhas da janela "Nomear boxes", conferidas: (Caixas, None) ou (None, o
        problema)."""
        nomes = {n: nome.get().strip() for n, (nome, _) in self.campos_caixas.items()
                 if nome.get().strip()}
        ativas = [n for n, (_, pegar) in self.campos_caixas.items() if pegar.get()]
        guardar = self.guardar_em.get() or None
        for n, nome in nomes.items():
            letras = pc.letras_desconhecidas(nome)
            if letras:
                return None, (f"O nome da Box {n} tem letras que o bot não sabe ler: "
                              + " ".join(letras) + ". Use só letras, números e acentos.")
        if not ativas:
            return None, "Marque ao menos uma box para o bot pegar os Magikarps."
        if guardar in ativas:
            return None, (f"A Box {guardar} está marcada para pegar e para guardar. A de "
                          "guardar não pode ser de pegar: o bot traria de volta o que "
                          "guardou.")
        caixas = pc.Caixas(nomes, ativas, guardar)
        donos = {}
        for n in range(1, pc.N_CAIXAS + 1):
            for texto in caixas.textos(n):
                if texto in donos:
                    return None, (f"A Box {donos[texto]} e a Box {n} ficaram com o mesmo "
                                  f"nome, \"{texto}\": o bot não saberia qual é qual.")
                donos[texto] = n
        return caixas, None

    def _salvar_caixas(self):
        caixas, problema = self._caixas_da_janela()
        if problema:
            messagebox.showwarning("Boxes do PC", problema, parent=self.janela_caixas)
            return
        self._fechar_caixas()
        if caixas == self.caixas:
            return
        self.caixas = caixas
        _guardar_preferencia("caixas", {
            "nomes": {str(n): nome for n, nome in caixas.nomes.items()},
            "ativas": caixas.ativas, "guardar": caixas.guardar})
        self._mostrar_caixas()
        if self.bot:
            self.bot.caixas = caixas
            self.bot.boxes_conferidas = False  # confere as novas na próxima ida ao PC
        print(f"{coletor.hora()} escolhido no painel: {self._texto_caixas()}")

    def _confirmar_frente_do_pc(self):
        """Só vender sem VIP: o aviso de deixar o personagem de frente para o PC. True se
        você confirmou."""
        pc_cmd = f"/home {self._home('home_pc')}"
        return messagebox.askokcancel(
            "Só vender, sem VIP",
            "Sem VIP, o bot abre o PC que está na frente do personagem.\n\n"
            "Deixe o personagem parado de frente para o PC, olhando para ele.\n\n"
            f"Se o servidor mandar você para o spawn, o bot usa o {pc_cmd} para voltar "
            f"para a frente do PC: marque essa home ali ({pc_cmd.replace('/home', '/sethome')}).",
            icon="info", parent=self.raiz)

    def _mudou_vip(self):
        ligado = self.vip.get()
        if not ligado and self.so_vender.get() and not self._confirmar_frente_do_pc():
            self.vip.set(True)
            self.chave_vip.desenhar()
            return
        self.dica_vip.configure(text=self._dica_vip())
        if not ligado:
            # sem VIP, sem o /sts enquanto você joga (e sem o modo exploração)
            if self.exploracao.get():
                self.trocar_exploracao()
            if self.vender_jogando.get():
                self._aplicar_vender_jogando(False)
        self._so_com_vip()
        if self.bot:
            self.bot.vip = ligado
            if ligado:
                # o /pc de novo, mesmo que ele tenha falhado antes nesta ligada
                self.bot.comando_pc, self.bot.falhas_do_comando = None, 0
        _guardar_preferencia("vip", ligado)
        print(f"{coletor.hora()} escolhido no painel: "
              + ("VIP (o PC abre pelo /pc)" if ligado else f"sem VIP ({self._dica_vip()})"))

    def _mudou_so_vender(self):
        marcado = self.so_vender.get()
        if marcado and not self.vip.get() and not self._confirmar_frente_do_pc():
            self.so_vender.set(False)
            return
        self._sair_da_exploracao()
        self._aplicar_so_vender(marcado)

    def _aplicar_so_vender(self, marcado):
        self.so_vender.set(marcado)
        self.dica_vip.configure(text=self._dica_vip())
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

    # ----- modo desenvolvedor: cada ação na hora, para testar -----

    ACOES = (("Vender agora", "vender"), ("Trazer do PC agora", "pc"),
             ("Só abrir o PC", "abrir_pc"), ("Coletar agora", "coletar"),
             ("Olhar as pastures", "olhar"), ("Conferir a carteira", "carteira"),
             ("/home das pastures", "home_pastures"), ("/home do PC", "home_pc"),
             ("Fingir que foi para o spawn", "spawn"), ("Zerar as esperas", "esperas"),
             ("Guardar os que ficam", "guardar"))

    def abrir_desenvolvedor(self):
        """A janela do modo desenvolvedor (o botão escondido: Ctrl+Shift+clique na
        bolinha da situação, ou Ctrl+Shift+D)."""
        if self.desenvolvedor is not None and self.desenvolvedor.winfo_exists():
            self.desenvolvedor.deiconify()
            self.desenvolvedor.lift()
            return
        janela = tk.Toplevel(self.raiz)
        janela.title(f"{TITULO} · modo desenvolvedor")
        janela.configure(background=self.cor("fundo"))
        janela.resizable(False, False)
        self.desenvolvedor = janela
        corpo = ttk.Frame(janela, padding=(16, 14))
        corpo.pack(fill="both", expand=True)
        ttk.Label(corpo, text="MODO DESENVOLVEDOR", style="Secao.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(corpo, style="Fraco.TLabel", justify="left", wraplength=340,
                  text="Com o bot ligado, cada botão faz a ação na hora, sem esperar os "
                       "tempos do bot. O resultado aparece no Registro.").grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(2, 10))
        for i, (texto, acao) in enumerate(self.ACOES):
            ttk.Button(corpo, text=texto, takefocus=0,
                       command=lambda a=acao: self.pedir(a)).grid(
                row=2 + i // 2, column=i % 2, sticky="ew", padx=(0 if i % 2 == 0 else 6, 0),
                pady=3)
        corpo.columnconfigure(0, weight=1, uniform="acoes")
        corpo.columnconfigure(1, weight=1, uniform="acoes")
        ttk.Button(corpo, text="Salvar gravação", takefocus=0,
                   command=self.salvar_gravacao).grid(
            row=3 + len(self.ACOES) // 2, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        janela.protocol("WM_DELETE_WINDOW", self._fechar_desenvolvedor)
        _barra_de_titulo(janela, escura=self.tema == "escuro")

    def _fechar_desenvolvedor(self):
        if self.desenvolvedor is not None:
            self.desenvolvedor.destroy()
        self.desenvolvedor = None

    def pedir(self, acao):
        """Um botão do modo desenvolvedor: o bot faz a ação na próxima volta do laço."""
        self.abas.select(2)  # o Registro, onde aparece o resultado
        if not self.rodando() or self.parar.is_set():
            print(f"{coletor.hora()} modo desenvolvedor: ligue o bot para testar")
            return
        self.bot.pedir(acao)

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

    # ----- Pausar, Testar configuração, a versão nova, a bandeja -----

    def pausar(self):
        """O botão Pausar (e Ctrl+Alt+P): o bot fica parado 15 min; de novo, retoma."""
        if not self.rodando() or self.parar.is_set():
            return
        if self.bot.pausado():
            self.bot.retomar()
        else:
            self.bot.pausar()
        self.atualizar(de_novo=False)

    def testando(self):
        return self.teste is not None and self.teste.is_alive()

    def testar(self):
        """Confere a configuração e escreve o resultado no Registro. Com o bot ligado, ele
        faz o teste na próxima volta (com você fora do Minecraft)."""
        self.abas.select(2)  # o Registro, onde aparece o resultado
        if self.rodando():
            if not self.parar.is_set():
                print(f"{coletor.hora()} o teste da configuração começa na próxima volta "
                      "do bot, com você fora do Minecraft")
                self.bot.pedir("testar")
            return
        if self.testando():
            return
        bot = coletor.Bot(False, respiro=self.retomar.get(), so_vender=self.so_vender.get(),
                          vip=self.vip.get(), home_pastures=self._home("home_pastures"),
                          home_pc=self._home("home_pc"), caixas=self.caixas)
        self.teste = threading.Thread(target=self._testar, args=(bot,), name="teste",
                                      daemon=True)
        self.teste.start()
        self.atualizar(de_novo=False)

    def _testar(self, bot):
        try:
            bot.testar_configuracao()
        except fundo.Desligado:
            pass
        except Exception:  # erro que o teste não esperava: registra
            print(traceback.format_exc())
        finally:
            fundo.soltar_tudo()

    def iniciar_extras(self):
        """O ícone na bandeja, o atalho Ctrl+Alt+P, o aviso na tela e a conferência de
        versão nova: só no painel de verdade (main), não nos testes."""
        try:
            self.bandeja = bandeja.Bandeja(
                pausado=lambda: bool(self.bot and self.rodando() and self.bot.pausado()),
                ligado=lambda: self.rodando() and not self.parar.is_set(),
                exploracao=self.exploracao.get)
        except Exception:
            print(f"{coletor.hora()} sem o ícone na bandeja: {traceback.format_exc()}")
            self.bandeja = None
        if self.bandeja and not self.bandeja.atalho:
            print(f"{coletor.hora()} aviso: outro programa já usa o {coletor.ATALHO_PAUSA}; "
                  "pause pelo botão do painel ou pelo ícone perto do relógio")
        try:
            self.aviso_na_tela = bandeja.AvisoNaTela(self.raiz)
        except Exception:
            self.aviso_na_tela = None
        self.raiz.bind("<Unmap>", self._minimizou)

        def conferir_versao():
            while True:
                nova = bandeja.versao_nova()
                if nova:
                    self.versao_nova = nova
                    return
                time.sleep(6 * 3600)

        threading.Thread(target=conferir_versao, name="versão", daemon=True).start()

    def _minimizou(self, evento):
        """Minimizado, o painel vai para a bandeja (sai da barra de tarefas)."""
        if evento.widget is not self.raiz or not self.bandeja:
            return

        def esconder():
            if self.raiz.state() == "iconic":
                self.raiz.withdraw()
                if not self.avisou_bandeja:
                    self.avisou_bandeja = True
                    self.bandeja.balao("O carsex continua aqui",
                                       "Um clique no ícone abre o painel de novo.")

        self.raiz.after_idle(esconder)

    def notificar(self, titulo, texto, aba=None):
        """Uma notificação do Windows, saindo do ícone perto do relógio (do bot, de
        qualquer thread); clicada, abre o painel na `aba`. Sem o ícone (nos testes),
        nada."""
        if self.bandeja:
            self.bandeja.balao(titulo, texto, aba)
            self.notificou_em = time.time()

    def mostrar_painel(self):
        self.raiz.deiconify()
        self.raiz.state("normal")
        self.raiz.lift()
        self.raiz.focus_force()

    def baixar_versao(self):
        if self.versao_nova:
            webbrowser.open(self.versao_nova[1])

    def atualizar_agora(self):
        """No exe: baixa o carsex.exe novo, desliga o bot, troca o exe e abre de novo
        (ligado, se estava). Pelo código, abre a página da versão nova."""
        if not self.versao_nova or self.atualizacao == "baixando":
            return
        if not lugares.EXE:
            self.baixar_versao()
            return
        tag = self.versao_nova[0]
        ligado = self.rodando() and not self.parar.is_set()
        if not messagebox.askyesno(
                TITULO, f"Atualizar para a {tag}?\n\nO bot baixa a versão nova (uns 31 MB), "
                        "desliga, troca o carsex.exe e abre de novo"
                        + (", já ligado." if ligado else ".")
                        + " As vendas e as suas escolhas continuam.", parent=self.raiz):
            return
        self.ligar_depois = ligado
        self.atualizacao = "baixando"
        self.baixado = (0, 0)
        self.botao_versao.configure(state="disabled")
        novo = lugares.DADOS / bandeja.NOVO
        print(f"{coletor.hora()} baixando a {tag}")

        def baixar():
            def progresso(baixado, total):
                self.baixado = (baixado, total)
            certo = bandeja.baixar(tag, novo, progresso)
            self.atualizacao = "baixou" if certo else "falhou"

        threading.Thread(target=baixar, name="atualizar", daemon=True).start()

    def _andar_atualizacao(self, rodando):
        """A cada 250 ms, durante o "Atualizar agora": o quanto baixou e, baixado, desliga
        o bot e troca o exe."""
        tag = self.versao_nova[0]
        if self.atualizacao == "baixando":
            baixado, total = self.baixado
            self.texto_versao.configure(
                text=f"Baixando a {tag}: {baixado / 1e6:.0f}"
                     + (f" de {total / 1e6:.0f} MB" if total else " MB"))
        elif self.atualizacao == "falhou":
            self.atualizacao = None
            print(f"{coletor.hora()} não consegui baixar a {tag}: tente de novo daqui a pouco")
            self.texto_versao.configure(text=f"Não consegui baixar a {tag}. Tente de novo.")
            self.botao_versao.configure(state="normal")
        elif self.atualizacao == "baixou":
            if rodando:
                self.texto_versao.configure(text=f"Baixei a {tag}: desligando o bot...")
                self.desligar()
                return
            self.atualizacao = "trocando"
            print(f"{coletor.hora()} baixei a {tag}: o painel fecha e abre de novo atualizado")
            bandeja.trocar_pelo_novo(lugares.DADOS / bandeja.NOVO, self.ligar_depois)
            self.fechando = True

    def _extras(self, rodando):
        """A cada 250 ms: os pedidos do ícone e do atalho, o aviso na tela, a dica do ícone
        e a faixa da versão nova."""
        if self.bandeja:
            self._vigiar_o_jogo(rodando)
            while not self.bandeja.pedidos.empty():
                pedido = self.bandeja.pedidos.get()
                if pedido == "abrir":
                    self.mostrar_painel()
                elif pedido.startswith("abrir:"):
                    self.mostrar_painel()
                    self.abas.select(bandeja.ABAS.index(pedido[6:]))
                elif pedido == "pausar":
                    self.pausar()
                elif pedido == "exploracao":
                    self.trocar_exploracao()
                elif pedido == "fechar":
                    self.mostrar_painel()
                    self.fechar()
            dica = f"{TITULO}: {self.situacao.cget('text')}"
            if rodando and not self.parar.is_set():
                falta = self.bot.proxima_venda() - time.time()
                if falta > 0:
                    dica += f"\nPróxima venda em {int(falta // 60)}:{int(falta % 60):02d}"
            self.bandeja.dica(dica)
        if self.aviso_na_tela:
            aviso = self.bot.aviso if rodando and self.bot else None
            if aviso:
                self.aviso_na_tela.mostrar(*aviso, fundo._janela())
            else:
                self.aviso_na_tela.esconder()
        if self.atualizacao:
            self._andar_atualizacao(rodando)
        if self.versao_nova and not self.faixa_versao.winfo_ismapped():
            self.texto_versao.configure(
                text=f"Versão nova disponível: {self.versao_nova[0]} (esta é a "
                     f"{lugares.VERSAO})")
            self.faixa_versao.pack(fill="x", padx=12, pady=(0, 8), before=self.abas)

    def _texto_reinicio(self, rodando):
        """Quando o servidor reinicia, pela última leitura do /uar tempo."""
        if self.bot is None or not rodando:
            return ""
        quando = self.bot.reinicio_em
        if not quando:
            return "Reinício do servidor: confiro com o /uar tempo."
        hora = time.strftime("%H:%M", time.localtime(quando))
        falta = quando - time.time()
        if falta < 0:
            return f"Reinício do servidor: previsto para as {hora}; confiro de novo."
        return f"Reinício do servidor às {hora} (em {reinicio.duracao(falta)})."

    def _texto_estoque(self):
        """Quantos Magikarps as caixas de pegar têm (da última vez que o bot as viu) e
        até quando dão, a 1 venda a cada 2:05."""
        ativas = self.caixas.ativas
        contadas = {c: pc.estoque[c] for c in ativas if c in pc.estoque}
        if not contadas:
            return "Magikarps nas caixas: conto quando o bot abrir o PC."
        total = sum(contadas.values())
        if not total and len(contadas) == len(ativas):
            return ("Nas caixas: acabaram os Magikarps para vender. Encha as caixas de "
                    "pegar (" + self.caixas.descricao() + ").")
        segundos = total * vendedor.ESPERA_VENDA
        fim = time.localtime(time.time() + segundos)
        quando = time.strftime("%H:%M" if segundos < 20 * 3600 else "%d/%m, %H:%M", fim)
        horas, minutos = divmod(round(segundos / 60), 60)
        duracao = f"{horas} h {minutos:02d} min" if horas else f"{minutos} min"
        return (f"Nas caixas: {'pelo menos' if len(contadas) < len(ativas) else 'uns'} "
                f"{total} Magikarps para vender, até umas {quando} ({duracao} de vendas).")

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
            if self.bandeja:
                self.bandeja.fechar()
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
        testando = self.testando()
        self.botao_ligar.configure(state="disabled" if rodando or testando else "normal")
        self.botao_desligar.configure(
            state="normal" if rodando and not self.parar.is_set() else "disabled")
        self.botao_pausar.configure(
            text="Retomar" if rodando and self.bot.pausado() else "Pausar",
            state="normal" if rodando and not self.parar.is_set() else "disabled")
        self.botao_testar.configure(state="disabled" if testando else "normal")
        self._mostrar_ganhos(rodando)
        self.estoque.configure(text=self._texto_estoque())
        self.reinicio.configure(text=self._texto_reinicio(rodando))
        self._extras(rodando)
        if not de_novo:
            return

        if (self.fechando and not rodando and time.time() - self.notificou_em < 5
                and time.time() - self.pediu_em <= 60):
            # o resumo de quando desligou: alguns segundos à vista antes de o ícone (e a
            # notificação com ele) sumir
            self.raiz.withdraw()
        elif self.fechando and (not rodando or time.time() - self.pediu_em > 60):
            fundo.soltar_tudo()
            if self.bandeja:
                self.bandeja.fechar()
            self.raiz.destroy()
            return
        self.raiz.after(250, self.atualizar)

    def _mostrar_ganhos(self, rodando):
        """Quanto o bot rende: a vez ligada em destaque (pela carteira, se leu), a
        contagem até a próxima venda e os cartões (pelas vendas)."""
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
            quando = "desde que ligou" if rodando else "da última vez ligado"
            de_quando = quando
        elif self.sessoes:
            vez = dict(self.sessoes[-1])
            vez["carteira_inicio_em"], vez["carteira_fim_em"] = vez["inicio"], vez["fim"]
            de_quando = "da última vez ligado"
            quando = (de_quando + " ("
                      + time.strftime("%d/%m às %H:%M", time.localtime(vez["inicio"])) + ")")
        if vez is None:
            self.ganho.configure(text="—", foreground=self.cor("verde"))
            self.ganho_de.configure(text="o bot ainda não ficou ligado vendendo")
        else:
            if vez["carteira_inicio"] is not None and vez["carteira_fim"] is not None:
                ganho = vez["carteira_fim"] - vez["carteira_inicio"]
                de = (f"na carteira {quando} · lida às "
                      + time.strftime("%H:%M", time.localtime(vez["carteira_fim_em"])))
            else:
                ganho = vez["moedas"]
                de = f"pelas vendas {quando} (sem ler a carteira)"
            sinal = "+" if ganho >= 0 else "−"
            self.ganho.configure(text=f"{sinal}{_moedas(abs(ganho))}",
                                 foreground=self.cor("verde" if ganho >= 0 else "vermelho"))
            self.ganho_de.configure(text=de)

        # pelas vendas: a última hora e a média por minuto da vez ligada
        vendas, moedas = self.contas.desde(agora - 3600)
        valor, detalhe = self.cartoes["hora"]
        valor.configure(text=_moedas(moedas))
        detalhe.configure(text=_vendas(vendas))
        valor, detalhe = self.cartoes["minuto"]
        ligado = 0.0 if vez is None else max(0.0, vez["fim"] - vez["inicio"])
        if vez is None:
            valor.configure(text="—")
            detalhe.configure(text="")
        elif ligado < MEDIA_DEPOIS:
            valor.configure(text="—")
            detalhe.configure(text=f"aparece com {MEDIA_DEPOIS // 60} min ligado")
        else:
            valor.configure(text=_moedas(vez["moedas"] / (ligado / 60)))
            detalhe.configure(text=de_quando)
        if vez is None:
            self.ovos.configure(text="")
        else:
            possiveis = max(1.0, ligado / vendedor.ESPERA_VENDA)
            aproveitamento = min(100, round(100 * vez["vendas"] / possiveis))
            self.ovos.configure(text=f"{vez['ovos']} ovos coletados · aproveitamento das "
                                     f"vendas: {aproveitamento}%")

        # a próxima venda: a contagem, ou o aviso de por que não há uma
        aviso, cor = "", "texto"
        ligado_agora = rodando and not self.parar.is_set()
        if ligado_agora and self.bot.vendedor.bloqueado:
            nao_vende = "shiny" if self.bot.vendedor.vender_100 else "100%, shiny"
            contagem, quando_venda, cor = "parada", "", "vermelho"
            aviso = (f"O time só tem Pokémon que o bot não vende ({nao_vende} ou não "
                     f"reconhecido): tire algum do time para as vendas voltarem.")
        elif ligado_agora and self.bot.vendedor.desativado is not None:
            desde = time.strftime("%H:%M", time.localtime(self.bot.vendedor.desativado))
            de_novo = time.strftime("%H:%M:%S", time.localtime(self.bot.proxima_venda()))
            aviso = f"O servidor desativou o /sts às {desde} (faz isso antes de reiniciar)"
            if self.bot.so_vender:
                aviso += f": o bot espera e tenta vender de novo às {de_novo}."
            elif self.bot.fora_desde is not None:
                aviso += (f" e o bot está fora das pastures: tenta vender de novo às {de_novo} "
                          f"e, depois, usa o {self.bot.voltar_cmd}.")
            else:
                aviso += (f": o bot segue coletando os ovos e tenta vender de novo às "
                          f"{de_novo}, ou logo que voltar do spawn.")
            contagem, quando_venda, cor = "/sts desativado", f"de novo às {de_novo}", "amarelo"
        elif ligado_agora:
            quando_venda = self.bot.proxima_venda()
            falta = quando_venda - agora
            if falta <= 0:
                contagem, quando_venda = "agora", ""
            else:
                minutos, segundos = divmod(int(falta + 0.999), 60)
                contagem = f"{minutos}:{segundos:02d}"
                quando_venda = "às " + time.strftime("%H:%M:%S", time.localtime(quando_venda))
        else:
            contagem, quando_venda, cor = "—", "aparece com o bot ligado", "fraco"
        self.contagem.configure(text=contagem, foreground=self.cor(cor))
        self.contagem_quando.configure(text=quando_venda)
        self.proxima.configure(text=aviso)
        if bool(aviso) != self.proxima_visivel:
            self.proxima_visivel = bool(aviso)
            if aviso:
                self.proxima.pack(fill="x", pady=(4, 0))
            else:
                self.proxima.pack_forget()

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
        linhas.append(f"letras dos títulos do PC: {len(pc._glifos())}; 'Magikarp 100': "
                      f"{len(pc._desenho_do_titulo('Magikarp 100')[0])} de largura")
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
    if "--instalar" in sys.argv[1:]:
        # o exe novo, aberto pelo "Atualizar agora": troca o antigo e o abre de novo
        i = sys.argv.index("--instalar")
        bandeja.instalar(sys.argv[i + 1], sys.argv[i + 2], "--ligar" in sys.argv[1:])
        return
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
    if lugares.EXE:
        bandeja.apagar_o_novo(lugares.DADOS)  # o que sobrou de uma atualização
    comando = bandeja.abre_com_windows()
    if comando and comando != bandeja.comando_de_abrir():
        bandeja.abrir_com_windows(True)  # a pasta do bot mudou: o Windows abre a nova
    anterior = _user32.GetForegroundWindow()  # quem tinha o foco antes do painel aparecer
    raiz = tk.Tk()
    painel = Painel(raiz)
    painel.iniciar_extras()
    if minimizado:
        _abrir_minimizado(raiz, anterior, na_bandeja=painel.bandeja is not None)
    if "--ligar" in sys.argv[1:]:
        raiz.after(500, painel.ligar)
    raiz.mainloop()


if __name__ == "__main__":
    main()
