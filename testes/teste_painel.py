"""Testa o painel com o bot de verdade e um jogo de mentira (nada vai para o Minecraft).

uso, na pasta do bot:  python testes\\teste_painel.py

Abre a janela do painel por uns 20 s: liga (e confere que o bot espera antes de mexer
no jogo e que o primeiro comando é o /carteira, lido e mostrado no painel), desliga no
meio de uma "coleta", liga com você "no jogo", você sai dele, volta, escolhe
"Instantâneo" para voltar a agir (o bot age logo que você sai, e a escolha fica
guardada), marca "só vender" e "vender também os 100%" e desliga e religa a chave VIP
(valem no bot ligado), troca o tema e fecha. Com --escondido, roda sem mostrar a janela. As fotos da janela e o
registro do teste ficam em testes\\saida. O vendas.csv só é lido, e a escolha do tempo
vai para um arquivo do teste, não para o seu.
"""
import ctypes
import sys
import time
import tkinter as tk
from ctypes import wintypes
from pathlib import Path

PASTA = Path(__file__).resolve().parent.parent
SAIDA = Path(__file__).resolve().parent / "saida"
SAIDA.mkdir(exist_ok=True)
sys.path.insert(0, str(PASTA))
ctypes.windll.user32.SetProcessDPIAware()
real = sys.__stdout__

import captura  # noqa: E402
import coletor  # noqa: E402
import fundo  # noqa: E402
import gravador  # noqa: E402
import painel  # noqa: E402
import tela  # noqa: E402
import vendedor  # noqa: E402
from PIL import Image  # noqa: E402
gravador.usar_pasta(Path(__file__).resolve().parent / "saida" / "gravacao_teste")
coletor.RESPIRO = 4  # o 1 min de respiro (ao ligar e ao você sair do jogo), encurtado
# as escolhas do painel num arquivo do teste: sem ele, o painel começa com o RESPIRO
painel.PREFERENCIAS = SAIDA / "preferencias_teste.json"
painel.PREFERENCIAS.unlink(missing_ok=True)

# posição da janela do Minecraft, só para pôr o painel no mesmo monitor (sem o jogo: 0, 0)
retangulo = wintypes.RECT()
if fundo._janela():
    ctypes.windll.user32.GetWindowRect(fundo._janela(), ctypes.byref(retangulo))

# ---- o jogo de mentira ----
QUADRO = Image.open(PASTA / "amostra_lanterna.png").convert("RGB")
# a resposta do /carteira (a imagem de verdade, só o chat), no lugar do chat do jogo
CARTEIRA = QUADRO.copy()
CARTEIRA.paste(Image.open(Path(__file__).resolve().parent / "amostras" / "carteira_chat.png")
               .convert("RGB"), (0, 600))
# o chat do jogo do dono, sem ler as opções do seu jogo
tela.opcoes = lambda agora=False: {"chatScale": "0.8186619718309859"}
teclas = []          # (momento, ação, tecla)
escritos = []        # os comandos escritos no chat
resposta = {"carteira": 0}  # quantas imagens ainda mostram a resposta do /carteira
jogo = {"motivo": None}
fundo.motivo_para_esperar = lambda: jogo["motivo"]
fundo.pausa_ao_perder_foco = lambda: False
fundo.tamanho = lambda: (1920, 1009)
fundo.limpar_tela = lambda: True
def _ver():
    if jogo["motivo"]:
        raise fundo.Indisponivel(jogo["motivo"])
    if resposta["carteira"]:
        resposta["carteira"] -= 1
        return CARTEIRA.copy()
    return QUADRO.copy()
def _escrever(texto):
    escritos.append(texto)
    if texto == "/carteira":
        resposta["carteira"] = 3
fundo.ver = _ver
fundo.apertar = lambda n: teclas.append((time.time(), "apertar", n))
fundo.soltar = lambda n: teclas.append((time.time(), "soltar", n))
fundo.soltar_tudo = lambda todas=False: teclas.append((time.time(), "soltar_tudo", "-"))
fundo.tecla = lambda n, s=0.05: teclas.append((time.time(), "tecla", n))
fundo.escrever = _escrever
fundo.mover = fundo.clicar_direito = lambda *a: None
fundo.clicar_esquerdo = lambda *a: None
fundo.seu_mouse = lambda: (0, 0, False)  # o seu mouse parado, longe do jogo
# sem venda durante o teste: a última "venda" foi agora
vendedor._ultima_venda_registrada = lambda: time.time()
painel.REGISTRO = SAIDA / "registro_teste.txt"
try:
    painel.REGISTRO.unlink(missing_ok=True)
except OSError:
    pass

raiz = tk.Tk()
# --escondido: sem mostrar a janela, para não tirar o foco de quem está usando o PC
ESCONDIDO = "--escondido" in sys.argv
if ESCONDIDO:
    raiz.withdraw()
p = painel.Painel(raiz)
raiz.geometry(f"660x520+{retangulo.left + 80}+{retangulo.top + 80}")
resultados = []


def relatar(texto):
    real.write(f"{time.strftime('%H:%M:%S')} {texto}\n")
    real.flush()


