"""Copia a imagem da janela do Minecraft mesmo com ela atrás de outras janelas.

Usa PrintWindow com PW_RENDERFULLCONTENT. Não funciona com a janela minimizada.
"""

import ctypes
from ctypes import wintypes

from PIL import Image

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32

for nome, retorno, args in [
    ("GetDC", wintypes.HDC, [wintypes.HWND]),
    ("ReleaseDC", ctypes.c_int, [wintypes.HWND, wintypes.HDC]),
    ("PrintWindow", wintypes.BOOL, [wintypes.HWND, wintypes.HDC, wintypes.UINT]),
    ("GetClientRect", wintypes.BOOL, [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]),
]:
    funcao = getattr(user32, nome)
    funcao.restype, funcao.argtypes = retorno, args
for nome, retorno, args in [
    ("CreateCompatibleDC", wintypes.HDC, [wintypes.HDC]),
    ("CreateCompatibleBitmap", wintypes.HBITMAP, [wintypes.HDC, ctypes.c_int, ctypes.c_int]),
    ("SelectObject", wintypes.HGDIOBJ, [wintypes.HDC, wintypes.HGDIOBJ]),
    ("DeleteObject", wintypes.BOOL, [wintypes.HGDIOBJ]),
    ("DeleteDC", wintypes.BOOL, [wintypes.HDC]),
    ("GetDIBits", ctypes.c_int, [wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT,
                                 ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT]),
]:
    funcao = getattr(gdi32, nome)
    funcao.restype, funcao.argtypes = retorno, args


# O Minecraft desenha em pixels reais. Num monitor com escala do Windows diferente
# da do monitor principal, o Windows mostraria a janela com outro tamanho ao bot:
# durante as medidas, o bot pede a janela em pixels reais.
_POR_MONITOR = ctypes.c_void_p(-4)  # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
try:
    _contexto = user32.SetThreadDpiAwarenessContext
    _contexto.restype, _contexto.argtypes = ctypes.c_void_p, [ctypes.c_void_p]
except AttributeError:  # Windows antigo: vale o SetProcessDPIAware do painel
    _contexto = None


def em_pixels_reais(funcao, *args):
    """funcao(*args), vendo as janelas em pixels reais (só nesta chamada)."""
    if _contexto is None:
        return funcao(*args)
    antes = _contexto(_POR_MONITOR)
    try:
        return funcao(*args)
    finally:
        if antes:
            _contexto(antes)


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG),
                ("biHeight", wintypes.LONG), ("biPlanes", wintypes.WORD),
                ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD)]


def capturar(janela):
    """Imagem (PIL) da área do jogo, ou None se não deu."""
    return em_pixels_reais(_capturar, janela)


def _capturar(janela):
    area = wintypes.RECT()
    user32.GetClientRect(janela, ctypes.byref(area))
    largura, altura = area.right, area.bottom
    if largura <= 0 or altura <= 0:
        return None
    tela = user32.GetDC(janela)
    memoria = gdi32.CreateCompatibleDC(tela)
    imagem = gdi32.CreateCompatibleBitmap(tela, largura, altura)
    antigo = gdi32.SelectObject(memoria, imagem)
    try:
        # 1 = só a área do jogo, 2 = pede o conteúdo já desenhado pela placa de vídeo
        if not user32.PrintWindow(janela, memoria, 3):
            return None
        cabecalho = BITMAPINFOHEADER(biSize=ctypes.sizeof(BITMAPINFOHEADER), biWidth=largura,
                                     biHeight=-altura, biPlanes=1, biBitCount=32)
        dados = ctypes.create_string_buffer(largura * altura * 4)
        if not gdi32.GetDIBits(memoria, imagem, 0, altura, dados, ctypes.byref(cabecalho), 0):
            return None
        return Image.frombuffer("RGB", (largura, altura), dados, "raw", "BGRX", 0, 1)
    finally:
        gdi32.SelectObject(memoria, antigo)
        gdi32.DeleteObject(imagem)
        gdi32.DeleteDC(memoria)
        user32.ReleaseDC(janela, tela)
