"""Testes do que fica fora do painel (bandeja.py), sem a internet e sem o ícone de verdade.

1. A versão nova: a comparação das versões ("v5.10" é mais nova que "v5.9").
2. O "Atualizar agora": baixa o exe (de um servidor de mentira, nesta máquina), recusa o
   que veio pela metade ou não é um programa, e troca o exe: espera o antigo fechar,
   copia o novo por cima e o abre (ligado, se estava). O carsex_novo.exe que sobra é
   apagado ao abrir.
3. O aviso na tela não se mexe enquanto nada muda: cada vez que uma janela se mexe por
   cima do jogo em foco, o Windows devolve ao jogo a posição do mouse de verdade, e a
   dica do /sts sumia (o primeiro teste de vender jogando, em 20/12/2026).

Rode na pasta do bot: python testes\\teste_bandeja.py
"""

import http.server
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

PASTA = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PASTA))

import bandeja  # noqa: E402
import lugares  # noqa: E402

falhas = []


def confere(condicao, texto):
    print(("  ok    " if condicao else "  FALHA ") + texto)
    if not condicao:
        falhas.append(texto)


# ----- 1. as versões -----

print("1. as versões")
confere(bandeja._numeros("v5.10") > bandeja._numeros("v5.9") > bandeja._numeros("v5")
        and bandeja._numeros("v5.2") > bandeja._numeros("v5.1"),
        "v5.10 > v5.9 > v5, e v5.2 > v5.1")
confere(bandeja._numeros(lugares.VERSAO) >= (5, 2), f"esta versão: {lugares.VERSAO}")

# ----- 2. o "Atualizar agora" -----

print("2. o Atualizar agora")
pasta = Path(tempfile.mkdtemp(prefix="carsex_teste_"))
EXE_BOM = b"MZ" + b"\0" * 2_000_000
ARQUIVOS = {"/v9.9/carsex.exe": EXE_BOM, "/v9.8/carsex.exe": b"<html>nada</html>" * 70_000}


class Servidor(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        corpo = ARQUIVOS.get(self.path.replace("/download", ""))
        if corpo is None:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def log_message(self, *args):
        pass


servidor = http.server.HTTPServer(("127.0.0.1", 0), Servidor)
threading.Thread(target=servidor.serve_forever, daemon=True).start()
copia_url = bandeja.BAIXAR_EXE
bandeja.BAIXAR_EXE = f"http://127.0.0.1:{servidor.server_port}/download/{{tag}}/carsex.exe"
try:
    novo = pasta / bandeja.NOVO
    passos = []
    certo = bandeja.baixar("v9.9", novo, lambda b, t: passos.append((b, t)))
    confere(certo and novo.read_bytes() == EXE_BOM and passos[-1] == (len(EXE_BOM),) * 2,
            f"baixa o exe inteiro, contando o quanto veio ({len(passos)} pedaços)")
    estranho = pasta / "estranho.exe"
    confere(not bandeja.baixar("v9.8", estranho) and not estranho.exists(),
            "recusa e apaga o que não é um programa do Windows")
    confere(not bandeja.baixar("v0.0", pasta / "nada.exe")
            and not (pasta / "nada.exe").exists(), "sem a versão no servidor: nada")
finally:
    bandeja.BAIXAR_EXE = copia_url
    servidor.shutdown()

# a troca: o exe novo espera o antigo fechar, se copia por cima e abre o atualizado
abertos = []
copia_popen = subprocess.Popen
antigo = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(1.5)"])
alvo = pasta / "carsex.exe"
alvo.write_bytes(b"MZ antigo")
subprocess.Popen = lambda argumentos, **k: abertos.append(argumentos)
try:
    inicio = time.time()
    certo = bandeja.instalar(antigo.pid, str(alvo), ligar=True)
    esperou = time.time() - inicio
    bandeja.trocar_pelo_novo(novo, ligar=False)
finally:
    subprocess.Popen = copia_popen
confere(certo and esperou >= 1.0 and alvo.read_bytes() == Path(sys.executable).read_bytes()
        and abertos[0] == [str(alvo), "--ligar"],
        f"--instalar: esperou o antigo fechar ({esperou:.1f} s), copiou o novo por cima e "
        f"o abriu ligado ({abertos[0]})")
confere(abertos[1][:2] == [str(novo), "--instalar"] and "--ligar" not in abertos[1],
        f"o painel abre o exe novo com --instalar, o pid e o exe de agora ({abertos[1][:3]})")
bandeja.apagar_o_novo(pasta)
for _ in range(30):
    if not novo.exists():
        break
    time.sleep(0.1)
confere(not novo.exists(), "ao abrir, o carsex_novo.exe que sobrou é apagado")
shutil.rmtree(pasta, ignore_errors=True)

# ----- 2b. a notificação clicada e o abrir com o Windows -----

print("2b. a notificação clicada e o abrir com o Windows")
import queue  # noqa: E402

icone = bandeja.Bandeja.__new__(bandeja.Bandeja)  # sem a janela nem o ícone de verdade
icone.pedidos, icone.hwnd, icone.aba_do_balao = queue.Queue(), None, "registro"
icone._mensagem(0, bandeja.WM_BANDEJA, 0, bandeja.NIN_BALLOONUSERCLICK)
icone.aba_do_balao = None
icone._mensagem(0, bandeja.WM_BANDEJA, 0, bandeja.NIN_BALLOONUSERCLICK)
pedidos = [icone.pedidos.get_nowait() for _ in range(icone.pedidos.qsize())]
confere(pedidos == ["abrir:registro", "abrir"],
        f"clicada, a notificação abre o painel na aba dela ({pedidos})")
# numa chave de teste, não na do Windows de verdade
run, nome = bandeja.RUN, bandeja.NOME_NO_RUN
bandeja.RUN, bandeja.NOME_NO_RUN = r"Software\carsex_teste", "carsex_teste"
import winreg  # noqa: E402
winreg.CreateKey(winreg.HKEY_CURRENT_USER, bandeja.RUN).Close()
try:
    ligado = bandeja.abrir_com_windows(True) and bandeja.abre_com_windows()
    desligado = bandeja.abrir_com_windows(False) and bandeja.abre_com_windows()
    de_novo = bandeja.abrir_com_windows(False)
finally:
    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, bandeja.RUN)
    bandeja.RUN, bandeja.NOME_NO_RUN = run, nome
