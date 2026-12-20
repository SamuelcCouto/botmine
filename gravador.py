"""Caixa-preta do bot: grava tudo o que ele faz e vê, para descobrir por que parou.

Tudo fica na pasta "gravacao", ao lado do bot:
- eventos.txt: cada passo, com a hora em milésimos de segundo: as teclas e os
  cliques mandados ao jogo, o que o bot reconheceu nas imagens, o estado do Windows
  e tudo o que o painel mostrou.
- fotos: uma foto do jogo por minuto enquanto o bot está ligado (as das últimas
  3 horas).
- paradas: quando o bot para sozinho, ou quando você aperta "Salvar gravação" no
  painel, uma pasta com o resumo, os eventos dos últimos 30 minutos, as fotos e as
  imagens dos últimos minutos, uma a uma. Ela mostra o que houve.

As imagens são só da janela do Minecraft. Gravar nunca atrapalha o bot: se não der
para escrever no disco (o OneDrive segurando um arquivo, por exemplo), segue sem.
"""

import collections
import hashlib
import io
import queue
import re
import shutil
import threading
import time
from pathlib import Path

import lugares

LIMITE_EVENTOS = 5_000_000  # bytes; acima disso, eventos.txt vira eventos_antigo.txt
QUADROS = 400               # imagens dos últimos minutos guardadas na memória...
MINUTOS_QUADROS = 10        # ... de no máximo 10 minutos atrás
FOTO_A_CADA = 60            # segundos
FOTOS_GUARDADAS = 180       # 3 horas
PARADAS_GUARDADAS = 15
MINUTOS_EVENTOS = 30        # quanto dos eventos e das fotos vai para a pasta da parada
LARGURA = 960               # largura das imagens guardadas (a tela de referência tem 1920)

PASTA = EVENTOS = FOTOS = PARADAS = None


def usar_pasta(pasta):
    """Onde gravar (os testes usam outra pasta)."""
    global PASTA, EVENTOS, FOTOS, PARADAS
    PASTA = Path(pasta)
    EVENTOS = PASTA / "eventos.txt"
    FOTOS = PASTA / "fotos"
    PARADAS = PASTA / "paradas"


usar_pasta(lugares.DADOS / "gravacao")

GUARDAR_DIAS = 7  # as imagens da depuração e as pastas das paradas mais velhas que isto vão embora


def limpar_antigos(depuracao=None, dias=GUARDAR_DIAS):
    """Apaga o que não serve mais: as imagens de `depuracao` (o que o bot não reconheceu)
    e as pastas de paradas com mais de `dias` dias. Na pasta do OneDrive, elas só
    cresciam. Devolve (arquivos, pastas, bytes apagados)."""
    depuracao = Path(depuracao or lugares.DADOS / "depuracao")
    limite = time.time() - dias * 86400
    arquivos = pastas = apagados = 0
    if depuracao.is_dir():
        for arquivo in depuracao.iterdir():
            try:
                info = arquivo.stat()
                if arquivo.is_file() and info.st_mtime < limite:
                    arquivo.unlink()
                    arquivos += 1
                    apagados += info.st_size
            except OSError:
                pass  # o OneDrive segurando o arquivo: fica para a próxima vez
    if PARADAS and PARADAS.is_dir():
        for pasta in PARADAS.iterdir():
            try:
                if not pasta.is_dir() or pasta.stat().st_mtime >= limite:
                    continue
                tamanho = sum(f.stat().st_size for f in pasta.rglob("*") if f.is_file())
                shutil.rmtree(pasta)
                pastas += 1
                apagados += tamanho
            except OSError:
                pass
    return arquivos, pastas, apagados

_trava = threading.RLock()
_eventos = collections.deque(maxlen=50_000)   # (momento, linha)
_quadros = collections.deque(maxlen=QUADROS)  # (momento, número, rótulo, jpeg)
_inteiras = collections.deque(maxlen=3)       # (momento, número, rótulo, imagem sem perdas)
_fila = queue.Queue(maxsize=40)               # imagens esperando virar jpeg
_numero = 0
_ultimo = ""        # o último passo: vira o rótulo da imagem seguinte
_meia_linha = ""    # o painel escreve aos pedaços
_compressor = None
_fotos = None       # o Event que para as fotos


