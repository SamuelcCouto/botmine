"""O carsex fora do painel: o ícone na bandeja do Windows (perto do relógio), o atalho
Ctrl+Alt+P, que pausa o bot de qualquer lugar (até de dentro do jogo), o aviso na tela
antes do /sts com você jogando e a conferência de versão nova no GitHub.

Só o painel de verdade (painel.main) cria o ícone e o atalho: os testes e a conferência
do exe não, para não aparecerem na tela de quem usa o PC nem tomarem o atalho do bot
que está ligado.

Nada aqui mexe no jogo: o atalho só é ouvido (RegisterHotKey), e o aviso é uma janela
por cima de tudo que não recebe o foco nem os cliques.
"""

import ctypes
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
import urllib.request
from ctypes import wintypes
from pathlib import Path

import lugares

user32 = ctypes.WinDLL("user32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM,
                             wintypes.LPARAM)

user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM,
                                  wintypes.LPARAM]
user32.DefWindowProcW.restype = LRESULT
user32.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR,
                                   wintypes.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, wintypes.HWND, wintypes.HMENU,
                                   wintypes.HINSTANCE, wintypes.LPVOID]
user32.CreateWindowExW.restype = wintypes.HWND
user32.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT,
                              ctypes.c_int, ctypes.c_int, wintypes.UINT]
user32.LoadImageW.restype = wintypes.HANDLE
user32.LoadIconW.argtypes = [wintypes.HINSTANCE, wintypes.LPVOID]
user32.LoadIconW.restype = wintypes.HICON
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM,
                                wintypes.LPARAM]
user32.TrackPopupMenu.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int,
                                  ctypes.c_int, wintypes.HWND, wintypes.LPVOID]
user32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_size_t,
                               wintypes.LPCWSTR]
user32.CreatePopupMenu.restype = wintypes.HMENU
user32.DestroyMenu.argtypes = [wintypes.HMENU]
user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT,
                               wintypes.UINT]
user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.LONG]
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, ctypes.c_int, wintypes.UINT]
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
kernel32.GetModuleHandleW.restype = wintypes.HMODULE
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

WM_DESTROY, WM_CLOSE, WM_NULL, WM_HOTKEY = 0x0002, 0x0010, 0x0000, 0x0312
WM_LBUTTONUP, WM_LBUTTONDBLCLK, WM_RBUTTONUP = 0x0202, 0x0203, 0x0205
WM_BANDEJA = 0x8000 + 1  # WM_APP + 1: o que acontece no ícone
NIM_ADD, NIM_MODIFY, NIM_DELETE = 0, 1, 2
NIF_MESSAGE, NIF_ICON, NIF_TIP, NIF_INFO = 0x1, 0x2, 0x4, 0x10
MOD_ALT, MOD_CONTROL, MOD_NOREPEAT = 0x1, 0x2, 0x4000
TECLA_P = 0x50
ATALHO = 1  # o número do atalho Ctrl+Alt+P

NIN_BALLOONUSERCLICK = 0x0405  # WM_USER + 5: clicaram na notificação
ABAS = ("rendimento", "configuracoes", "registro")

# o menu do ícone
ABRIR, PAUSAR, DESLIGAR_E_FECHAR, EXPLORACAO = 1, 2, 3, 4


class _Guid(ctypes.Structure):
    _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD),
                ("d", ctypes.c_ubyte * 8)]


class _Icone(ctypes.Structure):  # NOTIFYICONDATAW
    _fields_ = [("cbSize", wintypes.DWORD), ("hWnd", wintypes.HWND), ("uID", wintypes.UINT),
                ("uFlags", wintypes.UINT), ("uCallbackMessage", wintypes.UINT),
                ("hIcon", wintypes.HICON), ("szTip", wintypes.WCHAR * 128),
                ("dwState", wintypes.DWORD), ("dwStateMask", wintypes.DWORD),
                ("szInfo", wintypes.WCHAR * 256), ("uVersion", wintypes.UINT),
                ("szInfoTitle", wintypes.WCHAR * 64), ("dwInfoFlags", wintypes.DWORD),
                ("guidItem", _Guid), ("hBalloonIcon", wintypes.HICON)]


