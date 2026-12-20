"""Testa caminhos raros da venda com um jogo de mentira (nada vai para o Minecraft).

uso, na pasta do bot:  python testes\\teste_vendedor.py

O vendas.csv de verdade não é tocado: as vendas de mentira vão para uma pasta
temporária, apagada no fim.
"""
import atexit
import shutil
import sys
import tempfile
import time as tempo_real
import types
from pathlib import Path

PASTA = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PASTA))
import vendedor  # noqa: E402

# nada de jogo, bipe, espera ou arquivo de vendas de verdade
cliques = []
relogio = [1000.0]
vendedor.fundo = types.SimpleNamespace(
    ver=lambda: None, mover=lambda x, y: None, tecla=lambda n: None,
    escrever=lambda t: None, limpar_tela=lambda: True, tamanho=lambda: (1920, 1009),
    clicar_esquerdo=lambda x, y: cliques.append(relogio[0]), com_voce=lambda: False)
bipes = []
vendedor.ctypes = types.SimpleNamespace(windll=types.SimpleNamespace(
    kernel32=types.SimpleNamespace(Beep=lambda f, d: bipes.append(1))))
vendedor.time = types.SimpleNamespace(
    time=lambda: relogio[0], sleep=lambda s: relogio.__setitem__(0, relogio[0] + s),
    strftime=tempo_real.strftime, localtime=tempo_real.localtime,
    strptime=tempo_real.strptime, mktime=tempo_real.mktime)


class EventoFalso:
    """O botão Desligar, no relógio de mentira."""
    def __init__(self):
        self.marcado = False
    def wait(self, segundos):
        relogio[0] += segundos
        return self.marcado
    def is_set(self):
        return self.marcado
    def set(self):
        self.marcado = True


vendedor.threading = types.SimpleNamespace(Event=EventoFalso)
# a tela de referência, sem depender das opções do seu jogo
vendedor.tela.opcoes = lambda agora=False: {}
temporaria = Path(tempfile.mkdtemp(prefix="carsex_"))
atexit.register(shutil.rmtree, temporaria, True)
vendedor.ARQUIVO_VENDAS = temporaria / "vendas_teste.csv"
vendedor.tela_sts = lambda imagem: True
ABRIR = 0.6 + 0.3 + 2  # T, /sts, Enter


def magikarp(ivs, shiny=False, ha=False):
    return {"vazio": False, "magikarp": True, "ivs": ivs, "preco": 10017, "shiny": shiny,
            "ha": ha}


INFO = {"vazio": False, "magikarp": False, "ivs": None, "preco": None, "shiny": None,
        "ha": None}
VAZIO = {"vazio": True, "magikarp": False, "ivs": None, "preco": None, "shiny": None,
         "ha": None}

# 1) time só com os que ficam: não clica, anota quais ficam e por quê (o coletor os
# guarda na caixa de guardar), e confere de novo em 2:05
time_cheio = {815: magikarp(100), 886: magikarp(90, True), 1031: magikarp(100),
              1102: INFO, 1174: magikarp(90, ha=True)}
vendedor.dica_em = lambda x, y: time_cheio[x]
v = vendedor.Vendedor(True)
assert v.tentar() is None and v.bloqueado
assert v.ficam == {2: "100%", 3: "shiny", 4: "100%", 6: "HA"}, v.ficam  # o 5: não lido
assert abs(v.proxima - (relogio[0] - 0.8 + vendedor.ESPERA_VENDA)) < 1e-6  # 0.8 s do ESC
assert not cliques, "clicou em alguém"
time_cheio[1174] = VAZIO
assert v.tentar() is None and not v.bloqueado and v.tem_vaga
assert v.ficam == {2: "100%", 3: "shiny", 4: "100%"}, v.ficam
print("ok 1: time cheio dos que ficam (100%, shiny, HA) não clica, anota quais ficam e "
      "libera quando abre vaga")

# 1b) HA nunca é vendido, nem com a opção dos 100%; HA não lido também não
for dica, vende in ((magikarp(90, ha=True), False), (magikarp(90, ha=None), False),
                    (magikarp(90), True)):
    time_cheio = {x: dica for x in (815, 886, 1031, 1102, 1174)}
    vendedor.dica_em = lambda x, y: time_cheio[x]
    v = vendedor.Vendedor(False)
    v.vender_100 = True
    assert v.tentar() is None and v.bloqueado == (not vende), (dica, v.bloqueado)
    assert v.ficam == ({} if vende or dica["ha"] is None else
                       {s: "HA" for s in range(2, 7)}), v.ficam
print("ok 1b: HA fica no time (também com a opção dos 100%); HA não lido não é vendido "
      "nem guardado")

