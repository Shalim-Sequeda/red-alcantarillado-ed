# Integrantes del proyecto
# Shalim Rafael Sequeda Viloria | Código: 0221910037
# José Fernando Sierra Guevara | Código: 0222220042
"""
Modelo: Nodo / Pozo de Inspección (manhole).
Representa un punto de la red: fuente pluvial, sumidero PTAR o pozo de inspección.
Incorpora geometría física de la cámara de inspección (norma RAS 2000).
"""

import math


class Node:
    """
    Representa un pozo de inspección en la red de alcantarillado.

    Atributos Físicos de la Cámara (Ingeniería Sanitaria):
        chamber_diameter : Diámetro interno del pozo (1.20 m estándar).
        chamber_depth    : Profundidad útil de la cámara (2.00 m estándar).
        chamber_area     : Área de la sección transversal circular (m²).
        max_storage      : Volumen máximo de amortiguamiento antes de desborde a rasante (m³).

    Atributos de Dinámica Hidráulica:
        storage          : Volumen de agua actualmente represado/almacenado (m³).
        overflow         : Volumen acumulado de agua desbordada a la superficie/calle (m³).
        inflow_current   : Caudal instantáneo entrante (m³/s).
        outflow_current  : Caudal instantáneo saliente (m³/s).
    """

    # Parámetros geométricos normativos de pozo de inspección
    CHAMBER_DIAMETER = 1.20   # metros
    CHAMBER_DEPTH = 2.00      # metros
    CHAMBER_AREA = math.pi * ((CHAMBER_DIAMETER / 2.0) ** 2)       # ~1.131 m²
    MAX_STORAGE = CHAMBER_AREA * CHAMBER_DEPTH                     # ~2.262 m³

    def __init__(self, node_id, x=0.0, y=0.0, is_source=False, is_sink=False):
        # Normalizar el ID siempre a string para consistencia en el HashMap
        self.node_id = str(node_id)
        self.x = float(x)
        self.y = float(y)
        self.is_source = is_source
        self.is_sink = is_sink

        # Capacidad física de la cámara
        self.max_storage = self.MAX_STORAGE

        # Estado dinámico (actualizado por el simulador)
        self.storage = 0.0          # Volumen de agua almacenado en la cámara (m³)
        self.overflow = 0.0         # Volumen total desbordado a superficie (m³)
        self.instant_overflow = 0.0 # Caudal de desborde instantáneo en el tick (m³/s)
        self.inflow_current = 0.0   # Caudal entrante en el tick actual (m³/s)
        self.outflow_current = 0.0  # Caudal saliente en el tick actual (m³/s)

        # Listas de adyacencia (asignadas por el Grafo)
        self.adj_out = []  # Lista de PipeEdge salientes
        self.adj_in = []   # Lista de PipeEdge entrantes

    def reset_state(self):
        """Reinicia el estado dinámico para comenzar una nueva simulación."""
        self.storage = 0.0
        self.overflow = 0.0
        self.instant_overflow = 0.0
        self.inflow_current = 0.0
        self.outflow_current = 0.0

    def water_level(self) -> float:
        """Retorna el tirante / nivel de agua en la cámara en metros (0.0 a 2.0 m)."""
        if self.CHAMBER_AREA <= 0:
            return 0.0
        return min(self.CHAMBER_DEPTH, self.storage / self.CHAMBER_AREA)

    def fill_percentage(self) -> float:
        """Retorna el porcentaje de llenado de la cámara útil (0.0% a 100.0%)."""
        if self.max_storage <= 0:
            return 0.0
        return min(100.0, (self.storage / self.max_storage) * 100.0)

    def tipo(self) -> str:
        """Retorna una etiqueta descriptiva del tipo de pozo."""
        if self.is_source and self.is_sink:
            return "Fuente-Sumidero"
        if self.is_source:
            return "Fuente pluvial"
        if self.is_sink:
            return "Sumidero PTAR"
        return "Pozo intermedio"

    def __repr__(self):
        return (
            f"Node(id={self.node_id!r}, tipo={self.tipo()}, "
            f"nivel={self.water_level():.2f}m ({self.fill_percentage():.1f}%), "
            f"storage={self.storage:.3f}m³, overflow={self.overflow:.3f}m³)"
        )

    def __eq__(self, other):
        if isinstance(other, Node):
            return self.node_id == other.node_id
        return False

    def __hash__(self):
        return hash(self.node_id)