def foto(nome):
    if ESCONDIDO:
        return
    raiz.update()
    imagem = captura.capturar(int(raiz.wm_frame(), 16))
    imagem.save(SAIDA / f"{nome}.png")


def esperar_ate(condicao, limite, depois):
    inicio = time.time()
    def checar():
        if condicao():
            depois(time.time() - inicio)
        elif time.time() - inicio > limite:
            relatar(f"FALHOU: passou de {limite} s esperando")
            resultados.append(False)
            raiz.destroy()
        else:
            raiz.after(100, checar)
    checar()


def passo1():
    foto("painel_1_desligado")
    relatar("Ligar")
    p.ligar()
    antes = len(teclas)

    def confere():
        # logo depois de ligar, o bot ainda não mexe no jogo: você pode voltar para ele
        texto = p.situacao.cget("text")
        mexeu = [n for _, a, n in teclas[antes:] if a in ("apertar", "tecla", "soltar")]
        ok = "acabei de ligar" in texto and not mexeu
        resultados.append(ok)
        relatar(f"{'ok' if ok else 'FALHOU'}: 1,5 s depois de ligar: {texto!r}; "
                f"teclas: {mexeu}")
        # passado o respiro, espera o bot estar andando agachado até um ninho
        esperar_ate(lambda: any(a == "apertar" and n == "shift" for _, a, n in teclas), 30,
                    passo2)
    raiz.after(1500, confere)


def passo2(_):
    # o primeiro comando foi o /carteira, e o painel mostra com quanto começou
    p.atualizar(de_novo=False)
    mostrado = f"{p.ganho.cget('text')} {p.ganho_de.cget('text')}"
    lida = time.strftime("%H:%M", time.localtime(p.bot.carteira_em or 0))
    ok = (escritos[:1] == ["/carteira"] and p.bot.carteira_inicial == 2798178.2
          and mostrado == f"+0 na carteira desde que ligou · lida às {lida}")
    resultados.append(ok)
    relatar(f"{'ok' if ok else 'FALHOU'}: comandos {escritos}; carteira "
            f"{p.bot.carteira_inicial}; no painel: {mostrado!r}")
    contagem = p.contagem.cget("text")
    ok = (contagem == "agora" or (contagem[:-3].isdigit() and contagem[-3] == ":")) and \
        p.cartoes["minuto"][1].cget("text").startswith("aparece com")
    resultados.append(ok)
    relatar(f"{'ok' if ok else 'FALHOU'}: a contagem da próxima venda: {contagem!r} "
            f"{p.contagem_quando.cget('text')!r}; média por minuto: "
            f"{p.cartoes['minuto'][1].cget('text')!r}")
    relatar("o bot está andando agachado; Desligar")
    foto("painel_2_ligado")
    pedido = time.time()
    p.desligar()
    def fim(segundos):
        soltou_shift = any(a == "soltar" and n == "shift" and m >= pedido for m, a, n in teclas)
        soltou_tudo = any(a == "soltar_tudo" and m >= pedido for m, a, n in teclas)
        ok = segundos < 3 and soltou_shift and soltou_tudo
        resultados.append(ok)
        relatar(f"{'ok' if ok else 'FALHOU'}: parou em {segundos:.1f} s, "
                f"soltou o Shift: {soltou_shift}, soltou tudo: {soltou_tudo}")
        raiz.after(600, passo3)
    esperar_ate(lambda: not p.rodando(), 20, fim)


def passo3():
    foto("painel_3_desligado_de_novo")
    estado = p.situacao.cget("text")
    resultados.append(estado == "Desligado")
    relatar(f"situação depois de desligar: {estado!r}")
    jogo["motivo"] = "você está usando o Minecraft"
    p.ligar()
    esperar_ate(lambda: p.situacao.cget("text").startswith("Esperando"), 10, passo4)


def passo4(_):
    foto("painel_4_esperando")
    relatar(f"situação com você no jogo: {p.situacao.cget('text')!r}; você sai do jogo")
    jogo["motivo"] = None
    antes = len(teclas)

    def confere():
        texto = p.situacao.cget("text")
        mexeu = [n for _, a, n in teclas[antes:] if a in ("apertar", "tecla", "soltar")]
        ok = "saiu do Minecraft" in texto and not mexeu
        resultados.append(ok)
        relatar(f"{'ok' if ok else 'FALHOU'}: 2,5 s depois de você sair do jogo: {texto!r}; "
                f"teclas: {mexeu}")
        # o servidor desativou o /sts (antes de reiniciar): o painel diz isso no lugar da
        # contagem da próxima venda
        p.bot.vendedor.desativado = time.time() - 60
        p._mostrar_ganhos(True)
        aviso = p.proxima.cget("text")
        ok = ("desativou o /sts" in aviso and "segue coletando os ovos" in aviso
              and p.contagem.cget("text") == "/sts desativado"
              and p.proxima.winfo_manager() == "pack")
        resultados.append(ok)
        relatar(f"{'ok' if ok else 'FALHOU'}: com o /sts desativado: "
                f"{p.contagem.cget('text')!r}, {aviso!r}")
        foto("painel_5_sts_desativado")
        p.bot.fora_desde = time.time() - 60
        p._mostrar_ganhos(True)
        aviso = p.proxima.cget("text")
        ok = "fora das pastures: tenta vender de novo" in aviso and coletor.VOLTAR in aviso
        resultados.append(ok)
        relatar(f"{'ok' if ok else 'FALHOU'}: e no spawn: {aviso!r}")
        p.bot.vendedor.desativado = p.bot.fora_desde = None
        p._mostrar_ganhos(True)
        contagem = p.contagem.cget("text")
        ok = (p.proxima.cget("text") == "" and p.proxima.winfo_manager() == ""
              and (contagem == "agora" or contagem[-3:-2] == ":"))
        resultados.append(ok)
        relatar(f"{'ok' if ok else 'FALHOU'}: de volta ao normal: {contagem!r} "
                f"{p.contagem_quando.cget('text')!r}; você volta para o jogo")
        foto("painel_5_respiro")
        jogo["motivo"] = fundo.EM_USO
        esperar_ate(lambda: "usando o Minecraft" in p.situacao.cget("text"), 10, passo5)
    raiz.after(2500, confere)


