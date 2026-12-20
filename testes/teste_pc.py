"""Testa o PC e as contas, com um jogo de mentira (não mexe no jogo nem nos seus arquivos).

1. A busca das caixas "Box 1", "Box 2" e "Box 3": em ordem, fora de ordem, com o PC dando
   a volta ou não, aberto numa caixa de outro nome (a última do PC, como a "breed" do
   dono: um clique para a direita), faltando uma (para em no máximo 53 passadas, com o
   aviso da configuração) e com o PC fechando no meio.
2. O reabastecer: confere as 3 caixas na primeira vez, pega da 1, 2 e 3, fecha o PC;
   logo depois da venda, espera o time no PC mostrar o slot vendido vazio.
3. O /pc primeiro e, se ele não abrir, o PC ao lado das pastures (direita, depois
   esquerda), voltando para a frente dos ninhos depois. Só vendendo sem VIP, o PC da
   frente do personagem e, se ele não abrir, o /home pc (sem encher o chat); os nomes
   das homes; as ações do modo desenvolvedor.
   O PC com o jogo em português ("Equipe", "Pasta 1" a "Pasta 3").
4. O ninho da mira (a coleta conferida sem ver os 4 ninhos) e a volta para o meio.
5. As contas do painel: vendas.csv lido aos poucos, sessoes.csv e os números escritos.

Rodar na pasta do bot: python testes\\teste_pc.py
"""
import sys
import tempfile
import time
import types
from pathlib import Path

PASTA = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PASTA))

from PIL import Image  # noqa: E402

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
import pc  # noqa: E402
import vendedor  # noqa: E402
import visao  # noqa: E402

# a caixa-preta do teste vai para testes\saida, longe da do bot (que pode estar ligado)
gravador.usar_pasta(Path(__file__).resolve().parent / "saida" / "gravacao_teste")
AMOSTRAS = Path(__file__).resolve().parent / "amostras"
falhas = []


def confere(condicao, texto):
    print(("  ok    " if condicao else "  FALHA ") + texto)
    if not condicao:
        falhas.append(texto)


# ----- o PC de mentira -----

BOX = {n: Image.open(AMOSTRAS / f"pc_box{n}.png").convert("RGB") for n in (1, 2, 3)}
FECHADO = Image.open(AMOSTRAS / "sts_vazio.png").convert("RGB")  # outra tela: sem o PC
X0, Y0, X1, Y1 = pc.TEXTOS["box1"]


def caixa_com_nome(nome, numero=0):
    """A imagem do PC numa caixa: "Box 1" a "Box 3" são as reais; outro nome, desenhado
    com a fonte do PC (a do jogo), centrado no lugar do "Box 1", como o jogo faz."""
    if nome in ("Box 1", "Box 2", "Box 3"):
        return BOX[int(nome[-1])]
    imagem = BOX[1].copy()
    px = imagem.load()
    fundo_do_titulo = px[X0 - 2, Y0 + 12]
    for y in range(156, 192):
        for x in range(790, 1110):
            if px[x, y] == pc.BRANCO:
                px[x, y] = fundo_do_titulo
    desenho = pc._desenho_do_titulo(nome)
    inicio, largura = pc._tinta(desenho)
    esquerda = 943 - largura // 2  # o centro do "Box 1" nas imagens reais
    for y, linha in enumerate(desenho):
        for x, tinta in enumerate(linha):
            if tinta:
                px[esquerda + x - inicio, pc.Y_TITULO + y] = pc.BRANCO
    return imagem


class PCFalso:
    """O PC aberto numa das caixas; as setas passam de caixa (dando a volta ou não)."""

    def __init__(self, nomes, inicio, da_volta=False, fecha_com=None):
        self.nomes, self.atual, self.da_volta, self.fecha_com = nomes, inicio, da_volta, fecha_com
        self.imagens = [caixa_com_nome(nome, i) for i, nome in enumerate(nomes)]
        self.cliques, self.teclas = 0, []
        self.esquerda = pc.no_pc(pc.SETA_ESQUERDA, BOX[1])
        self.direita = pc.no_pc(pc.SETA_DIREITA, BOX[1])

    def ver(self):
        if self.fecha_com is not None and self.cliques >= self.fecha_com:
            return FECHADO
        return self.imagens[self.atual]

    def clicar_esquerdo(self, x, y):
        self.cliques += 1
        passo = {self.esquerda: -1, self.direita: 1}.get((x, y))
        assert passo, f"clique fora das setas: {(x, y)}"
        novo = self.atual + passo
        if self.da_volta:
            novo %= len(self.nomes)
        self.atual = min(max(novo, 0), len(self.nomes) - 1)

    def tecla(self, nome, segundos=0.05):
        self.teclas.append(nome)

    def caixa(self):
        return self.nomes[self.atual]


SEM_ESPERA = types.SimpleNamespace(sleep=lambda s: None, time=time.time)
originais = {(m, nome): getattr(m, nome) for m, nome in (
    (fundo, "ver"), (fundo, "clicar_esquerdo"), (fundo, "mover"), (fundo, "tamanho"),
    (fundo, "tecla"), (fundo, "limpar_tela"), (fundo, "motivo_para_esperar"),
    (pc, "time"), (pc, "_trazer"), (pc, "vagas_no_time"), (pc, "_guardar"))}


def usar(falso, em_uso=None):
    fundo.ver, fundo.clicar_esquerdo, fundo.tecla = falso.ver, falso.clicar_esquerdo, falso.tecla
    fundo.mover = lambda x, y: None
    fundo.tamanho = lambda: (1920, 1009)
    fundo.limpar_tela = lambda: True
    fundo.motivo_para_esperar = lambda: em_uso
    pc.time = SEM_ESPERA


def desfazer():
    for (modulo, nome), valor in originais.items():
        setattr(modulo, nome, valor)


def procurar(nomes, inicio, alvo, **opcoes):
    falso = PCFalso(nomes, inicio, **opcoes)
    usar(falso)
    try:
        imagem = pc.ir_para(alvo, falso.ver())
        resultado = "fechou" if imagem is None else pc.caixa_atual(imagem)
    except fundo.Parada as parada:
        resultado = str(parada)
    finally:
        desfazer()
    return resultado, falso


# ----- 1. a busca das caixas -----

print("1. procurando as caixas Box 1, Box 2 e Box 3")
confere([pc.caixa_atual(BOX[n]) for n in (1, 2, 3)] == [1, 2, 3],
        "lê o nome das 3 caixas nas imagens reais do PC")
confere(pc.aberto(BOX[1]) and not pc.aberto(FECHADO), "sabe se o PC está aberto")
confere(pc.caixa_atual(caixa_com_nome("Fazenda", 5)) is None,
        "um nome que não está no painel não é caixa nenhuma")