# 2) a confirmação não abre: recusa conta 2:05 a partir do clique; para na 3ª seguida
vendedor.dica_em = lambda x, y: INFO if (x, y) == vendedor.ESCOLHIDO else magikarp(90)
v = vendedor.Vendedor(True)
v.ultima_venda = relogio[0] - 200  # já passou dos 2:05
for vez in (1, 2):
    esperado = max(relogio[0] + ABRIR, v.liberada())
    assert v.tentar() is None
    assert v.nao_confirmadas == vez and abs(v.ultima_venda - esperado) < 1e-6, (vez, v.ultima_venda, esperado)
    assert v.proxima == v.ultima_venda + vendedor.ESPERA_VENDA - vendedor.ANTECEDENCIA
    relogio[0] = v.proxima
assert "3 vezes" in v.tentar()
print("ok 2: recusa tenta de novo 2:05 depois do clique e para na 3ª seguida")

# 3) abre o /sts 10 s antes e só clica no Pokémon quando dá 2:05 do último V
cliques.clear()
vendedor.dica_em = lambda x, y: VAZIO if len(cliques) >= 2 and (x, y) != vendedor.ESCOLHIDO else magikarp(90)
v = vendedor.Vendedor(True)
v.ultima_venda = relogio[0] - (vendedor.ESPERA_VENDA - vendedor.ANTECEDENCIA)
ultimo_v = v.ultima_venda
assert v.tentar() is None and v.vendeu and v.quantidade == 1
no_pokemon, no_v = cliques
print(f"ok 3: clique no Pokémon {no_pokemon - ultimo_v:.1f} s depois do V anterior; "
      f"V {no_v - no_pokemon:.1f} s depois; próxima abertura {v.proxima - no_v:.0f} s depois do V")
assert abs(no_pokemon - ultimo_v - vendedor.ESPERA_VENDA) < 1e-6
assert v.ultima_venda == no_v and v.proxima == no_v + vendedor.ESPERA_VENDA - vendedor.ANTECEDENCIA

# 4) arquivo de vendas ocupado (o OneDrive sincronizando): insiste e, se não der, segue
tentativas = []
def ocupado_duas_vezes():
    tentativas.append(1)
    if len(tentativas) < 3:
        raise PermissionError("ocupado")
    return "ok"
assert vendedor.com_insistencia(ocupado_duas_vezes) == "ok" and len(tentativas) == 3
vendedor.ARQUIVO_VENDAS = temporaria  # abrir uma pasta como arquivo dá PermissionError
v = vendedor.Vendedor(True)
assert abs(v.liberada() - relogio[0] - vendedor.ESPERA_VENDA) < 1e-6, "sem ler o arquivo, devia esperar 2:05"
v.registrar(2, 90, 10017, tempo_real.time())
assert v.quantidade == 1 and v.total == 10017 and "?" in v.resumo()
print("ok 4: arquivo ocupado: insiste; sem conseguir, espera 2:05 ao ligar e não perde a conta")

# o fundo de verdade, só para as exceções e o clique; a gravação vai para testes\saida
import itertools  # noqa: E402
import fundo as fundo_real  # noqa: E402
import gravador  # noqa: E402
gravador.usar_pasta(PASTA / "testes" / "saida" / "gravacao_teste")
vendedor.fundo.Indisponivel = fundo_real.Indisponivel

# 5) você abre o Minecraft logo depois do V: a venda é registrada mesmo sem conferir
cliques.clear()
def dica_interrompida(x, y):
    if len(cliques) >= 2 and (x, y) != vendedor.ESCOLHIDO:
        raise fundo_real.Indisponivel(fundo_real.EM_USO)
    return magikarp(90)
vendedor.dica_em = dica_interrompida
vendedor.ARQUIVO_VENDAS = temporaria / "vendas_5.csv"
v = vendedor.Vendedor(True)
v.ultima_venda = relogio[0] - 200
try:
    v.tentar()
    raise AssertionError("devia repassar a interrupção")
except fundo_real.Indisponivel:
    pass
assert len(cliques) == 2 and v.quantidade == 1 and v.vendeu and v.ultima_venda == cliques[1]
assert v.proxima == cliques[1] + vendedor.ESPERA_VENDA - vendedor.ANTECEDENCIA
linhas = vendedor.ARQUIVO_VENDAS.read_text(encoding="utf-8").splitlines()
assert len(linhas) == 2 and linhas[1].endswith(",2,90,10017"), linhas
print("ok 5: interrompido logo depois do V: a venda fica registrada e a próxima espera 2:05")

# 6) o clique de verdade (fundo.clicar_esquerdo), com o seu mouse de mentira
postados = []
fundo_real._postar = lambda m, w, l: postados.append((m, l))
relogio_f = [0.0]
fundo_real.time = types.SimpleNamespace(
    time=lambda: relogio_f[0], sleep=lambda s: relogio_f.__setitem__(0, relogio_f[0] + s))
