"""Decide o que pode ser vendido no /sts.

Na dúvida, não vende: qualquer dado que não tenha sido lido bloqueia a venda.
"""


def pode_vender(slot, especie, ivs, shiny, vender_100=False):
    """slot: posição na party (1 a 6). ivs: porcentagem. shiny: True/False.

    vender_100: a opção do painel de vender também os Magikarps com IVs 100%
    (desmarcada, ficam no time). Shiny nunca é vendido.
    """
    if slot == 1:  # Litwick, que acelera o choco
        return False
    if especie != "Magikarp":
        return False
    if ivs is None or not 0 <= ivs <= 100 or (ivs == 100 and not vender_100):
        return False
    return shiny is False