confere([pc.caixa_atual(caixa_com_nome(f"Box {n}")) for n in (4, 11, 37, 50)] == [4, 11, 37, 50],
        "lê as outras caixas de fábrica (Box 4 a Box 50), desenhadas com a fonte do PC")
# o jogo em português: "Equipe" e "Pasta 1" a "Pasta 3" (as imagens de verdade, com os
# textos trocados pelos que o jogo em português desenha)
BOX_PT = {n: Image.open(AMOSTRAS / f"pc_box{n}_pt.png").convert("RGB") for n in (1, 2, 3)}
pc._ultimo.clear()
confere([pc.caixa_atual(BOX_PT[n]) for n in (1, 2, 3)] == [1, 2, 3]
        and all(pc.aberto(BOX_PT[n]) for n in (1, 2, 3)),
        "jogo em português: reconhece o PC aberto (\"Equipe\") e a \"Pasta 1\" a \"Pasta 3\"")
confere([pc.caixa_atual(BOX[n]) for n in (1, 2, 3)] == [1, 2, 3] and pc.aberto(BOX[1])
        and not pc.aberto(FECHADO), "e o inglês de novo, depois do português")
confere(pc._texto(Image.open(AMOSTRAS / "pc_magikarp_pt.png").convert("RGB"), "magikarp"),
        "jogo em português: o nome \"Magikarp\" (igual nos dois idiomas)")

PADRAO = [f"Box {i}" for i in range(1, 31)]  # o PC como vem: Box 1 a Box 30
resultado, falso = procurar(PADRAO, 2, 1)
confere(resultado == 1 and falso.cliques == 2, f"abre na Box 3, vai à Box 1: {falso.cliques} passadas")
resultado, falso = procurar(PADRAO, 0, 3)
confere(resultado == 3 and falso.cliques == 2, f"da Box 1 à Box 3: {falso.cliques} passadas")
resultado, falso = procurar(PADRAO, 10, 1)
confere(resultado == 1 and falso.cliques == 10,
        f"abre na Box 11: sabe onde está e vai direto pela esquerda, {falso.cliques} passadas")
resultado, falso = procurar(["Lendários"] + PADRAO[:3], 0, 1)
confere(resultado == 1 and falso.cliques == 1,
        f"uma caixa antes da Box 1: a seta da direita chega nela ({falso.cliques} passada)")
# o PC do dono (14/12/2026): 50 caixas, algumas com nome, e a última é a "breed". Aberto
# nela, o bot ia para a esquerda e passava por 49 caixas até a Box 1
SEU_PC = (["Box 1", "Box 2", "Box 3", "Diversos"] + [f"Box {i}" for i in range(5, 47)]
          + ["Axew", "tinkaton", "machop", "breed"])
for inicio, nome in ((49, "breed"), (48, "machop")):
    resultado, falso = procurar(SEU_PC, inicio, 1, da_volta=True)
    confere(resultado == 1 and falso.cliques == 50 - inicio,
            f"o PC de 50 caixas aberto na \"{nome}\": pela direita, {falso.cliques} "
            f"passada(s) até a Box 1 (antes, {inicio})")
resultado, falso = procurar(SEU_PC, 49, 1)
confere(resultado == 1 and falso.cliques == 2 + 49,
        f"o mesmo PC, sem dar a volta: a direita não muda a caixa, e ele volta pela esquerda "
        f"({falso.cliques} passadas)")
resultado, falso = procurar(["Box 2", "Box 1", "Box 3"] + [f"X{i}" for i in range(10)], 1, 2)
confere(resultado == 2 and falso.cliques <= pc.MAX_PASSADAS,
        f"caixas fora de ordem: varre e acha a Box 2 ({falso.cliques} passadas)")
resultado, falso = procurar(["Box 2", "Box 1", "Box 3"] + [f"X{i}" for i in range(10)], 1, 2,
                            da_volta=True)
confere(resultado == 2, f"fora de ordem, num PC que dá a volta ({falso.cliques} passadas)")
resultado, falso = procurar(["Box 1", "Fazenda"] + PADRAO[2:], 0, 2)
confere("configuração das boxes está incorreta" in resultado and "Box 2" in resultado
        and "Nomear boxes" in resultado and falso.cliques == pc.MAX_PASSADAS,
        f"sem a Box 2: para depois de {falso.cliques} passadas, com o aviso das boxes")
resultado, falso = procurar([f"Time {i}" for i in range(30)], 7, 1, da_volta=True)
confere("configuração das boxes está incorreta" in resultado and falso.cliques == pc.MAX_PASSADAS,
        f"nenhuma das 3, num PC que dá a volta: para em {falso.cliques} passadas")
resultado, falso = procurar(["Só uma"], 0, 1)
confere("configuração das boxes está incorreta" in resultado and falso.cliques == pc.MAX_PASSADAS,
        f"PC com uma caixa só, de outro nome: para em {falso.cliques} passadas")
resultado, falso = procurar(PADRAO, 20, 1, fecha_com=3)
confere(resultado == "fechou" and falso.cliques == 3, "o PC fecha no meio: desiste sem parar o bot")
print(f"  (o aviso: {pc.CONFIGURACAO.format(nome='Box 2', n=2, p=pc.MAX_PASSADAS)})")

print("1b. boxes com nome (Configurações > Nomear boxes)")
# o exemplo do dono (19/12/2026): pega das Box 1, 2, 3 e 48; guarda na "Magikarp 100" (a 4)
SUAS = pc.Caixas({4: "Magikarp 100", 50: "Breed"}, ativas=[1, 2, 3, 48], guardar=4)
NOMEADA = Image.open(AMOSTRAS / "pc_caixa_nomeada.png").convert("RGB")
confere(pc.caixa_atual(NOMEADA, SUAS) == 4 and pc.caixa_atual(NOMEADA) is None,
        "o título \"Magikarp 100\" de verdade (de um print do jogo): é a Box 4 com o nome no "
        "painel, e nenhuma sem")
confere(pc.caixa_atual(caixa_com_nome("Box 4"), SUAS) is None
        and pc.caixa_atual(caixa_com_nome("Breed"), SUAS) == 50,
        "com nome no painel, a caixa só é reconhecida por ele")
confere(SUAS.ativas == [1, 2, 3, 48] and SUAS.todas() == [1, 2, 3, 48, 4]
        and SUAS.descricao() == "Box 1, Box 2, Box 3 e Box 48"
        and pc.Caixas(ativas=[1, 4], guardar=4).ativas == [1],
        "as ativas, a de guardar (que nunca é ativa) e a descrição para o registro")
