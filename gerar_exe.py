"""Gera o bot num exe (sem precisar de Python) e refaz o zip de compartilhar.

Na pasta do bot: python gerar_exe.py

O resultado é "carsex.zip": a pasta "carsex" com o "carsex.exe" e o LEIA-ME.txt,
para mandar aos amigos. O exe guarda as vendas, o registro e a gravação na pasta em
que estiver.

Precisa do PyInstaller (python -m pip install pyinstaller). Os arquivos de trabalho
dele ficam numa pasta temporária, apagada no fim. Antes de fazer o zip, o exe gerado é
conferido (--verificar): ele carrega tudo e desenha o painel numa área de trabalho
escondida, sem aparecer na tela. A imagem do painel fica em testes\\saida\\exe_painel.png.
"""

import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

PASTA = Path(__file__).resolve().parent
sys.path.insert(0, str(PASTA))

import gravador  # noqa: E402  (a versão do código, que o exe mostra no registro)

NOME = "carsex"
ZIP = PASTA / f"{NOME}.zip"
RECURSOS = (["ascii.png", "ascii_original.png", "bot.ico", "unifont_latin.txt"]
            + sorted(p.name for p in PASTA.glob("ref_*.png")))
FOTO = PASTA / "testes" / "saida" / "exe_painel.png"


def gerar(temporaria, versao):
    """Roda o PyInstaller. Devolve o caminho do exe."""
    (temporaria / "versao.txt").write_text(versao, encoding="utf-8")
    dados = [PASTA / nome for nome in RECURSOS] + [temporaria / "versao.txt"]
    comando = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile",
               "--windowed", "--name", NOME, "--icon", str(PASTA / "bot.ico"),
               "--distpath", str(temporaria / "dist"), "--workpath", str(temporaria / "trabalho"),
               "--specpath", str(temporaria)]
    for arquivo in dados:
        comando += ["--add-data", f"{arquivo}{os.pathsep}."]
    comando.append(str(PASTA / f"{NOME}.pyw"))
    feito = subprocess.run(comando, capture_output=True, text=True, encoding="utf-8",
                           errors="replace")
    if feito.returncode:
        print(feito.stdout[-3000:], feito.stderr[-6000:], sep="\n")
        sys.exit("o PyInstaller falhou (o que ele disse está acima)")
    return temporaria / "dist" / f"{NOME}.exe"


def conferir(exe, temporaria, versao):
    """Roda o exe com --verificar numa pasta só dele e confere o que ele anotou."""
    pasta = temporaria / "conferencia"
    pasta.mkdir()
    copia = pasta / exe.name
    shutil.copy2(exe, copia)
    resultado = pasta / "verificacao.txt"
    subprocess.run([str(copia), "--verificar", str(resultado)], timeout=120, check=False)
    texto = resultado.read_text(encoding="utf-8") if resultado.exists() else "(sem resultado)"
    print(texto.strip())
    if "TUDO CERTO" not in texto or f"versão {versao}" not in texto:
        sys.exit("o exe gerado não passou na conferência")
    FOTO.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(resultado.with_suffix(".png"), FOTO)
    sobras = sorted(p.name for p in pasta.iterdir()
                    if p.name not in (copia.name, resultado.name, resultado.with_suffix(".png").name))
    if sobras:
        print(f"  (o exe criou ao abrir: {', '.join(sobras)})")


def main():
    versao = gravador.versao()
    print(f"gerando o exe do carsex {gravador.lugares.VERSAO} (versão do código {versao})...")
    with tempfile.TemporaryDirectory(prefix="bot_exe_") as nome:
        temporaria = Path(nome)
        exe = gerar(temporaria, versao)
        print(f"exe: {exe.stat().st_size / 1e6:.1f} MB; conferindo...")
        conferir(exe, temporaria, versao)
        novo = ZIP.with_suffix(".novo.zip")
        with zipfile.ZipFile(novo, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(exe, f"{NOME}/{NOME}.exe")
            z.write(PASTA / "LEIA-ME.txt", f"{NOME}/LEIA-ME.txt")
        novo.replace(ZIP)
        # o exe sozinho também, para a release: quem já tem a pasta baixa só ele
        shutil.copy2(exe, PASTA / f"{NOME}.exe")
    with zipfile.ZipFile(ZIP) as z:
        print(f"{ZIP.name}: {ZIP.stat().st_size / 1e6:.1f} MB com " + ", ".join(z.namelist()))


if __name__ == "__main__":
    main()