class _Classe(ctypes.Structure):  # WNDCLASSW
    _fields_ = [("style", wintypes.UINT), ("lpfnWndProc", WNDPROC),
                ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                ("hInstance", wintypes.HINSTANCE), ("hIcon", wintypes.HICON),
                ("hCursor", wintypes.HANDLE), ("hbrBackground", wintypes.HBRUSH),
                ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR)]


shell32.Shell_NotifyIconW.argtypes = [wintypes.DWORD, ctypes.POINTER(_Icone)]
user32.RegisterClassW.argtypes = [ctypes.POINTER(_Classe)]


class Bandeja:
    """O ícone do carsex perto do relógio, e o atalho Ctrl+Alt+P.

    Roda numa thread só dela, com a janela escondida que recebe os cliques no ícone e o
    atalho. O que o painel precisa fazer (abrir, pausar, desligar) vai para `pedidos`,
    que o painel lê a cada 250 ms: o Tk só pode ser mexido pela thread dele.
    `pausado()` diz se o bot está pausado, para o menu escrever "Pausar" ou "Retomar".
    """

    def __init__(self, pausado=lambda: False, ligado=lambda: False,
                 exploracao=lambda: False):
        self.pedidos = queue.Queue()
        self.pausado = pausado
        self.ligado = ligado
        self.exploracao = exploracao
        self.hwnd = None
        self.hicon = None
        self._explorer = 0  # a mensagem "TaskbarCreated" (o Explorer reiniciou)
        self.atalho = False  # o Ctrl+Alt+P foi registrado (outro programa pode tê-lo)
        self._dica = "carsex"
        self.aba_do_balao = None  # a aba que o clique na última notificação abre
        self._pronta = threading.Event()
        self._funcao = WNDPROC(self._mensagem)  # guardada: o Windows a chama depois
        threading.Thread(target=self._rodar, name="bandeja", daemon=True).start()
        self._pronta.wait(5)

    # ----- de qualquer thread -----

    def dica(self, texto):
        """O texto que aparece ao passar o mouse no ícone (até 127 letras)."""
        texto = texto[:127]
        if texto != self._dica and self.hwnd:
            self._dica = texto
            self._icone(NIM_MODIFY, NIF_TIP)

    def balao(self, titulo, texto, aba=None):
        """Uma notificação do Windows saindo do ícone. Clicada, abre o painel na `aba`
        ("rendimento", "configuracoes" ou "registro"; sem ela, como estava)."""
        if self.hwnd:
            self.aba_do_balao = aba if aba in ABAS else None
            self._icone(NIM_MODIFY, NIF_INFO, titulo=titulo, info=texto)

    def fechar(self):
        if self.hwnd:
            user32.PostMessageW(self.hwnd, WM_CLOSE, 0, 0)

    # ----- a thread do ícone -----

    def _icone(self, acao, campos, titulo="", info=""):
        dados = _Icone()
        dados.cbSize = ctypes.sizeof(_Icone)
        dados.hWnd = self.hwnd
        dados.uID = 1
        dados.uFlags = campos
        dados.uCallbackMessage = WM_BANDEJA
        dados.hIcon = self.hicon
        dados.szTip = self._dica
        dados.szInfoTitle = titulo[:63]
        dados.szInfo = info[:255]
        return shell32.Shell_NotifyIconW(acao, ctypes.byref(dados))

    def _rodar(self):
        instancia = kernel32.GetModuleHandleW(None)
        classe = _Classe()
        classe.lpfnWndProc = self._funcao
        classe.hInstance = instancia
        classe.lpszClassName = "carsex.Bandeja"
        user32.RegisterClassW(ctypes.byref(classe))
        self.hwnd = user32.CreateWindowExW(0, "carsex.Bandeja", "carsex bandeja", 0,
                                           0, 0, 0, 0, None, None, instancia, None)
        tamanho = user32.GetSystemMetrics(49)  # SM_CXSMICON: o ícone pequeno
        self.hicon = user32.LoadImageW(None, str(lugares.RECURSOS / "bot.ico"), 1,
                                       tamanho, tamanho, 0x10)  # IMAGE_ICON, LR_LOADFROMFILE
        if not self.hicon:
            self.hicon = user32.LoadIconW(None, ctypes.c_void_p(32512))  # IDI_APPLICATION
        # o Explorer reiniciado esquece os ícones: ele avisa com esta mensagem
        self._explorer = user32.RegisterWindowMessageW("TaskbarCreated")
        self._icone(NIM_ADD, NIF_MESSAGE | NIF_ICON | NIF_TIP)
        self.atalho = bool(user32.RegisterHotKey(self.hwnd, ATALHO,
                                                 MOD_CONTROL | MOD_ALT | MOD_NOREPEAT,
                                                 TECLA_P))
        self._pronta.set()
        mensagem = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(mensagem), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(mensagem))
            user32.DispatchMessageW(ctypes.byref(mensagem))

    def _mensagem(self, hwnd, mensagem, wparam, lparam):
        if mensagem == WM_BANDEJA:
            evento = lparam & 0xFFFF
            if evento in (WM_LBUTTONUP, WM_LBUTTONDBLCLK):
                self.pedidos.put("abrir")
            elif evento == NIN_BALLOONUSERCLICK:
                self.pedidos.put("abrir:" + self.aba_do_balao if self.aba_do_balao
                                 else "abrir")
            elif evento == WM_RBUTTONUP:
                self._menu()
            return 0
        if mensagem == WM_HOTKEY and wparam == ATALHO:
            self.pedidos.put("pausar")
            return 0
        if mensagem == self._explorer and self._explorer:
            self._icone(NIM_ADD, NIF_MESSAGE | NIF_ICON | NIF_TIP)
            return 0
        if mensagem == WM_DESTROY:
            self._icone(NIM_DELETE, 0)
            if self.atalho:
                user32.UnregisterHotKey(hwnd, ATALHO)
            user32.PostQuitMessage(0)
            return 0
        return user32.DefWindowProcW(hwnd, mensagem, wparam, lparam)

    def _menu(self):
        menu = user32.CreatePopupMenu()
        user32.AppendMenuW(menu, 0, ABRIR, "Abrir o painel")
        pausa = "Retomar" if self.pausado() else "Pausar 15 min"
        user32.AppendMenuW(menu, 0 if self.ligado() else 0x1, PAUSAR,  # MF_GRAYED
                           f"{pausa}\tCtrl+Alt+P")
        # MF_CHECKED: o modo exploração ligado
        user32.AppendMenuW(menu, 0x8 if self.exploracao() else 0, EXPLORACAO,
                           "Modo exploração")
        user32.AppendMenuW(menu, 0x800, 0, None)  # MF_SEPARATOR
        user32.AppendMenuW(menu, 0, DESLIGAR_E_FECHAR, "Desligar e fechar")
        ponto = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(ponto))
        # o menu só fecha ao clicar fora se a janela do ícone estiver em foco: é o que o
        # Windows pede (só acontece quando você clica no ícone)
        user32.SetForegroundWindow(self.hwnd)
        escolha = user32.TrackPopupMenu(menu, 0x0100 | 0x0002, ponto.x, ponto.y, 0,
                                        self.hwnd, None)  # TPM_RETURNCMD | TPM_RIGHTBUTTON
        user32.PostMessageW(self.hwnd, WM_NULL, 0, 0)
        user32.DestroyMenu(menu)
        if escolha == ABRIR:
            self.pedidos.put("abrir")
        elif escolha == PAUSAR:
            self.pedidos.put("pausar")
        elif escolha == DESLIGAR_E_FECHAR:
            self.pedidos.put("fechar")
        elif escolha == EXPLORACAO:
            self.pedidos.put("exploracao")