DONO = ([f"Box {i}" for i in range(1, 4)] + ["Magikarp 100"] + [f"Box {i}" for i in range(5, 50)]
        + ["Breed"])
falso = PCFalso(DONO, 0, da_volta=True)
usar(falso)
try:
    imagem = pc.ir_para(48, falso.ver(), SUAS)
    confere(pc.caixa_atual(imagem, SUAS) == 48 and falso.cliques == 3,
            f"da Box 1 à Box 48: pela esquerda, dando a volta ({falso.cliques} passadas)")
    imagem = pc.ir_para(4, imagem, SUAS)
    confere(pc.caixa_atual(imagem, SUAS) == 4 and falso.caixa() == "Magikarp 100"
            and falso.cliques == 3 + 6,
            f"da Box 48 à \"Magikarp 100\": pela direita ({falso.cliques - 3} passadas)")
finally:
    desfazer()
resultado, falso = procurar(DONO, 0, 4, da_volta=True)
confere("incorreta" in resultado and falso.cliques == pc.MAX_PASSADAS,
        "a Box 4 renomeada no jogo e sem o nome no painel: para, com o aviso das boxes")
falso = PCFalso(DONO, 0, da_volta=True)
usar(falso)
try:
    pc.ir_para(4, falso.ver(), pc.Caixas({4: "Magikarp 10"}))
    confere(False, "um nome errado no painel não devia achar a caixa")
except fundo.Parada as parada:
    confere("\"Magikarp 10\"" in str(parada), "um nome errado no painel: o aviso diz qual")
finally:
    desfazer()
confere(pc.letras_desconhecidas("Magikarp 100 Ação ñ") == []
        and pc.letras_desconhecidas("ポケモン") == ["ケ", "ポ", "モ", "ン"],
        "sabe quais letras não consegue ler (fora do latim)")


# ----- 2. o reabastecer -----

print("2. reabastecer")


def reabastecer(nomes, inicio, conferir, em_uso=None, vagas=(2,), caixas=None, guardar=(),
                da_volta=False):
    falso = PCFalso(nomes, inicio, da_volta=da_volta)
    usar(falso, em_uso)
    visitadas = []

    def trazer():
        visitadas.append(falso.caixa())
        return 1, True

    def guardar_na(slots):
        visitadas.append(("guardar", falso.caixa(), list(slots)))
        return len(slots)
    pc._trazer = trazer
    pc._guardar = guardar_na
    pc.vagas_no_time = lambda imagem: list(vagas)
    try:
        resultado = pc.reabastecer(lambda: falso.ver(), conferir=conferir, caixas=caixas,
                                   guardar=guardar)
    except fundo.Parada as parada:
        resultado = str(parada)
    finally:
        desfazer()
    return resultado, falso, visitadas


resultado, falso, visitadas = reabastecer(PADRAO, 2, conferir=True)
confere(resultado == 3 and visitadas == ["Box 1", "Box 2", "Box 3"] and falso.teclas == ["esc"],
        f"confere as 3 caixas, pega da 1, 2 e 3 e fecha o PC ({falso.cliques} passadas)")
resultado, falso, visitadas = reabastecer(DONO, 0, conferir=True, caixas=SUAS,
                                          guardar=[2, 3, 4, 5, 6], da_volta=True)
confere(resultado == 4 and visitadas == [("guardar", "Magikarp 100", [2, 3, 4, 5, 6]), "Box 1",
                                         "Box 2", "Box 3", "Box 48"],
        f"o time cheio dos que ficam: confere as caixas, guarda os 5 na \"Magikarp 100\" e "
        f"depois traz das Box 1, 2, 3 e 48 ({falso.cliques} passadas)")
resultado, falso, visitadas = reabastecer(PADRAO, 0, conferir=False, vagas=())
confere(resultado == 1 and visitadas == ["Box 1"] and falso.cliques == 0,
        "o time encheu na Box 1: nem passa para a Box 2")
resultado, falso, visitadas = reabastecer(["Box 1", "Box 2", "Fazenda"] + PADRAO[3:], 0, True)
confere("incorreta" in resultado and visitadas == [] and falso.teclas == ["esc"],
        "sem a Box 3, na primeira vez: não mexe em nenhum Pokémon, fecha o PC e para")
resultado, falso, visitadas = reabastecer(["Box 1", "Box 2", "Fazenda"] + PADRAO[3:], 0, True,
                                          em_uso=fundo.EM_USO)
confere("incorreta" in resultado and falso.teclas == [],
        "parando com você no jogo: não aperta Esc (o PC fica aberto para você)")
falso = PCFalso(PADRAO, 0)
usar(falso)
try:
    confere(pc.reabastecer(lambda: None) is None and falso.teclas == [],
            "o PC não abriu: devolve None sem apertar nada")
finally:
    desfazer()


def depois_da_venda(mostrado, vagas):
    """O reabastecer logo depois de vender: `mostrado` é o que o time no PC mostra vazio a
    cada olhada. Devolve (trazidos, olhadas, segundos)."""
    relogio = [1000.0]
    falso = PCFalso(PADRAO, 0)
    usar(falso)
    pc.time = types.SimpleNamespace(sleep=lambda s: relogio.__setitem__(0, relogio[0] + s),
                                    time=lambda: relogio[0])
    olhadas = []

    def vagas_no_time(imagem):
        olhadas.append(1)
        return next(mostrado, [])
    pc.vagas_no_time = vagas_no_time
    # traz 1 se o time mostra vaga (sem clicar em nada)
    pc._trazer = lambda: (1 if vagas_no_time(None) else 0, True)
    try:
        return pc.reabastecer(lambda: falso.ver(), vagas=vagas), len(olhadas), relogio[0] - 1000
    finally:
        desfazer()


trazidos, olhadas, segundos = depois_da_venda(iter([[], [], [], [4], [4]]), [4])
confere(trazidos == 1 and olhadas == 6,
        f"logo depois da venda, o time no PC ainda mostra o slot 4 ocupado: espera ({segundos:.1f} "
        f"s) e traz quando ele aparece vazio")
trazidos, olhadas, segundos = depois_da_venda(iter([]), [4])
confere(trazidos == 0 and pc.ESPERAR_VAGA <= segundos < pc.ESPERAR_VAGA + 3,
        f"o slot vendido não aparece vazio: desiste depois de {segundos:.1f} s, sem mexer em nada")
trazidos, olhadas, segundos = depois_da_venda(iter([[4], [4]]), [4])
# sem esperar: só as duas olhadas (0,4 s cada) e o Esc que fecha o PC (0,8 s)
confere(trazidos == 1 and olhadas == 3 and segundos < 2,
        f"o slot vendido já aparece vazio: não espera ({segundos:.1f} s com o PC aberto)")