def _hora(momento):
    return (time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(momento))
            + f".{int(momento % 1 * 1000):03d}")


def _limpo(texto, tamanho=60):
    """O texto como pedaço de nome de arquivo do Windows."""
    texto = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", str(texto))
    texto = re.sub(r"\s+", " ", texto).strip()[:tamanho]
    return texto.rstrip(". ") or "-"


def evento(texto, rotulo=True):
    """Anota um passo. `rotulo=False`: não vira o rótulo da próxima imagem."""
    global _ultimo
    momento = time.time()
    linhas = str(texto).splitlines() or [""]
    escrito = "".join(f"{_hora(momento)} {linha}\n" for linha in linhas)
    with _trava:
        if rotulo:
            _ultimo = linhas[0]
        for linha in linhas:
            _eventos.append((momento, f"{_hora(momento)} {linha}"))
        try:
            PASTA.mkdir(parents=True, exist_ok=True)
            if EVENTOS.exists() and EVENTOS.stat().st_size > LIMITE_EVENTOS:
                EVENTOS.replace(EVENTOS.with_name("eventos_antigo.txt"))
            with EVENTOS.open("a", encoding="utf-8") as arquivo:
                arquivo.write(escrito)
        except OSError:
            pass  # fica na memória e vai para a pasta da parada


def saida(texto):
    """O que o painel mostra (chega aos pedaços): uma linha por evento."""
    global _meia_linha
    with _trava:
        *completas, _meia_linha = (_meia_linha + texto).split("\n")
    for linha in completas:
        if linha.strip():
            evento("| " + linha, rotulo=False)


def quadro(imagem):
    """Guarda uma imagem que o bot viu. Devolve o número dela."""
    global _numero, _compressor
    with _trava:
        _numero += 1
        numero, rotulo, momento = _numero, _ultimo, time.time()
        _inteiras.append((momento, numero, rotulo, imagem))
        if _compressor is None or not _compressor.is_alive():
            _compressor = threading.Thread(target=_comprimir, name="gravador", daemon=True)
            _compressor.start()
    try:
        _fila.put_nowait((momento, numero, rotulo, imagem))
    except queue.Full:
        pass  # o bot viu mais rápido do que dá para comprimir: esta fica de fora
    evento(f"imagem {numero}", rotulo=False)
    return numero


def _jpeg(imagem, qualidade=75):
    imagem = imagem.convert("RGB")
    fator = round(imagem.width / LARGURA)
    if fator > 1:
        imagem = imagem.reduce(fator)
    dados = io.BytesIO()
    imagem.save(dados, "JPEG", quality=qualidade)
    return dados.getvalue()


def _comprimir():
    while True:
        momento, numero, rotulo, imagem = _fila.get()
        try:
            jpeg = _jpeg(imagem)
            with _trava:
                _quadros.append((momento, numero, rotulo, jpeg))
                limite = time.time() - MINUTOS_QUADROS * 60
                while _quadros and _quadros[0][0] < limite:
                    _quadros.popleft()
        except Exception:  # uma imagem estranha não pode derrubar a gravação
            pass
        finally:
            _fila.task_done()


def iniciar_fotos(capturar, estado):
    """Uma foto do jogo por minuto, até parar_fotos().

    `capturar()` devolve a imagem do jogo (ou None) e `estado()`, um texto com o que
    o bot está fazendo, que vai junto para os eventos.
    """
    global _fotos
    parar_fotos()
    parar = _fotos = threading.Event()

    def laco():
        while not parar.wait(FOTO_A_CADA):
            _foto(capturar, estado)

    threading.Thread(target=laco, name="fotos", daemon=True).start()


def parar_fotos():
    global _fotos
    if _fotos is not None:
        _fotos.set()
        _fotos = None