MOVE, DOWN, UP = fundo_real.WM_MOUSEMOVE, fundo_real.WM_LBUTTONDOWN, fundo_real.WM_LBUTTONUP
ponto = fundo_real._ponto(500, 300)

def clique(seu_mouse):
    postados.clear()
    relogio_f[0] = 0.0
    fundo_real.seu_mouse = seu_mouse
    fundo_real.clicar_esquerdo(500, 300)
    return [m for m, _ in postados]

# parado em cima do jogo: clica na hora, com o cursor do jogo colado ao clique
assert clique(lambda: (100, 100, True)) == [MOVE, MOVE, DOWN, MOVE, UP]
assert all(l == ponto for _, l in postados) and relogio_f[0] < 0.5, relogio_f[0]
# mexendo em outra janela: também clica na hora
contador = itertools.count()
assert clique(lambda: (next(contador), 0, False)) == [MOVE, MOVE, DOWN, MOVE, UP]
assert relogio_f[0] < 0.5, relogio_f[0]
# mexendo em cima do jogo por um instante: espera parar e só então clica
passos = iter([(100, 100, True), (110, 100, True), (120, 100, True), (130, 100, True)]
              + [(130, 100, True)] * 5)
assert clique(lambda: next(passos)) == [MOVE, MOVE, DOWN, MOVE, UP]
assert relogio_f[0] >= 0.15 + 0.3, relogio_f[0]
# sem parar de mexer em cima do jogo: desiste sem clicar
contador = itertools.count()
try:
    clique(lambda: (next(contador), 0, True))
    raise AssertionError("clicou com o seu mouse mexendo em cima do jogo")
except fundo_real.Indisponivel as erro:
    assert str(erro) == fundo_real.SEU_MOUSE
assert [m for m, _ in postados] == [MOVE], postados
print("ok 6: com o seu mouse mexendo em cima do jogo, o clique espera (ou desiste); "
      "parado ou em outra janela, clica na hora")

# 7) o servidor desativa o /sts antes de reiniciar: "O comando /sts está desativado no
#    momento." no chat (a imagem de verdade, de 14/12/2026). Não conta como falha, não
#    aperta Esc (abriria o menu de pausa) e tenta de novo em 3 min, sem parar
from PIL import Image  # noqa: E402
desativado = Image.open(PASTA / "testes" / "amostras" / "chat_sts_desativado.png").convert("RGB")
vendedor.tela.opcoes = lambda agora=False: {"chatScale": "0.8186619718309859"}  # o do dono
teclas = []
vendedor.fundo.tecla = teclas.append
vendedor.fundo.ver = lambda: desativado
vendedor.tela_sts = lambda imagem: False
vendedor.ARQUIVO_VENDAS = temporaria / "vendas_7.csv"
v = vendedor.Vendedor(True)
v.ultima_venda = relogio[0] - 200
comeco = relogio[0]
for vez in range(8):
    assert v.tentar() is None, "parou com o /sts desativado"
    assert v.falhas == 0 and v.desativado is not None
    assert abs(v.proxima - (relogio[0] + vendedor.TENTAR_DE_NOVO)) < 1e-6, v.proxima - relogio[0]
    assert "esc" not in teclas, teclas
    relogio[0] = v.proxima
print(f"ok 7: /sts desativado {(relogio[0] - comeco) / 60:.0f} min: tentou 8 vezes, uma a "
      "cada 3 min, sem contar falha nem apertar Esc")
# o /sts volta: vende, e o aviso de desativado sai
cliques.clear()
vendedor.fundo.ver = lambda: None
vendedor.tela_sts = lambda imagem: True
vendedor.dica_em = lambda x, y: VAZIO if len(cliques) >= 2 and (x, y) != vendedor.ESCOLHIDO else magikarp(90)
assert v.tentar() is None and v.vendeu and v.quantidade == 1 and v.desativado is None
# sem a mensagem, o /sts que não abre continua sendo falha: para na 5ª seguida
vendedor.fundo.ver = lambda: Image.new("RGB", (1920, 1009))
vendedor.tela_sts = lambda imagem: False
v = vendedor.Vendedor(True)
for vez in range(1, 5):
    assert v.tentar() is None and v.falhas == vez and v.desativado is None
    relogio[0] = v.proxima