# guardar: do time para a caixa, com um PC de mentira que segura o Pokémon no cursor
class GuardarFalso:
    def __init__(self, time_, livres, magikarps=None, nao_pega=False, nao_solta=False):
        self.time = set(time_)  # slots do time ocupados
        self.livres = set(livres)  # espaços vazios da caixa
        self.magikarps = set(magikarps if magikarps is not None else time_)
        self.nao_pega, self.nao_solta = nao_pega, nao_solta
        self.segurado = self.mouse = None
        self.guardados = []
        self.posicoes_time = {pc.no_pc(pc.TIME[s], BOX[1]): s for s in pc.TIME}
        self.posicoes_caixa = {pc.no_pc(pc.CAIXA[i], BOX[1]): i for i in range(30)}

    def clicar(self, x, y):
        if (x, y) in self.posicoes_time:
            slot = self.posicoes_time[(x, y)]
            if self.segurado is None and slot in self.time and not self.nao_pega:
                self.time.discard(slot)
                self.segurado = slot
            elif self.segurado is not None and slot not in self.time:
                self.time.add(slot)  # devolvido ao time
                self.segurado = None
        elif (x, y) in self.posicoes_caixa:
            i = self.posicoes_caixa[(x, y)]
            assert i in self.livres, f"clicou num espaço ocupado da caixa: {i}"
            if self.segurado is not None and not self.nao_solta:
                self.livres.discard(i)
                self.guardados.append(self.segurado)
                self.segurado = None
        else:
            raise AssertionError(f"clique fora do time e da caixa: {(x, y)}")

    def texto(self, imagem, nome):
        if nome == "release":
            return self.segurado is not None
        if nome == "magikarp":
            return self.posicoes_time.get(self.mouse) in self.magikarps
        return True


def guardar_com(falso):
    salvos = {nome: getattr(pc, nome) for nome in ("_ver", "vagas_no_time", "livre", "_texto")}
    salvos_fundo = (fundo.mover, fundo.clicar_esquerdo, fundo.ver, fundo.tamanho)
    pc._ver = lambda: BOX[1]
    pc.vagas_no_time = lambda imagem: [s for s in range(2, 7) if s not in falso.time]
    pc.livre = lambda imagem, i: i in falso.livres
    pc._texto = falso.texto
    fundo.mover = lambda x, y: setattr(falso, "mouse", (x, y))
    fundo.clicar_esquerdo = falso.clicar
    fundo.ver = lambda: BOX[1]
    fundo.tamanho = lambda: (1920, 1009)
    pc.time = SEM_ESPERA
    try:
        return pc._guardar([2, 3, 4, 5, 6])
    finally:
        for nome, valor in salvos.items():
            setattr(pc, nome, valor)
        fundo.mover, fundo.clicar_esquerdo, fundo.ver, fundo.tamanho = salvos_fundo
        pc.time = originais[(pc, "time")]


falso = GuardarFalso([1, 2, 3, 4, 5, 6], livres=[0, 1, 12, 13, 14, 29])
confere(guardar_com(falso) == 5 and falso.guardados == [2, 3, 4, 5, 6] and falso.time == {1}
        and falso.livres == {29} and falso.segurado is None,
        "guarda os 5 nos espaços vazios da caixa, nunca o slot 1 (o Litwick)")
falso = GuardarFalso([1, 2, 3, 4, 5, 6], livres=[7, 8])
confere(guardar_com(falso) == 2 and falso.time == {1, 4, 5, 6},
        "a caixa enche: guarda o que cabe e para")
falso = GuardarFalso([1, 2, 3, 4, 5, 6], livres=range(30), magikarps=[2, 4, 5, 6])
confere(guardar_com(falso) == 4 and 3 in falso.time,
        "o slot 3 não mostra um Magikarp: fica no time")
falso = GuardarFalso([1, 2, 3], livres=range(30), nao_solta=True)
confere(guardar_com(falso) == 0 and falso.time == {1, 2, 3} and falso.segurado is None,
        "a caixa não aceita o Magikarp: devolve ao time e para")
falso = GuardarFalso([1, 2, 3], livres=range(30), nao_pega=True)
confere(guardar_com(falso) == 0 and falso.time == {1, 2, 3}, "o Magikarp não fica no cursor: para")


# trazer: da caixa para o time, clicando no Magikarp (fica no cursor) e no slot vazio do
# time; sem shift, que o jogo em foco solta sozinho (o /pc jogando, em 20/12/2026)
class TrazerFalso(GuardarFalso):
    def __init__(self, time_, ocupados, nao_solta=False):
        super().__init__(time_, livres=[])
        self.ocupados = set(ocupados)  # espaços da caixa com Magikarp
        self.nao_solta = nao_solta
        self.teclas = []

    def clicar(self, x, y):
        if (x, y) in self.posicoes_caixa:
            i = self.posicoes_caixa[(x, y)]
            if self.segurado is None and i in self.ocupados:
                self.ocupados.discard(i)
                self.segurado = ("caixa", i)
            elif self.segurado is not None and i not in self.ocupados:
                self.ocupados.add(i)  # devolvido à caixa
                self.segurado = None
        elif (x, y) in self.posicoes_time:
            slot = self.posicoes_time[(x, y)]
            assert slot not in self.time, f"soltou num slot ocupado do time: {slot}"
            if self.segurado is not None and not self.nao_solta:
                self.time.add(slot)
                self.segurado = None
        else:
            raise AssertionError(f"clique fora do time e da caixa: {(x, y)}")

    def texto(self, imagem, nome):
        if nome == "release":
            return self.segurado is not None
        if nome == "magikarp":
            return self.posicoes_caixa.get(self.mouse) in self.ocupados
        return True


def trazer_com(falso):
    salvos = {nome: getattr(pc, nome) for nome in ("_ver", "vagas_no_time", "ocupado",
                                                    "shiny", "_texto")}
    salvos_fundo = (fundo.mover, fundo.clicar_esquerdo, fundo.ver, fundo.tamanho,
                    fundo.apertar, fundo.soltar)
    pc._ver = lambda: BOX[1]
    pc.vagas_no_time = lambda imagem: [s for s in range(2, 7) if s not in falso.time]
    pc.ocupado = lambda imagem, i: i in falso.ocupados
    pc.shiny = lambda imagem, i: False
    pc._texto = falso.texto
    fundo.mover = lambda x, y: setattr(falso, "mouse", (x, y))
    fundo.clicar_esquerdo = falso.clicar
    fundo.ver = lambda: BOX[1]
    fundo.tamanho = lambda: (1920, 1009)
    fundo.apertar = fundo.soltar = lambda tecla: falso.teclas.append(tecla)
    pc.time = SEM_ESPERA
    try:
        return pc._trazer()
    finally:
        for nome, valor in salvos.items():
            setattr(pc, nome, valor)
        (fundo.mover, fundo.clicar_esquerdo, fundo.ver, fundo.tamanho, fundo.apertar,
         fundo.soltar) = salvos_fundo
        pc.time = originais[(pc, "time")]


