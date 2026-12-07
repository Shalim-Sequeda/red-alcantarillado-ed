"""
Modelo: Hidrología - Método Racional y escenarios de precipitación.
Asignatura: Estructuras de Datos - Ciudad Bicentenario
"""


# Escenarios de Precipitación (directamente del DataSet)

PRECIPITATION_SCENARIOS = {
    1: {"intensity_mmh": 0,   "label": "Tiempo seco",      "condition": "Dry weather"},
    2: {"intensity_mmh": 10,  "label": "Lluvia ligera",    "condition": "Light rain"},
    3: {"intensity_mmh": 30,  "label": "Lluvia moderada",  "condition": "Moderate rain"},
    4: {"intensity_mmh": 60,  "label": "Lluvia fuerte",    "condition": "Heavy rain"},
    5: {"intensity_mmh": 100, "label": "Lluvia extrema",   "condition": "Extreme rain"},
}

# Parámetros de la cuenca de drenaje (DataSet: hoja "Drainage Basin")

RUNOFF_COEFFICIENT = 0.75   # C  - coeficiente de escorrentía
DRAINAGE_AREA_HA = 388.0    # A  - área total de la cuenca (hectáreas)

# IDs de los nodos fuente (inflow)
SOURCE_NODES = ["1", "6", "9", "17", "18", "19", "20", "27"]

# ID del nodo sumidero (outflow)
SINK_NODE = "31"

# Área asignada por defecto a cada nodo fuente (reparto uniforme)
AREA_PER_SOURCE_HA = DRAINAGE_AREA_HA / len(SOURCE_NODES)  # 48.5 ha cada uno


# Función principal: Método Racional

def rational_method(C: float, I_mmh: float, A_ha: float) -> float:
    """
    Calcula el caudal de escorrentía pluvial por el Método Racional.

    Fórmula:
        Q = 0.00278 * C * I * A

    Parámetros:
        C     : Coeficiente de escorrentía (adimensional, 0 < C <= 1).
        I_mmh : Intensidad de precipitación (mm/h).
        A_ha  : Área de drenaje (hectáreas).

    Retorna:
        Q (m³/s) : Caudal de escorrentía superficial.
    """
    return 0.00278 * C * I_mmh * A_ha


def inflow_per_source(scenario: int, area_ha: float = AREA_PER_SOURCE_HA) -> float:
    """
    Calcula el caudal de entrada para UN nodo fuente en el escenario dado.

    Parámetros:
        scenario : Número de escenario (1 a 5).
        area_ha  : Área de drenaje asignada a este nodo fuente (ha).

    Retorna:
        Q (m³/s) por nodo fuente.
    """
    if scenario not in PRECIPITATION_SCENARIOS:
        raise ValueError(f"Escenario {scenario} no válido. Use 1 a 5.")
    I = PRECIPITATION_SCENARIOS[scenario]["intensity_mmh"]
    return rational_method(RUNOFF_COEFFICIENT, I, area_ha)


def all_inflows(scenario: int) -> dict:
    """
    Retorna un diccionario {node_id: Q (m³/s)} para todos los nodos fuente
    usando el área uniforme por defecto.
    """
    q = inflow_per_source(scenario)
    return {node_id: q for node_id in SOURCE_NODES}


def scenario_summary(scenario: int) -> str:
    """Retorna una descripción textual del escenario y el caudal estimado."""
    info = PRECIPITATION_SCENARIOS[scenario]
    q = inflow_per_source(scenario)
    total_q = q * len(SOURCE_NODES)
    return (
        f"Escenario {scenario}: {info['label']} ({info['condition']})\n"
        f"  Intensidad     : {info['intensity_mmh']} mm/h\n"
        f"  C              : {RUNOFF_COEFFICIENT}\n"
        f"  Área por fuente: {AREA_PER_SOURCE_HA:.2f} ha\n"
        f"  Q por fuente   : {q:.6f} m³/s\n"
        f"  Q total (8 src): {total_q:.6f} m³/s\n"
    )


# Para inspección rápida
if __name__ == "__main__":
    for sc in range(1, 6):
        print(scenario_summary(sc))
        print("-" * 50)
