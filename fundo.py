"""Comanda o Minecraft em segundo plano, por mensagens de janela.

Nada passa pelo seu mouse e teclado e o foco não muda: o jogo pode ficar no
segundo monitor ou atrás de outras janelas (só não pode ser minimizado).
Exige "pausar ao perder o foco" desligado (F3+P no jogo).

Cada tecla, clique e imagem vai para a caixa-preta (gravador.py).

Com você no Minecraft, o bot espera (EM_USO). A exceção é o "/sts enquanto você joga"
do painel: dentro de `mesmo_com_voce()`, ele age com o jogo em foco (o coletor.py só
entra ali numa pausa sua, sem menu nem chat aberto).
"""

import contextlib
import ctypes
import re
import sys
import time
from ctypes import wintypes
from pathlib import Path

import captura
import gravador
import tela
import visao

user32 = ctypes.windll.user32
user32.PostMessageW.restype = wintypes.BOOL
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]

WM_KEYDOWN, WM_KEYUP, WM_CHAR = 0x0100, 0x0101, 0x0102
WM_MOUSEMOVE = 0x0200
WM_LBUTTONDOWN, WM_LBUTTONUP = 0x0201, 0x0202
WM_RBUTTONDOWN, WM_RBUTTONUP = 0x0204, 0x0205
MK_LBUTTON, MK_RBUTTON = 0x0001, 0x0002

# tecla: (código virtual, código de varredura)
TECLAS = {
    "t": (0x54, 0x14), "a": (0x41, 0x1E), "d": (0x44, 0x20), "1": (0x31, 0x02),
    "esc": (0x1B, 0x01), "enter": (0x0D, 0x1C), "shift": (0x10, 0x2A),
}


class Indisponivel(Exception):
    """O bot não pode agir agora (jogo fechado, minimizado ou em uso por você)."""


class Desligado(Exception):
    """Pediram para desligar o bot (botão Desligar do painel)."""


class Parada(Exception):
    """O bot precisa parar; o texto diz por quê (uma tela fora do jogo, por exemplo)."""


kernel32 = ctypes.windll.kernel32
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD,
                                                wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
user32.OpenInputDesktop.restype = wintypes.HANDLE
user32.OpenInputDesktop.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
user32.CloseDesktop.argtypes = [wintypes.HANDLE]
user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
user32.WindowFromPoint.restype = wintypes.HWND
user32.WindowFromPoint.argtypes = [wintypes.POINT]
user32.GetAncestor.restype = wintypes.HWND
user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
GA_ROOT = 2
kernel32.GetTickCount.restype = wintypes.DWORD
ntdll = ctypes.windll.ntdll
ntdll.NtQueryInformationProcess.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p,
                                            wintypes.ULONG, ctypes.POINTER(wintypes.ULONG)]
SO_CONSULTA = 0x1000  # PROCESS_QUERY_LIMITED_INFORMATION: só ler o nome e a linha de comando
_pastas = {}  # processo do jogo -> pasta dele (lida uma vez)


def _processo(hwnd):
    """O número do processo da janela."""
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def _programa(pid):
    """O nome do programa do processo ("javaw.exe", por exemplo), ou ""."""
    processo = kernel32.OpenProcess(SO_CONSULTA, False, pid)
    if not processo:
        return ""
    try:
        nome, tamanho = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
        if not kernel32.QueryFullProcessImageNameW(processo, 0, nome, ctypes.byref(tamanho)):
            return ""
        return nome.value.rsplit("\\", 1)[-1].lower()
    finally:
        kernel32.CloseHandle(processo)