falso = TrazerFalso([1, 3, 5], ocupados=[0, 1, 2, 7])
confere(trazer_com(falso) == (3, True) and falso.time == {1, 2, 3, 4, 5, 6}
        and falso.ocupados == {7} and falso.segurado is None and not falso.teclas,
        "traz 3 Magikarps para os slots vazios (2, 4 e 6) clicando e soltando, sem shift")
falso = TrazerFalso([1, 3, 4, 5, 6], ocupados=[4], nao_solta=True)
confere(trazer_com(falso) == (0, False) and falso.ocupados == {4} and falso.segurado is None,
        "o time não aceita: devolve o Magikarp ao mesmo espaço da caixa e para")
VAZIOS = [i for i in range(30) if pc.livre(Image.open(AMOSTRAS / "pc_caixa_nomeada_time_cheio.png")
                                           .convert("RGB"), i)]
confere(VAZIOS == [0, 1, 12, 13, 14, 20, 21, 22, 23, 29],
        f"os espaços vazios de uma caixa de verdade: {VAZIOS}")
confere(not any(pc.livre(BOX[1], i) is False and False for i in range(30))
        and [i for i in range(30) if pc.livre(BOX[1], i)] == list(range(30)),
        "uma caixa vazia de verdade: os 30 espaços vazios")


# ----- 3. o /pc e o PC ao lado das pastures -----

print("3. /pc primeiro, PC ao lado depois")


class Caminho:
    """O personagem de mentira: anota o que anda e o que acontece."""

    def __init__(self, comando_abre, lados_que_abrem, ve_4_ninhos=True):
        self.comando_abre, self.lados = comando_abre, lados_que_abrem
        self.ve_4 = ve_4_ninhos
        self.passos, self.comandos, self.cliques_direitos = [], 0, 0
        self.lado = None  # o PC na frente da mira

    def abrir_pelo_comando(self):
        self.comandos += 1
        return BOX[1] if self.comando_abre else None

    def andar(self, tecla, segundos):
        self.passos.append((tecla, round(segundos, 2)))

    def alinhar(self, indice):
        self.passos.append(("ninho", indice + 1))
        return True

    na_frente = False      # só vendendo: o PC está na frente do personagem
    home_funciona = True   # o /home pc leva para a frente do PC
    escritos = ()

    def clicar_direito(self):
        self.cliques_direitos += 1
        ultimo = self.passos[-1][0] if self.passos else None
        self.lado = {"d": "da direita", "a": "da esquerda"}.get(ultimo)
        if ultimo is None and self.na_frente:
            self.lado = "da frente"

    def escrever(self, texto):
        self.escritos.append(texto)
        if texto.startswith("/home") and self.home_funciona:
            self.na_frente = True

    def esperar_abrir(self, segundos=4):
        return BOX[1] if self.lado in self.lados else None


def bot_com(caminho, longe=False, vip=True):
    bot = coletor.Bot(False, vip=vip)
    bot.alinhar = caminho.alinhar
    bot.andar_de_lado = caminho.andar
    bot.fora_desde = time.time() if longe else None  # longe: fora das pastures (no spawn?)
    return bot


copias = (pc.abrir_pelo_comando, pc.esperar_abrir, fundo.clicar_direito, fundo.limpar_tela,
          fundo.motivo_para_esperar, fundo.ver, visao.achar_ninhos, fundo.tecla, fundo.escrever)
coletor.ESPERA_TELEPORTE = 0


def com_caminho(caminho, acao):
    pc.abrir_pelo_comando, pc.esperar_abrir = caminho.abrir_pelo_comando, caminho.esperar_abrir
    fundo.clicar_direito = caminho.clicar_direito
    if not isinstance(caminho.escritos, list):
        caminho.escritos = []
    fundo.tecla = lambda *a, **k: None
    fundo.escrever = caminho.escrever
    fundo.limpar_tela = lambda: True
    fundo.motivo_para_esperar = lambda: None
    fundo.ver = lambda: FECHADO
    visao.achar_ninhos = lambda imagem: [{}] * 4 if caminho.ve_4 else []
    try:
        return acao()
    finally:
        (pc.abrir_pelo_comando, pc.esperar_abrir, fundo.clicar_direito, fundo.limpar_tela,
         fundo.motivo_para_esperar, fundo.ver, visao.achar_ninhos, fundo.tecla,
         fundo.escrever) = copias


BLOCO = round(coletor.UM_BLOCO, 2)
caminho = Caminho(True, [])
bot = bot_com(caminho)
imagem = com_caminho(caminho, bot.abrir_pc)
confere(imagem is BOX[1] and bot.comando_pc is True and caminho.passos == [],
        "o /pc funciona (VIP): abre por ele e não anda")

caminho = Caminho(False, ["da direita", "da esquerda"])
bot = bot_com(caminho)
imagem = com_caminho(caminho, bot.abrir_pc)
confere(imagem is BOX[1] and caminho.passos == [("ninho", 4), ("d", BLOCO)]
        and bot.volta_do_pc == ("a", 3) and bot.pc_do_lado == "da direita",
        f"o /pc não abre: vai ao 4º ninho e anda 1 bloco até o PC da direita {caminho.passos}")
com_caminho(caminho, bot.voltar_do_pc)
confere(caminho.passos[-1] == ("a", BLOCO) and bot.volta_do_pc is None,
        "depois volta 1 bloco para a frente do 4º ninho")

caminho = Caminho(False, ["da esquerda"])
bot = bot_com(caminho)
imagem = com_caminho(caminho, bot.abrir_pc)
confere(imagem is BOX[1] and caminho.passos == [("ninho", 4), ("d", BLOCO), ("a", BLOCO),
                                                 ("ninho", 1), ("a", BLOCO)]
        and bot.pc_do_lado == "da esquerda" and bot.volta_do_pc == ("d", 0),
        f"o da direita não abre: volta e usa o da esquerda {caminho.passos}")
caminho.passos.clear()
com_caminho(caminho, lambda: (bot.voltar_do_pc(), bot.abrir_pc()))
confere(caminho.passos[:3] == [("d", BLOCO), ("ninho", 1), ("a", BLOCO)],
        f"da vez seguinte, vai direto ao da esquerda {caminho.passos[:3]}")

