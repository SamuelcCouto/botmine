"""Testa o painel com o bot de verdade e um jogo de mentira (nada vai para o Minecraft).

uso, na pasta do bot:  python testes\\teste_painel.py

Abre a janela do painel por uns 20 s: liga (e confere que o bot espera antes de mexer
no jogo e que o primeiro comando é o /carteira, lido e mostrado no painel), desliga no
meio de uma "coleta", liga com você "no jogo", você sai dele, volta, escolhe
"Instantâneo" para voltar a agir (o bot age logo que você sai, e a escolha fica
guardada), marca "só vender" e "vender também os 100%" e desliga e religa a chave VIP
(valem no bot ligado); sem VIP e só vendendo, o aviso de ficar de frente para o PC
(confirmado e cancelado); os nomes das homes; o modo desenvolvedor (a janela escondida e
um pedido atendido pelo bot), troca o tema e fecha. Com --escondido, roda sem mostrar a janela. As fotos da janela e o
registro do teste ficam em testes\\saida. O vendas.csv só é lido, e a escolha do tempo
vai para um arquivo do teste, não para o seu.
"""
import ctypes
import queue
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
import reinicio  # noqa: E402
# o reinicios.csv dos testes, não o de verdade
reinicio.ARQUIVO = Path(__file__).resolve().parent / "saida" / "reinicios_teste.csv"
reinicio.ARQUIVO.parent.mkdir(exist_ok=True)
# a depuração dos testes: ao ligar, o bot apaga as imagens velhas da pasta dele
coletor.DEPURACAO = reinicio.ARQUIVO.parent / "depuracao_teste"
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
    # o /sts enquanto você joga: vale no bot ligado e fica guardado; desmarcado, volta
    p.vender_jogando.set(True)
    p._mudou_vender_jogando()
    ligado = p.bot.vender_jogando and painel._preferencias().get("vender_jogando") is True
    p.vender_jogando.set(False)
    p._mudou_vender_jogando()
    ok = (ligado and not p.bot.vender_jogando
          and painel._preferencias().get("vender_jogando") is False)
    resultados.append(ok)
    relatar(f"{'ok' if ok else 'FALHOU'}: /sts enquanto você joga marcado e desmarcado no "
            f"bot ligado (marcado: {ligado}; agora {p.bot.vender_jogando})")
    # as notificações (um ícone de mentira): o resumo ao pausar, o clique que abre a aba
    # dela e o "Vai breedar hoje?" ao abrir o Minecraft com o painel escondido
    class BandejaFalsa:
        def __init__(self):
            self.pedidos = queue.Queue()
            self.baloes = []

        def balao(self, titulo, texto, aba=None):
            self.baloes.append((titulo, texto, aba))

        def dica(self, texto):
            pass

        def fechar(self):
            pass

    falsa = BandejaFalsa()
    p.bandeja = falsa
    p.pausar()
    p.pausar()
    resumo = falsa.baloes[-1] if falsa.baloes else ("", "", None)
    falsa.pedidos.put("abrir:registro")
    p._extras(True)
    aba = p.abas.index("current")
    falsa.pedidos.put("abrir:rendimento")
    p._extras(True)
    janelas = fundo._janelas
    estado = p.raiz.state
    minecraft = []
    fundo._janelas = lambda: minecraft
    p.raiz.state = lambda *a: "withdrawn"
    try:
        lembretes = []
        for aberto, ligado in ((False, False), (True, False), (True, False), (False, False),
                               (True, True)):
            minecraft[:] = [("Minecraft", 1, 1)] if aberto else []
            p.olhar_o_jogo_em = 0.0
            antes = len(falsa.baloes)
            p._vigiar_o_jogo(ligado)
            lembretes.append(len(falsa.baloes) - antes)
    finally:
        fundo._janelas = janelas
        p.raiz.state = estado
        p.bandeja = None
    ok = (resumo[0].startswith("Pausado até") and "venda(s)" in resumo[1]
          and "volto a" in resumo[1] and resumo[2] == "rendimento" and aba == 2
          and lembretes == [0, 1, 0, 0, 0] and falsa.baloes[-1][0] == "Vai breedar hoje?")
    resultados.append(ok)
    relatar(f"{'ok' if ok else 'FALHOU'}: ao pausar, a notificação com o resumo e o que o "
            f"bot faz depois ({resumo[1]!r}); clicada, abre a aba dela ({aba}); 'Vai breedar "
            f"hoje?' uma vez ao abrir o Minecraft, com o bot desligado ({lembretes})")
    # o botão Pausar: pausa 15 min e vira Retomar; de novo, retoma
    p.pausar()
    pausado = (p.bot.pausado() and p.botao_pausar.cget("text") == "Retomar"
               and 14 * 60 < p.bot.pausado_ate - time.time() <= 15 * 60)
    p.pausar()
    ok = pausado and not p.bot.pausado() and p.botao_pausar.cget("text") == "Pausar"
    resultados.append(ok)
    relatar(f"{'ok' if ok else 'FALHOU'}: Pausar deixa o bot parado 15 min (o botão vira "
            f"Retomar: {pausado}) e, de novo, retoma")
    # o modo exploração: liga "só vender" e "/sts enquanto você joga" num clique (sem o
    # aviso do PC da frente); de novo, volta como estava
    antes = (p.so_vender.get(), p.vender_jogando.get())
    p.so_vender.set(False)
    p._mudou_so_vender()
    p.vender_jogando.set(False)
    p._mudou_vender_jogando()
    p.trocar_exploracao()
    ligado = (p.exploracao.get() and p.bot.so_vender and p.bot.vender_jogando
              and isinstance(painel._preferencias().get("exploracao"), dict))
    p.trocar_exploracao()
    ok = (ligado and not p.exploracao.get() and not p.bot.so_vender
          and not p.bot.vender_jogando and painel._preferencias().get("exploracao") is None)
    p.trocar_exploracao()
    p.vender_jogando.set(False)
    p._mudou_vender_jogando()  # mexer à mão numa das duas acaba o modo, como você deixou
    ok = ok and not p.exploracao.get() and p.bot.so_vender and not p.bot.vender_jogando
    p._aplicar_so_vender(antes[0])
    p._aplicar_vender_jogando(antes[1])
    resultados.append(ok)
    relatar(f"{'ok' if ok else 'FALHOU'}: o modo exploração liga as duas opções e, de novo, "
            f"volta como estava (ligado: {ligado}); mexer numa delas à mão acaba o modo")
    # sem VIP e só vendendo, o painel avisa que o personagem fica de frente para o PC:
    # cancelado, nada muda
    avisos = []
    p._confirmar_frente_do_pc = lambda: avisos.append("cancelado") or False
    p.chave_vip.trocar()
    ok = (avisos == ["cancelado"] and p.vip.get() and p.bot.vip
          and painel._preferencias().get("vip") is not False)
    resultados.append(ok)
    relatar(f"{'ok' if ok else 'FALHOU'}: só vendendo, desligar o VIP mostra o aviso; "
            f"cancelado, o VIP fica ligado ({p.vip.get()}, {p.bot.vip})")
    p._confirmar_frente_do_pc = lambda: avisos.append("confirmado") or True
    # a chave VIP: desligada, o bot deixa o /pc; religada, tenta o /pc de novo
    p.bot.comando_pc, p.bot.falhas_do_comando = False, 2  # o /pc tinha falhado
    p.chave_vip.trocar()
    desligada = (p.bot.vip, painel._preferencias().get("vip"), p.dica_vip.cget("text"))
    # sem VIP, desmarcar e marcar de novo o só vender: o aviso (cancelado, fica desmarcado)
    p.so_vender.set(False)
    p._mudou_so_vender()
    p._confirmar_frente_do_pc = lambda: avisos.append("cancelado") or False
    p.so_vender.set(True)
    p._mudou_so_vender()
    cancelado = (p.so_vender.get(), p.bot.so_vender, "ao lado" in p.dica_vip.cget("text"))
    p._confirmar_frente_do_pc = lambda: avisos.append("confirmado") or True
    p.so_vender.set(True)
    p._mudou_so_vender()
    ok = (avisos == ["cancelado", "confirmado", "cancelado", "confirmado"]
          and cancelado == (False, False, True) and p.bot.so_vender
          and "na frente" in p.dica_vip.cget("text"))
    resultados.append(ok)
    relatar(f"{'ok' if ok else 'FALHOU'}: sem VIP, marcar só vender mostra o aviso: "
            f"cancelado {cancelado}, confirmado {p.bot.so_vender} ({p.dica_vip.cget('text')!r})")
    p.chave_vip.trocar()
    ok = (desligada[:2] == (False, False) and "na frente" in desligada[2]
          and p.bot.vip is True and painel._preferencias().get("vip") is True
          and p.bot.comando_pc is None and p.bot.falhas_do_comando == 0)
    resultados.append(ok)
    relatar(f"{'ok' if ok else 'FALHOU'}: a chave VIP no bot ligado: desligada {desligada}, "
            f"religada {p.bot.vip} (o /pc de novo: {p.bot.comando_pc}, "
            f"{p.bot.falhas_do_comando})")
    # os nomes das homes: valem no bot ligado e ficam guardados; vazio, o padrão
    nome, _, _ = p.homes["home_pastures"]
    nome.set("/home fazenda")
    p._mudou_home("home_pastures")
    p.homes["home_pc"][0].set("  maquina ")
    p._mudou_home("home_pc")
    mudadas = (p.bot.voltar_cmd, p.bot.pc_cmd, nome.get(), painel._preferencias().get("home_pc"))
    nome.set("")
    p._mudou_home("home_pastures")
    ok = (mudadas == ("/home fazenda", "/home maquina", "fazenda", "maquina")
          and p.bot.voltar_cmd == "/home breed" and nome.get() == "breed"
          and painel._preferencias().get("home_pastures") == "breed")
    resultados.append(ok)
    relatar(f"{'ok' if ok else 'FALHOU'}: as homes no bot ligado: {mudadas}; vazia, volta a "
            f"{p.bot.voltar_cmd}")
    # Nomear boxes: o que a janela recusa (sem salvar nada) e o que vale no bot ligado
    avisos = []
    aviso_real = painel.messagebox.showwarning
    painel.messagebox.showwarning = lambda titulo, texto, **k: avisos.append(texto)
    try:
        recusas = []
        for mudar_campos in (
                lambda c, g: c[4][1].set(True) or g.set(4),        # pegar e guardar na 4
                lambda c, g: [c[n][1].set(False) for n in (1, 2, 3)],  # nenhuma ativa
                lambda c, g: c[9][0].set("Box 2"),                  # o nome de outra
                lambda c, g: c[7][0].set("ポケモン")):              # letras fora do latim
            p.abrir_caixas()
            mudar_campos(p.campos_caixas, p.guardar_em)
            p._salvar_caixas()
            recusas.append(p.janela_caixas is not None and len(avisos) == len(recusas) + 1)
            p._fechar_caixas()
        recusado_sem_salvar = all(recusas) and "caixas" not in painel._preferencias()
        p.abrir_caixas()
        for n, nome in ((4, "Magikarp 100"), (50, "Breed")):
            p.campos_caixas[n][0].set(nome)
        p.campos_caixas[48][1].set(True)
        p.guardar_em.set(4)
        p._salvar_caixas()
    finally:
        painel.messagebox.showwarning = aviso_real
    guardado = painel._preferencias().get("caixas")
    ok = (recusado_sem_salvar and p.janela_caixas is None
          and p.bot.caixas == p.caixas == painel._caixas_das_preferencias(painel._preferencias())
          and p.bot.caixas.ativas == [1, 2, 3, 48] and p.bot.caixas.guardar == 4
          and p.bot.caixas.nomes == {4: "Magikarp 100", 50: "Breed"}
          and not p.bot.boxes_conferidas and "Box 48" in p.resumo_caixas.cget("text")
          and "Magikarp 100" in p.resumo_caixas.cget("text"))
    resultados.append(ok)
    relatar(f"{'ok' if ok else 'FALHOU'}: Nomear boxes: recusa pegar e guardar na mesma box, "
            f"nenhuma ativa, nomes repetidos e letras desconhecidas ({len(avisos)} avisos); o "
            f"exemplo do dono vale no bot ligado e fica guardado: {guardado}")
    # o modo desenvolvedor: a janela escondida (Ctrl+Shift+clique na bolinha)
    ligado = bool(p.bolinha.bind("<Control-Shift-Button-1>"))
    if ESCONDIDO:
        # a janela nunca apareceu: o Tk não entrega cliques a ela; vale a ligação
        p.abrir_desenvolvedor()
    else:
        p.bolinha.event_generate("<ButtonPress-1>", x=8, y=8, state=0x5, when="now")
    raiz.update()
    ok = ligado and p.desenvolvedor is not None and p.desenvolvedor.winfo_exists()
    resultados.append(ok)
    relatar(f"{'ok' if ok else 'FALHOU'}: Ctrl+Shift+clique na bolinha abre o modo "
            f"desenvolvedor")
    if ESCONDIDO and p.desenvolvedor is not None:
        p.desenvolvedor.withdraw()
    elif p.desenvolvedor is not None:
        raiz.update()
        captura.capturar(int(p.desenvolvedor.wm_frame(), 16)).save(
            SAIDA / "painel_9_desenvolvedor.png")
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
                f"você sair do jogo: {p.situacao.cget('text')!r}; pedido no modo "
                f"desenvolvedor: olhar as pastures")
        p.pedir("olhar")

        def atendido(segundos):
            texto = painel.REGISTRO.read_text(encoding="utf-8")
            ok = "modo desenvolvedor: olhar" in texto and "vejo 4 ninhos" in texto
            resultados.append(ok)
            relatar(f"{'ok' if ok else 'FALHOU'}: o bot atendeu o pedido em {segundos:.1f} s; "
                    f"fechando a janela")
            resultados.append(("fechar", time.time()))
            p.fechar()
        esperar_ate(lambda: "vejo " in painel.REGISTRO.read_text(encoding="utf-8"), 10,
                    atendido)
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