def _linha_de_comando(pid):
    """Como o launcher abriu o jogo (o texto da linha de comando), ou ""."""
    processo = kernel32.OpenProcess(SO_CONSULTA, False, pid)
    if not processo:
        return ""
    try:
        tamanho = wintypes.ULONG()
        ntdll.NtQueryInformationProcess(processo, 60, None, 0, ctypes.byref(tamanho))
        if not tamanho.value:
            return ""
        dados = ctypes.create_string_buffer(tamanho.value)
        if ntdll.NtQueryInformationProcess(processo, 60, dados, tamanho, ctypes.byref(tamanho)):
            return ""

        class Texto(ctypes.Structure):  # UNICODE_STRING
            _fields_ = [("Length", wintypes.USHORT), ("MaximumLength", wintypes.USHORT),
                        ("Buffer", ctypes.c_void_p)]
        texto = Texto.from_buffer(dados)
        return ctypes.wstring_at(texto.Buffer, texto.Length // 2) if texto.Buffer else ""
    finally:
        kernel32.CloseHandle(processo)


def pasta_do_jogo(pid):
    """A pasta do jogo (onde fica o options.txt), lida da linha de comando, ou None."""
    if pid not in _pastas:
        achado = re.search(r'--gameDir\s+(?:"([^"]+)"|(\S+))', _linha_de_comando(pid))
        _pastas[pid] = Path(achado.group(1) or achado.group(2)) if achado else None
    return _pastas[pid]


def _janelas():
    """As janelas do jogo, da melhor para a pior: (título, hwnd, processo).

    Toda janela do Minecraft é do tipo "GLFW30". O título muda com o launcher:
    "Minecraft..." vem primeiro, depois as do Java, depois qualquer outra desse tipo.
    """
    achadas = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cada(hwnd, _):
        classe = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(hwnd, classe, 64)
        if classe.value == "GLFW30" and user32.IsWindowVisible(hwnd):
            titulo = ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW(hwnd, titulo, 256)
            pid = _processo(hwnd)
            if titulo.value.startswith("Minecraft"):
                ordem = 0
            elif _programa(pid) in ("javaw.exe", "java.exe"):
                ordem = 1
            else:
                ordem = 2  # um launcher com Java próprio, de outro nome
            achadas.append((ordem, len(achadas), titulo.value, hwnd, pid))
        return True

    user32.EnumWindows(cada, 0)
    return [(titulo, hwnd, pid) for _, _, titulo, hwnd, pid in sorted(achadas)]


def descricao_do_jogo():
    """O jogo que o bot achou (título, programa e pasta do perfil), para o registro."""
    janelas = _janelas()
    if not janelas:
        return "não achei a janela do Minecraft"
    titulo, _, pid = janelas[0]
    pasta = pasta_do_jogo(pid)
    return (f"{titulo!r} ({_programa(pid) or 'programa desconhecido'}"
            + (f", perfil {pasta.name!r})" if pasta else ")"))


def _janela():
    janelas = _janelas()
    if not janelas:
        return None
    _, hwnd, pid = janelas[0]
    # o options.txt do jogo aberto, qualquer que seja o launcher (só leitura)
    tela.pasta_do_jogo = pasta_do_jogo(pid)
    return hwnd


EM_USO = "você está usando o Minecraft"
SEU_MOUSE = "o seu mouse está mexendo em cima do Minecraft"
VAZIA = ("a imagem do jogo está vindo vazia (tela bloqueada, protetor de tela ou monitor "
         "desligado?)")
_vazia_ate = 0.0  # até quando esperar antes de copiar a imagem de novo
# uma tela que o Esc não fecha pode ser o jogo carregando (o "Loading terrain..." de um
# teleporte ou do servidor reiniciando): espera e tenta de novo, e só desiste depois de
# 5 min sem conseguir
TELA_PRESA = ("uma tela não fecha (um menu, ou o jogo carregando): tento de novo em "
              "instantes")
ESPERA_TELA_PRESA = 15
PACIENCIA = 5 * 60
_presa_desde = None  # desde quando nenhuma tentativa dá certo (None: deu na última)
_presa_ate = 0.0     # até quando esperar antes de tentar de novo
_com_voce = False    # dentro de mesmo_com_voce(): age com você no jogo
# reconhece um menu que o bot abre (o /sts, o PC): com você no jogo, o bot só fecha esses
# (o coletor.py preenche; aqui não dá para importar o vendedor.py nem o pc.py)
menu_do_bot = None


def com_voce():
    """True dentro de mesmo_com_voce(): o bot agindo com você no jogo."""
    return _com_voce


@contextlib.contextmanager
def mesmo_com_voce():
    """Deixa o bot agir com o Minecraft em foco (você jogando), só dentro do `with`: o
    /sts enquanto você joga."""
    global _com_voce
    _com_voce = True
    try:
        yield
    finally:
        _com_voce = False


def em_uso():
    """True se o Minecraft é a janela em foco (você está jogando)."""
    hwnd = _janela()
    return bool(hwnd) and user32.GetForegroundWindow() == hwnd


def parado_ha():
    """Há quantos segundos você não mexe no teclado nem no mouse (de verdade). Só lê.
    As mensagens do bot para o jogo não contam. Com um botão do mouse apertado (você
    quebrando um bloco, por exemplo), 0."""
    if any(user32.GetAsyncKeyState(botao) & 0x8000 for botao in (1, 2, 4)):
        return 0.0
    entrada = _UltimaEntrada(ctypes.sizeof(_UltimaEntrada), 0)
    if not user32.GetLastInputInfo(ctypes.byref(entrada)):
        return 0.0
    return ((kernel32.GetTickCount() - entrada.dwTime) & 0xFFFFFFFF) / 1000


def motivo_para_esperar():
    """Por que o bot não pode agir agora, ou None se pode."""
    global _vazia_ate
    hwnd = _janela()
    if not hwnd:
        return "o Minecraft não está aberto"
    if user32.IsIconic(hwnd):
        # em tela cheia (F11), o jogo se minimiza quando você troca de janela
        return ("o Minecraft está minimizado (em tela cheia, F11, ele se minimiza quando "
                "você troca de janela: use a janela maximizada)")
    if user32.GetForegroundWindow() == hwnd and not _com_voce:
        return EM_USO
    if time.time() < _presa_ate:
        return TELA_PRESA
    if _vazia_ate:
        # a imagem veio vazia há pouco: confere de novo a cada 15 s, sem agir
        if time.time() < _vazia_ate:
            return VAZIA
        imagem = captura.capturar(hwnd)
        if imagem is None or visao.imagem_vazia(imagem):
            _vazia_ate = time.time() + 15
            return VAZIA
        _vazia_ate = 0.0
    return None


# fechar a pausa não adianta: ela volta sozinha (o F3+P foi apertado de novo e ligou a
# pausa; o options.txt guarda o F3+P, e apertar a cada abertura do jogo o inverte)
PAUSA_VOLTA = ("o jogo volta sozinho para o menu de pausa: a pausa ao perder o foco está "
               "ligada. Aperte F3+P no jogo uma vez, até o chat mostrar "
               "\"Pause on lost focus: disabled\", e ligue de novo")
MENU_PRESO = "um menu não fecha (as imagens estão na gravação)"
FORA_DO_JOGO = {
    "desconectado": "o jogo foi desconectado do servidor (tela \"Back to Server List\")",
    "morte": "o personagem morreu (tela \"Respawn\")",
    "inicio": "o jogo saiu do servidor (tela inicial ou lista de servidores)",
}


class _UltimaEntrada(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


def estado_do_windows():
    """O que o Windows está fazendo (para a gravação): quem está em foco, há quanto
    tempo ninguém mexe no PC e se a tela está bloqueada. Só leitura."""
    entrada = _UltimaEntrada(ctypes.sizeof(_UltimaEntrada), 0)
    ocioso = "?"
    if user32.GetLastInputInfo(ctypes.byref(entrada)):
        ocioso = f"{((kernel32.GetTickCount() - entrada.dwTime) & 0xFFFFFFFF) / 1000:.0f} s"
    em_foco = user32.GetForegroundWindow()
    if not em_foco:
        quem = "nenhuma janela"
    elif em_foco == _janela():
        quem = "o Minecraft"
    else:
        quem = _programa(_processo(em_foco)) or "?"
    # com o Windows bloqueado, a área de trabalho que recebe o teclado é outra
    entrada_atual = user32.OpenInputDesktop(0, False, 0x0100)  # DESKTOP_SWITCHDESKTOP
    if entrada_atual:
        user32.CloseDesktop(entrada_atual)
    return (f"em foco: {quem}; ninguém mexe no PC há {ocioso}; tela bloqueada: "
            f"{'não' if entrada_atual else 'sim'}")


def foto():
    """Imagem do jogo para a foto de cada minuto (None enquanto você joga)."""
    hwnd = _janela()
    if not hwnd or user32.GetForegroundWindow() == hwnd or user32.IsIconic(hwnd):
        return None
    return captura.capturar(hwnd)


def olhar():
    """Imagem do jogo, só para olhar, mesmo com você jogando (None sem a janela). Não
    grava nada: o bot a usa a cada meio segundo para perceber uma venda sua no /sts."""
    hwnd = _janela()
    if not hwnd or user32.IsIconic(hwnd):
        return None
    return captura.capturar(hwnd)


def pausa_ao_perder_foco():
    """True se o jogo ainda pausa quando você usa outra janela (só lê as opções)."""
    return tela.opcoes(agora=True).get("pauseOnLostFocus") == "true"


def tamanho():
    """(largura, altura) da área do jogo, em pixels reais."""
    area = wintypes.RECT()
    captura.em_pixels_reais(user32.GetClientRect, _janela(), ctypes.byref(area))
    return area.right, area.bottom


def ver():
    """Imagem atual da área do jogo."""
    global _vazia_ate
    motivo = motivo_para_esperar()
    if motivo:
        raise Indisponivel(motivo)
    imagem = captura.capturar(_janela())
    if imagem is None:
        raise Indisponivel("não consegui copiar a imagem do jogo")
    numero = gravador.quadro(imagem)
    if visao.imagem_vazia(imagem):
        _vazia_ate = time.time() + 15
        gravador.evento(f"imagem {numero} vazia: {estado_do_windows()}")
        raise Indisponivel(VAZIA)
    return imagem


def _postar(mensagem, wparam, lparam):
    hwnd = _janela()
    if not hwnd or not user32.PostMessageW(hwnd, mensagem, wparam, lparam):
        raise Indisponivel("o Minecraft não está aberto")


def _lparam_tecla(varredura, soltando):
    valor = 1 | (varredura << 16)
    if soltando:
        valor |= (1 << 30) | (1 << 31)
    return valor


_apertadas = set()  # as teclas que o bot apertou no jogo e ainda não soltou


def apertar(nome):
    gravador.evento(f"aperta {nome}")
    vk, varredura = TECLAS[nome]
    _postar(WM_KEYDOWN, vk, _lparam_tecla(varredura, False))
    _apertadas.add(nome)


def soltar(nome):
    gravador.evento(f"solta {nome}", rotulo=False)
    vk, varredura = TECLAS[nome]
    _apertadas.discard(nome)
    _postar(WM_KEYUP, vk, _lparam_tecla(varredura, True))


def soltar_tudo(todas=False):
    """Solta as teclas que o bot deixou apertadas no jogo.

    As suas ele não toca: soltar uma tecla que você está segurando atrapalharia o seu
    jogo. Com todas=True (ao ligar), solta Shift, A e D, caso uma execução anterior
    tenha caído com alguma delas apertada.
    """
    for nome in (("shift", "a", "d") if todas else sorted(_apertadas)):
        try:
            soltar(nome)
        except Indisponivel:
            pass


def tecla(nome, segundos=0.05):
    apertar(nome)
    time.sleep(segundos)
    soltar(nome)


def escrever(texto):
    """Digita texto num campo do jogo (o chat, por exemplo)."""
    gravador.evento(f"escreve {texto!r}")
    for letra in texto:
        _postar(WM_CHAR, ord(letra), 1)
        time.sleep(0.03)


def _ponto(x, y):
    return (int(y) << 16) | (int(x) & 0xFFFF)


def mover(x, y):
    """Põe o cursor do jogo em (x, y) da área do jogo, sem mexer no seu mouse."""
    gravador.evento(f"cursor em ({x}, {y})")
    _postar(WM_MOUSEMOVE, 0, _ponto(x, y))


def seu_mouse():
    """Onde está o seu mouse (o de verdade) e se ele está em cima do Minecraft. Só lê.

    Passando por cima da janela do jogo, mesmo sem clicar nela, o seu mouse leva o
    cursor do jogo junto: num menu (o /sts, o /pc), a dica e o clique iriam para onde
    ele está. Devolve (x, y, em_cima_do_jogo).
    """
    ponto = wintypes.POINT()
    if not user32.GetCursorPos(ctypes.byref(ponto)):
        return (None, None, False)  # tela bloqueada, por exemplo
    hwnd = user32.WindowFromPoint(ponto)
    jogo = _janela()
    em_cima = bool(hwnd and jogo and user32.GetAncestor(hwnd, GA_ROOT) == jogo)
    return (ponto.x, ponto.y, em_cima)


def mouse_passou(antes, depois):
    """True se, entre duas leituras de seu_mouse(), o seu mouse mexeu em cima do jogo.

    Parado, mesmo em cima do jogo, ele não move o cursor do jogo.
    """
    return antes[:2] != depois[:2] and (antes[2] or depois[2])


def esperar_seu_mouse(limite=10):
    """Espera o seu mouse parar ou sair de cima do jogo (Indisponivel depois de `limite` s)."""
    antes = seu_mouse()
    fim = time.time() + limite
    avisado = False
    while True:
        time.sleep(0.1)
        agora = seu_mouse()
        if not mouse_passou(antes, agora):
            if avisado:
                gravador.evento("seu mouse parou ou saiu de cima do jogo", rotulo=False)
            return
        if not avisado:
            gravador.evento(f"seu mouse mexendo em cima do jogo ({agora[0]}, {agora[1]}): "
                            "espero para clicar", rotulo=False)
            avisado = True
        if time.time() >= fim:
            raise Indisponivel(SEU_MOUSE)
        antes = agora


def clicar_esquerdo(x, y):
    gravador.evento(f"clique esquerdo em ({x}, {y})")
    mover(x, y)
    time.sleep(0.15)
    esperar_seu_mouse()
    # o cursor de novo, colado ao clique: se o seu mouse passou pelo jogo nesse
    # meio-tempo, o clique ainda sai em (x, y)
    _postar(WM_MOUSEMOVE, 0, _ponto(x, y))
    _postar(WM_LBUTTONDOWN, MK_LBUTTON, _ponto(x, y))
    time.sleep(0.08)
    _postar(WM_MOUSEMOVE, 0, _ponto(x, y))
    _postar(WM_LBUTTONUP, 0, _ponto(x, y))


def clicar_direito():
    """Botão direito onde a mira está (no mundo, a posição do cursor não importa)."""
    gravador.evento("clique direito")
    _postar(WM_RBUTTONDOWN, MK_RBUTTON, 0)
    time.sleep(0.08)
    _postar(WM_RBUTTONUP, 0, 0)


def limpar_tela():
    """Fecha qualquer menu aberto (chat, pasture, /sts, pausa). True se conseguiu.

    Se uma tela não fecha, levanta Indisponivel (TELA_PRESA) para o bot tentar de novo
    daqui a pouco: pode ser o jogo carregando. Devolve False depois de 5 min assim.
    """
    global _presa_desde, _presa_ate
    if _fechar_menus():
        _presa_desde = None
        return True
    agora = time.time()
    # muito tempo depois da última tentativa (você jogou nesse meio-tempo, por exemplo),
    # os 5 min recomeçam
    if _presa_desde is None or agora - _presa_ate > 60:
        _presa_desde = agora
    if agora - _presa_desde >= PACIENCIA:
        return False
    _presa_ate = agora + ESPERA_TELA_PRESA
    raise Indisponivel(TELA_PRESA)


def _fechar_menus():
    """Aperta Esc até ver que só o jogo está na tela. True se conseguiu.

    Sem a mira à vista não dá para saber se há um menu aberto: ela some num fundo
    da cor dela invertida (pedra cinza, por exemplo). Então o bot aperta Esc e olha.
    Se o Esc abriu o menu de pausa, não havia menu nenhum, e outro Esc fecha a pausa.
    Telas fora do jogo (desconectado, morte, tela inicial) param o bot (Parada).
    """
    pausas = 0
    for tentativa in range(1, 7):
        imagem = ver()
        qual = visao.qual_tela(imagem)
        if qual == "pausa" and _com_voce:
            # com você no jogo, o bot não abre a pausa: ela é sua
            raise Indisponivel("o menu de pausa está aberto")
        if qual == "pausa":
            pausas += 1
            if pausas > 2:
                raise Parada(PAUSA_VOLTA)
            gravador.evento(f"limpar tela ({tentativa}): menu de pausa aberto; Esc fecha")
            tecla("esc")
            time.sleep(0.8)
            if visao.qual_tela(ver()) != "pausa":
                time.sleep(0.7)  # com a pausa ao perder o foco ligada, ela já teria voltado
                if visao.qual_tela(ver()) != "pausa":
                    gravador.evento("limpar tela: pausa fechada, só o jogo na tela")
                    return True
            gravador.evento("limpar tela: a pausa continua (ou voltou)")
            continue
        if qual:
            gravador.evento(f"limpar tela: tela fora do jogo: {qual}")
            raise Parada(FORA_DO_JOGO[qual])
        erro, contraste = visao.medir_mira(imagem)
        if visao.mira_visivel(imagem):
            gravador.evento(f"limpar tela ({tentativa}): mira vista "
                            f"(erro {erro:.0f}, contraste {contraste:.0f})", rotulo=False)
            return True
        if _com_voce and not (menu_do_bot and menu_do_bot(imagem)):
            # com você no jogo, o Esc abriria a sua pausa ou fecharia um menu seu: o bot
            # só fecha o /sts e o PC, que ele mesmo abre
            gravador.evento(f"limpar tela ({tentativa}): sem mira, mas nenhum menu do bot "
                            "aberto: com você no jogo, não aperto Esc")
            return True
        gravador.evento(f"limpar tela ({tentativa}): sem mira (erro {erro:.0f}, contraste "
                        f"{contraste:.0f}) e sem pausa: Esc para ver o que acontece")
        tecla("esc")
        time.sleep(0.8)
    gravador.evento("limpar tela: desisti depois de 6 tentativas")
    return False


if __name__ == "__main__":
    # diagnóstico: "py fundo.py" mostra o jogo que o bot acha e de onde lê as opções
    janelas = _janelas()
    if not janelas:
        print("Não achei a janela do Minecraft. Abra o jogo (não minimizado) e rode de novo.")
        sys.exit(1)
    for titulo, hwnd, pid in janelas:
        print(f"janela: {titulo!r} (programa {_programa(pid)})")
    _janela()
    print("pasta do jogo:", tela.pasta_do_jogo or "não achei na linha de comando")
    print("opções lidas de:", tela.arquivo_opcoes() or "nenhum options.txt (vale o padrão)")
    print("área do jogo:", tamanho(), "| problema:", tela.medidas(*tamanho()).problema() or "nenhum")