confere(ligado == bandeja.comando_de_abrir() and "--minimizado" in ligado
        and "--ligar" not in ligado and desligado is None and de_novo,
        f"abrir com o Windows: perto do relógio e sem ligar ({ligado}); desligado, some")

# ----- 3. o aviso na tela não se mexe à toa -----

print("3. o aviso na tela")
import ctypes  # noqa: E402
from ctypes import wintypes  # noqa: E402
import tkinter as tk  # noqa: E402

user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.CreateDesktopW.restype = wintypes.HANDLE
user32.CreateDesktopW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_void_p,
                                  wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
user32.SetThreadDesktop.argtypes = [wintypes.HANDLE]
mesa = user32.CreateDesktopW("TesteDaBandeja", None, None, 0, 0x10000000, None)
if mesa and user32.SetThreadDesktop(mesa):  # escondido: não aparece na tela de ninguém
    raiz = tk.Tk()
    raiz.geometry("800x600+0+0")
    raiz.update()
    aviso = bandeja.AvisoNaTela(raiz)
    mexidas = []
    geometria = aviso.janela.geometry
    aviso.janela.geometry = lambda *a: mexidas.append(a) if a else None or geometria(*a)
    jogo = int(raiz.wm_frame(), 16)
    for _ in range(5):
        aviso.mostrar("Hora do /sts", "teste", jogo)
        raiz.update()
    titulo = aviso.janela.title()
    estilo = user32.GetWindowLongW(int(aviso.janela.wm_frame(), 16), -20)
    confere(len(mexidas) == 1, f"mostrado 5 vezes igual, a janela se mexe só 1 ({len(mexidas)})")
    confere(titulo != "carsex" and estilo & 0x08000020 == 0x08000020,
            f"o aviso tem outro título ({titulo!r}), não recebe o foco nem os cliques")
    raiz.destroy()
else:
    print("  (sem a área de trabalho escondida: pulei o aviso)")

print()
print("TUDO CERTO" if not falhas else f"{len(falhas)} FALHA(S)")
sys.exit(1 if falhas else 0)
