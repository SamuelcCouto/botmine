"""Decide o que pode ser vendido no /sts.

Na dúvida, não vende: qualquer dado que não tenha sido lido bloqueia a venda.
"""


def pode_vender(slot, especie, ivs, shiny, vender_100=False, ha=False):
    """slot: posição na party (1 a 6). ivs: porcentagem. shiny e ha (a habilidade
    oculta): True/False, None se não foi lido.

    vender_100: a opção do painel de vender também os Magikarps com IVs 100%
    (desmarcada, ficam no time). Shiny e HA nunca são vendidos.
    """
    if slot == 1:  # Litwick, que acelera o choco
        return False
    if especie != "Magikarp":
        return False
    if ivs is None or not 0 <= ivs <= 100 or (ivs == 100 and not vender_100):
        return False
    return shiny is False and ha is False


def motivo_para_ficar(ivs, shiny, ha, vender_100=False):
    """Por que um Magikarp lido por inteiro fica no time: "shiny", "HA" ou "100%"; None
    se ele pode ser vendido ou se algum dado não foi lido (aí o bot não sabe)."""
    if ivs is None or shiny is None or ha is None or not 0 <= ivs <= 100:
        return None
    if shiny:
        return "shiny"
    if ha:
        return "HA"
    if ivs == 100 and not vender_100:
        return "100%"
    return None