caminho = Caminho(False, [])
bot = bot_com(caminho)
com_caminho(caminho, bot.abrir_pc)
com_caminho(caminho, bot.abrir_pc)
confere(bot.comando_pc is False and caminho.comandos == 2, "2 vezes sem o /pc abrir: desiste dele")
caminho.comandos = 0
imagem = com_caminho(caminho, bot.abrir_pc)
confere(imagem is None and caminho.comandos == 0 and bot.volta_do_pc is None,
        "sem /pc e sem PC ao lado: nem tenta o /pc, e volta para os ninhos")

caminho = Caminho(False, ["da direita"])
bot = bot_com(caminho, longe=True)
imagem = com_caminho(caminho, bot.abrir_pc)
confere(imagem is None and caminho.passos == [] and bot.falhas_do_comando == 0,
        "fora das pastures (no spawn?): não anda atrás do PC, e o /pc que não abre não "
        "conta para desistir dele (o servidor pode estar reiniciando)")

caminho = Caminho(True, ["da direita"])
bot = bot_com(caminho, vip=False)
imagem = com_caminho(caminho, bot.abrir_pc)
confere(imagem is BOX[1] and caminho.comandos == 0
        and caminho.passos == [("ninho", 4), ("d", BLOCO)],
        f"sem VIP: nem tenta o /pc, vai direto ao PC ao lado das pastures {caminho.passos}")


def reabastecer_sem_vip(vezes=2, caminho=None, bot=None, **como):
    """O reabastecer sem VIP: devolve se tentou abrir o PC (o pc.reabastecer de mentira)."""
    caminho = caminho or Caminho(True, ["da direita", "da frente"])
    caminho.na_frente = como.get("na_frente", caminho.na_frente)
    caminho.home_funciona = como.get("home_funciona", caminho.home_funciona)
    if bot is None:
        bot = bot_com(caminho, vip=False, longe=como.get("longe", False))
        bot.so_vender = como.get("so_vender", False)
        bot.jogou_em = bot.esperar_desde = 0.0  # ninguém no jogo há muito tempo
    abriu = []
    copia = pc.reabastecer
    pc.reabastecer = lambda abrir, **k: abriu.append(abrir()) or 0
    try:
        for _ in range(vezes):
            com_caminho(caminho, bot.reabastecer)
    finally:
        pc.reabastecer = copia
    return abriu, caminho, bot


# só vendendo sem VIP: o personagem fica parado de frente para o PC
abriu, caminho, bot = reabastecer_sem_vip(so_vender=True, na_frente=True)
confere(abriu == [BOX[1], BOX[1]] and caminho.comandos == 0 and caminho.passos == []
        and caminho.escritos == [] and caminho.cliques_direitos == 2,
        "sem VIP e só vendendo: abre o PC da frente com o botão direito, sem /pc, sem andar "
        "e sem /home")
# mandado para o spawn: o PC da frente não abre; o /home pc põe o personagem na frente dele
abriu, caminho, bot = reabastecer_sem_vip(vezes=1, so_vender=True, na_frente=False)
confere(abriu == [BOX[1]] and caminho.escritos == ["/home pc"] and caminho.passos == [],
        f"no spawn, só vendendo sem VIP: o PC não abre, usa o /home pc e abre "
        f"{caminho.escritos}")
# o /home pc não leva ao PC (o servidor acabou de reiniciar, ou não tem a home): um /home
# por ida ao PC, no máximo 1 a cada 90 s
abriu, caminho, bot = reabastecer_sem_vip(vezes=1, so_vender=True, na_frente=False,
                                          home_funciona=False)
primeira = (list(abriu), list(caminho.escritos))
abriu, caminho, bot = reabastecer_sem_vip(vezes=2, caminho=caminho, bot=bot)
segunda = list(caminho.escritos)
bot.ultima_ida_ao_pc -= coletor.VOLTAR_A_CADA + 1
reabastecer_sem_vip(vezes=1, caminho=caminho, bot=bot)
confere(primeira == ([None], ["/home pc"]) and abriu == [None, None]
        and segunda == ["/home pc"] and caminho.escritos == ["/home pc", "/home pc"],
        f"o /home pc que não funciona: um na hora, nada nas idas seguintes antes de 90 s, "
        f"outro depois {caminho.escritos}")
# você jogou há pouco: o personagem longe do PC pode ser de propósito
caminho = Caminho(True, [])
bot = bot_com(caminho, vip=False)
bot.so_vender = True
bot.jogou_em = time.time() - 60
abriu, caminho, bot = reabastecer_sem_vip(vezes=1, caminho=caminho, bot=bot, na_frente=False)
confere(abriu == [None] and caminho.escritos == [],
        "você jogou há 1 min: o PC da frente não abre, e o bot não usa o /home pc")
# o nome da home do PC, mudado no painel
caminho = Caminho(True, ["da frente"])
bot = bot_com(caminho, vip=False)
bot.so_vender, bot.home_pc = True, "maquina"
bot.jogou_em = bot.esperar_desde = 0.0
abriu, caminho, bot = reabastecer_sem_vip(vezes=1, caminho=caminho, bot=bot, na_frente=False)
confere(abriu == [BOX[1]] and caminho.escritos == ["/home maquina"],
        f"com a home do PC chamada \"maquina\": {caminho.escritos}")
confere([coletor.nome_de_home(t, "breed") for t in
         ("fazenda", "/home fazenda", " home Fazenda ", "", None, "/home", "a b")]
        == ["fazenda", "fazenda", "Fazenda", "breed", "breed", "breed", "a"],
        "o nome da home escrito no painel: aceita \"/home nome\"; vazio, o padrão")
# VIP e só vendendo: o /pc, como antes (sem clicar no que está na frente)
caminho = Caminho(True, [])
caminho.na_frente = True
bot = bot_com(caminho)
bot.so_vender = True
imagem = com_caminho(caminho, bot.abrir_pc)
confere(imagem is BOX[1] and caminho.comandos == 1 and caminho.cliques_direitos == 0,
        "VIP e só vendendo: abre pelo /pc, sem clicar no PC da frente")

# o modo desenvolvedor: cada ação na hora
caminho = Caminho(True, [])
bot = bot_com(caminho, vip=False)
bot.so_vender = True
bot.jogou_em = time.time()  # você acabou de jogar: o pedido vale mesmo assim
com_caminho(caminho, lambda: bot.atender("home_pc"))
confere(caminho.escritos == ["/home pc"], "modo desenvolvedor: /home do PC na hora, mesmo "
        "com você no jogo há pouco")
