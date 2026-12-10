# Integrantes del proyecto
# Shalim Rafael Sequeda Viloria | Código: 0221910037
# José Fernando Sierra Guevara | Código: 0222220042
"""Cálculo de escorrentía con el método racional."""


def rational_method(C: float, I_mmh: float, A_ha: float) -> float:
    """Calcula el caudal en m³/s a partir de coeficiente, lluvia y área."""
    return 0.00278 * C * I_mmh * A_ha
