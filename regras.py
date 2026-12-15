"""Decide o que pode ser vendido no /sts.

Na dúvida, não vende: qualquer dado que não tenha sido lido bloqueia a venda.
"""


def pode_vender(slot, especie, ivs, shiny):
    """slot: posição na party (1 a 6). ivs: porcentagem. shiny: True/False."""
    if slot == 1:  # Litwick, que acelera o choco
        return False
    if especie != "Magikarp":
        return False
    if ivs is None or not 0 <= ivs < 100:
        return False
    return shiny is False