assert "5 vezes" in v.tentar()
# o /sts já abriu nesta ligada: o servidor não responde (reiniciando). Na 5ª vez não
# para: tenta a cada 3 min, e para só depois de FALHAS_DEMAIS (mais de 1 hora)
v = vendedor.Vendedor(True)
v.ja_abriu = True
for vez in range(1, vendedor.FALHAS_DEMAIS):
    assert v.tentar() is None and v.falhas == vez, (vez, v.falhas)
    if vez >= 5:
        assert abs(v.proxima - (relogio[0] + vendedor.TENTAR_DE_NOVO)) < 1e-6
    relogio[0] = v.proxima
motivo = v.tentar()
assert motivo and f"{vendedor.FALHAS_DEMAIS} vezes" in motivo, motivo
assert (vendedor.FALHAS_DEMAIS - 5) * vendedor.TENTAR_DE_NOVO >= 3600
print(f"ok 8: quando o /sts volta, vende; sem a mensagem, o /sts que não abre para na 5ª "
      f"vez; se já abriu antes (o servidor sem responder), tenta a cada 3 min e para só na "
      f"{vendedor.FALHAS_DEMAIS}ª")

# 9) as opções do chat com que o bot não lê a mensagem: ele avisa ao ligar
for opcoes, escala, aviso in [({}, 4, None), ({"chatScale": "0.8186619718309859"}, 4, None),
                              ({"chatScale": "0.8186619718309859"}, 2, None),
                              ({"chatVisibility": "1"}, 4, None),  # "Commands Only" mostra
                              ({"chatVisibility": "2"}, 4, "escondido"),
                              ({"chatOpacity": "0.9"}, 4, "opacidade"),
                              ({"chatScale": "0.6"}, 2, "pequeno")]:
    vendedor.tela.opcoes = lambda agora=False, o=opcoes: o
    resposta = vendedor.aviso_do_chat(escala)
    assert resposta is None if aviso is None else aviso in resposta, (opcoes, escala, resposta)
print("ok 9: avisa ao ligar se o chat está escondido, transparente ou pequeno demais")

# 10) a opção de vender também os 100%: shiny e o slot 1 continuam fora
from regras import pode_vender  # noqa: E402
assert not pode_vender(2, "Magikarp", 90, False, ha=True)  # HA
assert not pode_vender(2, "Magikarp", 90, False, ha=None)  # HA não lido
from regras import motivo_para_ficar  # noqa: E402
assert motivo_para_ficar(100, False, False) == "100%"
assert motivo_para_ficar(100, False, False, vender_100=True) is None
assert motivo_para_ficar(90, True, True) == "shiny" and motivo_para_ficar(90, False, True) == "HA"
assert motivo_para_ficar(90, False, None) is None and motivo_para_ficar(None, True, False) is None
assert not pode_vender(2, "Magikarp", 100, False)
assert pode_vender(2, "Magikarp", 100, False, vender_100=True)
assert pode_vender(2, "Magikarp", 99, False) and pode_vender(2, "Magikarp", 99, False, True)
assert not pode_vender(2, "Magikarp", 100, True, vender_100=True)  # shiny
assert not pode_vender(2, "Magikarp", 100, None, vender_100=True)  # shiny não lido
assert not pode_vender(1, "Magikarp", 50, False, vender_100=True)  # o Litwick
assert not pode_vender(2, "Magikarp", None, False, vender_100=True)
assert not pode_vender(2, "Magikarp", 101, False, vender_100=True)
assert not pode_vender(3, "Goldeen", 50, False, vender_100=True)
print("ok 10: com a opção, vende também os 100%; shiny, o slot 1 e o não lido, nunca")

# 11) o sessoes.csv: o de antes da v4 (sem as colunas da carteira) e o novo, no mesmo
# arquivo; a carteira de cada vez ligada, se leu
vendedor.ARQUIVO_SESSOES = temporaria / "sessoes_teste.csv"
vendedor.ARQUIVO_SESSOES.write_text(
    "inicio,fim,vendas,moedas,ovos\n2026-12-14 10:00:00,2026-12-14 11:00:00,20,180000,30\n",
    encoding="utf-8")
vendedor.registrar_sessao(tempo_real.time() - 600, tempo_real.time(), 4, 36000, 5,
                          2798178.2, 2834178.2)
vendedor.registrar_sessao(tempo_real.time() - 300, tempo_real.time(), 1, 9000, 0)
lidas = vendedor.sessoes()
assert [s["vendas"] for s in lidas] == [20, 4, 1], lidas
assert lidas[0]["carteira_inicio"] is None and lidas[0]["carteira_fim"] is None
assert lidas[1]["carteira_inicio"] == 2798178.2 and lidas[1]["carteira_fim"] == 2834178.2
assert lidas[2]["carteira_inicio"] is None and lidas[2]["ovos"] == 0
print("ok 11: o sessoes.csv antigo e o novo, com a carteira de cada vez ligada")
print("TUDO CERTO")
