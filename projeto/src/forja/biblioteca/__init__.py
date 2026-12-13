"""Blocos prontos: fixadores métricos, placas, rasgos, grades e padrões de laboratório óptico."""
from .blocos import (CAGE_30MM, GRADE_IMPERIAL, GRADE_METRICA, POSTE_MEIA_POL, arredondar_verticais,
                     bloco, em, grade, placa, rasgo)
from .fixadores import (PARAFUSOS, Parafuso, alojamento_porca, furo_cabeca, furo_inserto, furo_passante,
                        parafuso, profundidade_cabeca)

__all__ = [
    "bloco", "placa", "arredondar_verticais", "rasgo", "grade", "em",
    "GRADE_METRICA", "GRADE_IMPERIAL", "POSTE_MEIA_POL", "CAGE_30MM",
    "PARAFUSOS", "Parafuso", "parafuso", "furo_passante", "furo_cabeca", "profundidade_cabeca",
    "alojamento_porca", "furo_inserto",
]