# ----- o aviso na tela, com você jogando -----

GWL_EXSTYLE = -20
# não recebe o foco, não aparece na barra de tarefas, os cliques passam através dele
# (vão para o jogo) e aceita transparência
ESTILO_DO_AVISO = 0x08000000 | 0x00000080 | 0x00000020 | 0x00080000
HWND_TOPMOST = -1
SWP_SEM_MEXER = 0x0001 | 0x0002 | 0x0010  # NOSIZE | NOMOVE | NOACTIVATE


class AvisoNaTela:
    """Um aviso grande no alto da janela do jogo, por cima de tudo (o /sts vai abrir).

    A janela é criada uma vez só, ao abrir o painel, e depois só fica transparente ou
    não: mostrar uma janela nova poderia tirar o foco do jogo. Ela não recebe o foco nem
    os cliques, que passam para o jogo.
    """

    FUNDO, TEXTO, DETALHE, BORDA = "#1f2329", "#ffffff", "#c9d1d9", "#f0b429"

    def __init__(self, raiz):
        self.janela = janela = tk.Toplevel(raiz)
        janela.withdraw()
        # outro título: o painel é achado pelo título "carsex" (o outro painel aberto, o
        # religar sem clicar)
        janela.title("carsex aviso")
        janela.overrideredirect(True)
        janela.configure(background=self.BORDA)
        corpo = tk.Frame(janela, background=self.FUNDO, padx=26, pady=12)
        corpo.pack(padx=3, pady=3)
        self.titulo = tk.Label(corpo, font=("Segoe UI", 20, "bold"), foreground=self.TEXTO,
                               background=self.FUNDO)
        self.titulo.pack()
        self.detalhe = tk.Label(corpo, font=("Segoe UI", 11), foreground=self.DETALHE,
                                background=self.FUNDO)
        self.detalhe.pack()
        self.visivel = None
        self.texto = None
        self.onde = None  # onde a janela está (x, y)
        janela.attributes("-alpha", 0.0)
        janela.attributes("-topmost", True)
        janela.geometry("+0+0")
        janela.deiconify()
        janela.update_idletasks()
        self._estilo()

    def _hwnd(self):
        return int(self.janela.wm_frame(), 16)

    def _estilo(self):
        hwnd = self._hwnd()
        atual = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        if atual & ESTILO_DO_AVISO != ESTILO_DO_AVISO:
            user32.SetWindowLongW(hwnd, GWL_EXSTYLE, atual | ESTILO_DO_AVISO)

    def mostrar(self, titulo, detalhe, janela_do_jogo):
        """Mostra o aviso no alto, no meio da janela do jogo (`janela_do_jogo`: o hwnd)."""
        if (titulo, detalhe) != self.texto:
            self.texto = (titulo, detalhe)
            self.titulo.configure(text=titulo)
            self.detalhe.configure(text=detalhe)
            self.janela.update_idletasks()
        area = wintypes.RECT()
        if not janela_do_jogo or not user32.GetWindowRect(janela_do_jogo, ctypes.byref(area)):
            self.esconder()
            return
        largura = self.janela.winfo_reqwidth()
        x = (area.left + area.right) // 2 - largura // 2
        y = area.top + max(40, (area.bottom - area.top) // 9)
        # só mexe na janela se algo mudou: cada vez que uma janela se mexe por cima do
        # jogo em foco, o Windows manda ao jogo a posição do seu mouse de verdade, e o
        # cursor do jogo sai de onde o bot o pôs
        if (x, y) != self.onde:
            self.onde = (x, y)
            self.janela.geometry(f"+{x}+{y}")
        if self.visivel is not True:
            self.janela.attributes("-alpha", 0.94)
            self.visivel = True
            self._estilo()
            user32.SetWindowPos(self._hwnd(), HWND_TOPMOST, 0, 0, 0, 0, SWP_SEM_MEXER)

    def esconder(self):
        if self.visivel is not False:
            self.janela.attributes("-alpha", 0.0)
            self.visivel = False


# ----- versão nova no GitHub -----

ULTIMA_VERSAO = "https://api.github.com/repos/SamuelcCouto/botmine/releases/latest"
PAGINA_DAS_VERSOES = "https://github.com/SamuelcCouto/botmine/releases/latest"


def _numeros(versao):
    """"v5.1" -> (5, 1): para comparar versões."""
    return tuple(int(n) for n in re.findall(r"\d+", versao or ""))


BAIXAR_EXE = "https://github.com/SamuelcCouto/botmine/releases/download/{tag}/carsex.exe"
NOVO = "carsex_novo.exe"  # o exe novo baixado, ao lado do antigo, até trocar de lugar


def baixar(tag, destino, progresso=lambda baixado, total: None):
    """Baixa o carsex.exe da versão `tag` para `destino`. True se veio inteiro (do tamanho
    anunciado e com cara de programa do Windows); senão apaga o que veio e dá False."""
    destino = Path(destino)
    pedido = urllib.request.Request(BAIXAR_EXE.format(tag=tag),
                                    headers={"User-Agent": "carsex"})
    try:
        with urllib.request.urlopen(pedido, timeout=30) as resposta, \
                destino.open("wb") as arquivo:
            total = int(resposta.headers.get("Content-Length") or 0)
            baixado = 0
            while True:
                pedaco = resposta.read(256 * 1024)
                if not pedaco:
                    break
                arquivo.write(pedaco)
                baixado += len(pedaco)
                progresso(baixado, total)
    except (OSError, ValueError):
        destino.unlink(missing_ok=True)
        return False
    with destino.open("rb") as arquivo:
        cabeca = arquivo.read(2)
    if cabeca != b"MZ" or (total and baixado != total) or baixado < 1_000_000:
        destino.unlink(missing_ok=True)
        return False
    return True


def trocar_pelo_novo(novo, ligar):
    """Começa a troca: abre o exe novo com --instalar, que espera este fechar, se copia
    por cima do carsex.exe e o abre de novo (ligado, se `ligar`). Quem chama fecha o
    painel logo depois."""
    argumentos = [str(novo), "--instalar", str(os.getpid()), str(Path(sys.executable))]
    if ligar:
        argumentos.append("--ligar")
    subprocess.Popen(argumentos, close_fds=True, cwd=str(Path(novo).parent))


def instalar(pid, alvo, ligar):
    """O exe novo, aberto com --instalar: espera o antigo (`pid`) fechar, copia-se por
    cima dele (`alvo`) e abre o carsex.exe atualizado. O carsex_novo.exe que sobra o exe
    atualizado apaga ao abrir (apagar_o_novo)."""
    processo = kernel32.OpenProcess(0x00100000, False, int(pid))  # SYNCHRONIZE
    if processo:
        kernel32.WaitForSingleObject(processo, 90_000)
        kernel32.CloseHandle(processo)
    for _ in range(40):  # o Windows (ou o antivírus) pode segurar o arquivo um instante
        try:
            shutil.copyfile(sys.executable, alvo)
            break
        except OSError:
            time.sleep(0.5)
    else:
        return False
    subprocess.Popen([alvo] + (["--ligar"] if ligar else []), close_fds=True,
                     cwd=str(Path(alvo).parent))
    return True


def apagar_o_novo(pasta):
    """Ao abrir, apaga o carsex_novo.exe que sobrou de uma atualização (se não for ele
    que está rodando)."""
    novo = Path(pasta) / NOVO
    if not novo.exists() or Path(sys.executable).resolve() == novo.resolve():
        return

    def apagar():
        for _ in range(20):
            try:
                novo.unlink()
                return
            except OSError:
                time.sleep(1)

    threading.Thread(target=apagar, name="apagar o novo", daemon=True).start()


# ----- abrir com o Windows -----

RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
NOME_NO_RUN = "carsex"


def comando_de_abrir():
    """Como o Windows abre o carsex ao entrar: o painel perto do relógio, sem ligar o
    bot e sem tirar o foco (--minimizado)."""
    if lugares.EXE:
        return f'"{sys.executable}" --minimizado'
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    return f'"{pythonw}" "{lugares.DADOS / "carsex.pyw"}" --minimizado'


def abre_com_windows():
    """O comando que o Windows usa para abrir o carsex ao entrar, ou None."""
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN) as chave:
            return winreg.QueryValueEx(chave, NOME_NO_RUN)[0]
    except OSError:
        return None


def abrir_com_windows(ligado):
    """Liga ou desliga o carsex abrindo com o Windows (só para este usuário). True se
    deu certo."""
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN, 0, winreg.KEY_SET_VALUE) as chave:
            if ligado:
                winreg.SetValueEx(chave, NOME_NO_RUN, 0, winreg.REG_SZ, comando_de_abrir())
            else:
                try:
                    winreg.DeleteValue(chave, NOME_NO_RUN)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False


def versao_nova():
    """(versão, página) da release mais nova do GitHub, se for mais nova que esta; senão
    (ou sem internet), None. Só lê a página pública do bot; não manda nada seu."""
    pedido = urllib.request.Request(ULTIMA_VERSAO, headers={
        "User-Agent": "carsex", "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(pedido, timeout=15) as resposta:
            dados = json.load(resposta)
    except (OSError, ValueError):
        return None
    tag = dados.get("tag_name") or ""
    if _numeros(tag) > _numeros(lugares.VERSAO):
        return tag, dados.get("html_url") or PAGINA_DAS_VERSOES
    return None