bot.vendedor.proxima = time.time() + 100
bot.proxima_coleta = bot.proximo_olhar = bot.proxima_carteira = time.time() + 100
bot.ultima_volta = bot.ultima_ida_ao_pc = time.time()
com_caminho(caminho, lambda: bot.atender("esperas"))
agora = time.time()
confere(bot.vendedor.proxima <= agora and bot.proxima_coleta == bot.proximo_olhar == 0
        and bot.proxima_carteira == 0 and not bot.jogou_ha_pouco() and bot.ultima_volta == 0
        and bot.ida_ao_pc_agora and bot.ligou_em > agora - 60,
        "modo desenvolvedor: zerar as esperas (sem mudar a hora em que ligou)")
bot.pedir("olhar")
bot.pedir("pc")
confere(list(bot.pedidos) == ["olhar", "pc"], "os pedidos ficam na fila, em ordem")
abriu, caminho, bot = reabastecer_sem_vip(longe=True)
confere(abriu == [] and caminho.comandos == 0 and caminho.passos == [],
        "sem VIP e fora das pastures: também não abre o PC")
abriu, caminho, bot = reabastecer_sem_vip()
confere(len(abriu) == 2 and caminho.comandos == 0 and ("d", BLOCO) in caminho.passos,
        "sem VIP, nas pastures: abre o PC ao lado delas a cada venda")

caminho = Caminho(False, ["da direita"])
bot = bot_com(caminho)
bot.so_vender = True
com_caminho(caminho, bot.abrir_pc)
imagem = com_caminho(caminho, bot.abrir_pc)
confere(imagem is None and caminho.passos == [] and caminho.comandos == 2
        and bot.comando_pc is None,
        "só vender: o PC só pelo /pc, sem andar; o /pc que não abre não faz desistir dele")

caminho = Caminho(False, ["da direita"], ve_4_ninhos=False)
bot = bot_com(caminho)
com_caminho(caminho, bot.abrir_pc)
com_caminho(caminho, bot.voltar_do_pc)
confere(caminho.passos[-2:] == [("a", BLOCO), ("a", BLOCO)],
        "de volta ao 4º ninho sem ver os 4: anda mais um bloco para o meio")


# o time cheio dos que ficam (100%, shiny, HA): guarda na caixa de guardar e traz outros
print("3b. o time cheio dos que ficam")
bipes = []  # as notificações do Windows (eram bipes até a v5.2)


def notificar(titulo, texto, aba=None):
    bipes.append(titulo)


try:
    bot = coletor.Bot(False, caixas=SUAS, notificar=notificar)
    chamadas = []
    trazer = [4]
    bot.reabastecer = lambda guardar=(): chamadas.append(list(guardar)) or trazer[0]
    bot.vendedor.ficam = {2: "100%", 3: "shiny", 4: "HA", 6: "100%"}
    bot.time_cheio()
    confere(chamadas == [[2, 3, 4, 6]] and not bipes and bot.guardar_depois == 0,
            "guarda os que ficam (os slots 2, 3, 4 e 6; o 5, não lido, fica) e traz outros, "
            "sem notificação")
    trazer[0] = 0
    bot.time_cheio()
    bot.time_cheio()
    confere(chamadas == [[2, 3, 4, 6]] * 2 and len(bipes) == 1
            and bot.guardar_depois > time.time() + coletor.GUARDAR_DE_NOVO - 5,
            "sem conseguir trocar (a caixa cheia?): avisa uma vez, com notificação, e só tenta de novo "
            f"em {coletor.GUARDAR_DE_NOVO // 60} min, não a cada venda")
    bot = coletor.Bot(False, notificar=notificar)
    bot.reabastecer = lambda guardar=(): chamadas.append(list(guardar)) or 4
    bot.vendedor.ficam = {2: "100%"}
    chamadas.clear()
    bipes.clear()
    bot.time_cheio()
    bot.time_cheio()
    confere(chamadas == [] and len(bipes) == 1,
            "sem caixa de guardar no painel: não abre o PC, avisa uma vez com notificação")
finally:
    pass

# só vendendo: avisa uma vez quando os Magikarps das caixas dão para menos de 30 min; de
# novo só depois de as caixas serem enchidas. Coletando os ovos, nunca
avisos = []
bot = coletor.Bot(False, so_vender=True, notificar=lambda t, x, aba=None: avisos.append(x))
pc.estoque.clear()
pc.estoque.update({1: 0, 2: 9})
bot.conferir_estoque()  # a Box 3 ainda não contada: nada
pc.estoque[3] = 0
bot.conferir_estoque()
bot.conferir_estoque()
pc.estoque[3] = 30
bot.conferir_estoque()  # enchida
pc.estoque.update({2: 0, 3: 0})
bot.conferir_estoque()
coletando = coletor.Bot(False, notificar=lambda t, x, aba=None: avisos.append("coletando"))
coletando.conferir_estoque()
pc.estoque.clear()
confere(len(avisos) == 2 and "uns 9" in avisos[0] and "Acabaram" in avisos[1],
        f"só vendendo, os Magikarps acabando: avisa uma vez, e de novo depois de enchidas; "
        f"coletando, não ({avisos})")


# ----- 4. o ninho da mira -----

print("4. o ninho da mira")
mao = Image.open(AMOSTRAS / "ninho_na_mira_mao.png").convert("RGB")
na_mira = visao.ninho_na_mira(mao)
confere(visao.achar_ninhos(mao) == [] and na_mira is not None and not na_mira["ovo"],
        "a mão cobre o 4º ninho: ainda vê que o 1º (na mira) ficou sem ovo")
com_ovo = Image.open(PASTA / "amostra_mundo3.png").convert("RGB")
na_mira = visao.ninho_na_mira(com_ovo)
confere(na_mira is not None and na_mira["ovo"], "ninho com ovo na mira")
lanterna = Image.open(PASTA / "amostra_lanterna.png").convert("RGB")
confere(visao.ninho_na_mira(lanterna) is None,
        "mira entre dois ninhos, sobre um chão cor de palha: nenhum ninho na mira")


def agachado(nome):
    """Uma imagem da caixa-preta (960x505, a metade da área do jogo), no tamanho do jogo."""
    imagem = Image.open(AMOSTRAS / nome).convert("RGB")
    return imagem.resize((1920, 1010)).crop((0, 0, 1920, 1009))


# agachado, de perto, logo antes do clique: a palha dos ninhos vizinhos se emenda (a
# visão de antes via uma mancha larga demais, sem ninho na mira) e o ovo fica embaixo da
# mira; o que houve depois do clique diz se havia ovo
for nome, havia in (("mira_agachado_ovo.png", True), ("mira_agachado_ovo_chat.png", True),
                    ("mira_agachado_ovo_longe.png", True), ("mira_agachado_vazio.png", False)):
    na_mira = visao.ninho_na_mira(agachado(nome))
    confere(na_mira is not None and na_mira["ovo"] == havia,
            f"agachado, de perto ({nome}): {'com' if havia else 'sem'} ovo na mira, como "
            f"o clique mostrou ({na_mira and na_mira['ovo']})")