def passo5(_):
    # com o bot ligado, você escolhe "Instantâneo": vale na hora e fica guardado
    p.botoes_retomar[0].invoke()
    guardado = painel._preferencias().get("retomar")
    ok = p.bot.respiro == 0 and guardado == 0 and p.retomar.get() == 0
    resultados.append(ok)
    relatar(f"{'ok' if ok else 'FALHOU'}: escolheu Instantâneo: o bot ligado passa a "
            f"{p.bot.respiro} s, guardado {guardado}; você sai do jogo")
    foto("painel_6_instantaneo")
    # só vender e vender os 100%: valem no bot ligado e ficam guardados
    p.so_vender.set(True)
    p._mudou_so_vender()
    p.vender_100.set(True)
    p._mudou_vender_100()
    guardado = painel._preferencias()
    ok = (p.bot.so_vender and p.bot.vendedor.vender_100 and guardado.get("so_vender") is True
          and guardado.get("vender_100") is True)
    resultados.append(ok)
    relatar(f"{'ok' if ok else 'FALHOU'}: só vender e vender os 100% no bot ligado: "
            f"{p.bot.so_vender}, {p.bot.vendedor.vender_100}; guardado {guardado}")
    # a chave VIP: desligada, o bot deixa o /pc; religada, tenta o /pc de novo
    p.bot.comando_pc, p.bot.falhas_do_comando = False, 2  # o /pc tinha falhado
    p.chave_vip.trocar()
    desligada = (p.bot.vip, painel._preferencias().get("vip"), p.dica_vip.cget("text"))
    p.chave_vip.trocar()
    ok = (desligada[:2] == (False, False) and "ao lado" in desligada[2]
          and p.bot.vip is True and painel._preferencias().get("vip") is True
          and p.bot.comando_pc is None and p.bot.falhas_do_comando == 0)
    resultados.append(ok)
    relatar(f"{'ok' if ok else 'FALHOU'}: a chave VIP no bot ligado: desligada {desligada}, "
            f"religada {p.bot.vip} (o /pc de novo: {p.bot.comando_pc}, "
            f"{p.bot.falhas_do_comando})")
    # o tema escuro: fica guardado, e o botão passa a oferecer o claro
    p._trocar_tema()
    ok = (painel._preferencias().get("tema") == "escuro"
          and p.botao_tema.cget("text") == "Tema claro"
          and str(p.registro.cget("background")) == painel.TEMAS["escuro"]["registro"])
    resultados.append(ok)
    relatar(f"{'ok' if ok else 'FALHOU'}: tema escuro: botão {p.botao_tema.cget('text')!r}")
    foto("painel_7_escuro_rendimento")
    p.abas.select(1)
    foto("painel_8_escuro_configuracoes")
    p.abas.select(0)
    jogo["motivo"] = None

    def agiu(segundos):
        ok = segundos < 2.5
        resultados.append(ok)
        relatar(f"{'ok' if ok else 'FALHOU'}: o bot voltou a agir {segundos:.1f} s depois de "
                f"você sair do jogo: {p.situacao.cget('text')!r}; fechando a janela")
        resultados.append(("fechar", time.time()))
        p.fechar()
    esperar_ate(lambda: not p.situacao.cget("text").startswith("Esperando"), 10, agiu)


raiz.after(1500, passo1)
raiz.mainloop()
fim_fechar = time.time()
inicio_fechar = next((r[1] for r in resultados if isinstance(r, tuple)), None)
if inicio_fechar:
    relatar(f"ok: a janela fechou {fim_fechar - inicio_fechar:.1f} s depois (o bot desligou antes)")
    resultados = [r for r in resultados if not isinstance(r, tuple)]
relatar("REGISTRO:\n" + painel.REGISTRO.read_text(encoding="utf-8"))
relatar("TUDO CERTO" if resultados and all(resultados) else f"PROBLEMAS: {resultados}")