def _foto(capturar, estado):
    try:
        texto = estado()
    except Exception as erro:
        texto = f"(estado indisponível: {erro})"
    imagem = None
    with _trava:
        # se o bot acabou de ver o jogo, usa essa imagem: não copia a janela de novo
        if _inteiras and time.time() - _inteiras[-1][0] < FOTO_A_CADA / 2:
            imagem = _inteiras[-1][3]
    if imagem is None:
        try:
            imagem = capturar()
        except Exception:
            imagem = None
    if imagem is None:
        evento(f"foto: sem imagem do jogo; {texto}", rotulo=False)
        return
    nome = time.strftime("%Y-%m-%d %H-%M-%S") + ".jpg"
    try:
        FOTOS.mkdir(parents=True, exist_ok=True)
        (FOTOS / nome).write_bytes(_jpeg(imagem, 70))
        for velha in sorted(FOTOS.glob("*.jpg"))[:-FOTOS_GUARDADAS]:
            velha.unlink(missing_ok=True)
    except OSError as erro:
        nome = f"(não consegui gravar: {erro})"
    evento(f"foto {nome}; {texto}", rotulo=False)


def versao():
    """Uma assinatura curta do código do bot que está na pasta agora.

    No .exe, a do código com que ele foi gerado (o gerar_exe.py a grava nele).
    """
    if lugares.EXE:
        try:
            return (lugares.RECURSOS / "versao.txt").read_text(encoding="utf-8").strip()
        except OSError:
            return "exe"
    soma = hashlib.sha1()
    for arquivo in sorted(lugares.DADOS.glob("*.py")):
        try:
            soma.update(arquivo.name.encode() + arquivo.read_bytes())
        except OSError:
            pass
    return soma.hexdigest()[:8]


# a versão que está rodando: o código da pasta quando o bot abriu. Se o código mudar
# depois, o painel aberto continua com o de antes até ser fechado e aberto de novo
CARREGADA = versao()


def qual_versao():
    """A versão que está rodando e, se o código da pasta mudou depois, a da pasta."""
    na_pasta = versao()
    if na_pasta == CARREGADA:
        return CARREGADA
    return f"{CARREGADA} (na pasta já está a {na_pasta}: falta fechar e abrir o bot)"


def salvar(motivo, resumo=""):
    """Grava a pasta de uma parada. Devolve o caminho dela (None se não deu)."""
    fim = time.time() + 3  # espera as últimas imagens ficarem prontas
    while _fila.unfinished_tasks and time.time() < fim:
        time.sleep(0.05)
    momento = time.time()
    pasta = PARADAS / (time.strftime("%Y-%m-%d %H-%M-%S", time.localtime(momento))
                       + " - " + _limpo(motivo))
    with _trava:
        eventos = [linha for m, linha in _eventos if m >= momento - MINUTOS_EVENTOS * 60]
        quadros = list(_quadros)
        inteiras = list(_inteiras)
    try:
        (pasta / "imagens").mkdir(parents=True, exist_ok=True)
        (pasta / "resumo.txt").write_text(
            f"Motivo: {motivo}\nQuando: {_hora(momento)}\nVersão do bot: {qual_versao()}\n\n"
            f"{resumo}\n", encoding="utf-8")
        (pasta / "eventos.txt").write_text("\n".join(eventos) + "\n", encoding="utf-8")
        for m, numero, rotulo, jpeg in quadros:
            nome = (f"{numero:06d} {time.strftime('%H-%M-%S', time.localtime(m))}"
                    f".{int(m % 1 * 1000):03d} {_limpo(rotulo, 50)}.jpg")
            (pasta / "imagens" / nome).write_bytes(jpeg)
        for m, numero, rotulo, imagem in inteiras:  # as últimas, sem perder nenhum pixel
            imagem.save(pasta / f"imagem inteira {numero:06d}.png")
        if FOTOS.exists():
            desde = time.strftime("%Y-%m-%d %H-%M-%S",
                                  time.localtime(momento - MINUTOS_EVENTOS * 60))
            fotos = [f for f in sorted(FOTOS.glob("*.jpg")) if f.stem >= desde]
            if fotos:
                (pasta / "fotos").mkdir(exist_ok=True)
                for foto in fotos:
                    shutil.copy2(foto, pasta / "fotos" / foto.name)
        antigas = sorted(p for p in PARADAS.iterdir() if p.is_dir())[:-PARADAS_GUARDADAS]
        for antiga in antigas:
            shutil.rmtree(antiga, ignore_errors=True)
    except OSError as erro:
        evento(f"não consegui gravar a parada: {erro}")
        return None
    evento(f"parada gravada em {pasta}")
    return pasta