# agachado, sem ver os 4 ninhos (a câmera virada): na 2ª rodada assim, o /home breed
voltas = []


def rodada_perdida(bot):
    copias = (fundo.limpar_tela, fundo.tecla, fundo.ver, visao.achar_ninhos)
    fundo.limpar_tela, fundo.tecla, fundo.ver = (lambda: True), (lambda *a, **k: None), (lambda: FECHADO)
    visao.achar_ninhos = lambda imagem: [{"x": 700 + 170 * i, "y": 560, "ovo": True}
                                         for i in range(4)]
    try:
        return bot.rodada()
    finally:
        fundo.limpar_tela, fundo.tecla, fundo.ver, visao.achar_ninhos = copias


bot = coletor.Bot(False)
tentativas = []
bot.alinhar = lambda i, ninhos=None: tentativas.append(i)  # devolve None: nem viu os 4 ninhos
bot.voltar = lambda: voltas.append(1) or (None, [])
bot.esperar = lambda s: None
bot.vendedor.proxima = time.time() + 3600
bot.jogou_em = bot.ligou_em = bot.esperar_desde = 0.0
rodada_perdida(bot)
confere(len(tentativas) == 1 and voltas == [],
        "agachado, não vê os 4 ninhos: desiste dos outros ninhos nesta rodada")
rodada_perdida(bot)
confere(voltas == [1], f"na 2ª rodada assim, usa o {coletor.VOLTAR}")
bot.jogou_em = time.time() - 60
rodada_perdida(bot)
rodada_perdida(bot)
confere(voltas == [1], f"você jogou há 1 min: não usa o {coletor.VOLTAR} (pode estar mexendo nele)")

ao_lado = Image.open(AMOSTRAS / "pc_ao_lado.png").convert("RGB")
ninhos = visao.achar_ninhos(ao_lado)
confere(len(ninhos) == 4 and abs(ninhos[3]["x"] - visao.centro_da_mira(*ao_lado.size)[0]) < 20,
        "na frente do 4º ninho, com o PC ao lado, vê os 4 ninhos")


# ----- 5. as contas -----

print("5. contas do painel")
pasta = Path(tempfile.mkdtemp(prefix="teste_contas_"))
vendas_reais, sessoes_reais = vendedor.ARQUIVO_VENDAS, vendedor.ARQUIVO_SESSOES
vendedor.ARQUIVO_VENDAS = pasta / "vendas.csv"
vendedor.ARQUIVO_SESSOES = pasta / "sessoes.csv"
try:
    agora = time.time()

    def linha(segundos_atras, preco):
        quando = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(agora - segundos_atras))
        return f"{quando},2,90,{preco}\n"
    vendedor.ARQUIVO_VENDAS.write_text("quando,slot,ivs,preco\n" + linha(7200, 100)
                                       + linha(1800, 200) + linha(60, 300), encoding="utf-8")
    contas = vendedor.Contas()
    contas.atualizar()
    confere((len(contas.vendas), contas.total) == (3, 600), "lê o vendas.csv: 3 vendas, 600")
    confere(contas.desde(agora - 3600) == (2, 500), "última hora: 2 vendas, 500")
    with vendedor.ARQUIVO_VENDAS.open("a", encoding="utf-8") as f:
        f.write(linha(10, 400)[:12])  # uma venda sendo escrita
    contas.atualizar()
    confere(contas.total == 600, "uma linha pela metade fica para depois")
    with vendedor.ARQUIVO_VENDAS.open("a", encoding="utf-8") as f:
        f.write(linha(10, 400)[12:])
    contas.atualizar()
    confere((len(contas.vendas), contas.total) == (4, 1000), "terminada a linha, ela conta")
    vendedor.ARQUIVO_VENDAS.write_text("quando,slot,ivs,preco\n" + linha(30, 50), encoding="utf-8")
    contas.atualizar()
    confere((len(contas.vendas), contas.total) == (1, 50), "o arquivo trocado: lê tudo de novo")

    vendedor.registrar_sessao(agora - 7200, agora - 3600, 28, 280476, 12)
    vendedor.registrar_sessao(agora - 1800, agora - 60, 14, 140238, 5)
    sessoes = vendedor.sessoes()
    confere(len(sessoes) == 2 and sessoes[-1]["moedas"] == 140238 and sessoes[0]["ovos"] == 12,
            "sessoes.csv: anota e lê as vezes que o bot ficou ligado")
finally:
    vendedor.ARQUIVO_VENDAS, vendedor.ARQUIVO_SESSOES = vendas_reais, sessoes_reais

confere(painel._moedas(5061357) == "5.061.357" and painel._vendas(1) == "1 venda"
        and painel._vendas(12) == "12 vendas", "números: 5.061.357, 1 venda, 12 vendas")

# quantos Magikarps a caixa aberta tem (imagens de verdade), e o texto do painel
contas = {nome: pc.contar(Image.open(AMOSTRAS / f"{nome}.png").convert("RGB"))
          for nome in ("pc_box1", "pc_magikarp", "pc_magikarp_pt", "pc_time_cheio")}
confere(contas == {"pc_box1": 0, "pc_magikarp": 21, "pc_magikarp_pt": 21,
                   "pc_time_cheio": 20},
        f"os Magikarps contados na caixa aberta, em imagens de verdade ({contas})")
falso = types.SimpleNamespace(caixas=pc.Caixas(ativas=(1, 2, 3)))
pc.estoque.clear()
sem_contar = painel.Painel._texto_estoque(falso)
pc.estoque.update({1: 0, 2: 183, 3: 30})
todas = painel.Painel._texto_estoque(falso)
pc.estoque.clear()
pc.estoque.update({2: 12})
parte = painel.Painel._texto_estoque(falso)
pc.estoque.clear()
pc.estoque.update({1: 0, 2: 0, 3: 0})
vazias = painel.Painel._texto_estoque(falso)
pc.estoque.clear()
confere("conto quando" in sem_contar and "uns 213 Magikarps" in todas
        and "7 h 24 min" in todas and "pelo menos 12" in parte and "acabaram" in vazias,
        f"o painel: {sem_contar!r} / {todas!r} / {parte!r} / {vazias!r}")

print()
print("TUDO CERTO" if not falhas else f"{len(falhas)} FALHA(S)")
sys.exit(1 if falhas else 0)
