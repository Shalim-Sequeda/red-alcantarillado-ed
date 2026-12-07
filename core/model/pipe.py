"""
Modelo: Tubería / Arista Dirigida (Pipe).
Representa un tramo de tubería entre dos pozos de inspección.
Asignatura: Estructuras de Datos - Ciudad Bicentenario
"""

import math
from typing import ClassVar


class Pipe:
    """
    Representa una tubería de la red de alcantarillado.

    Atributos fijos (geométricos/hidráulicos):
        pipe_id    : Identificador único (ej: 'P1', 'P30').
        from_node  : ID del nodo origen.
        to_node    : ID del nodo destino.
        diameter   : Diámetro interior (m).
        length     : Longitud del tramo (m).
        n_manning  : Coeficiente de rugosidad Manning (adimensional, default 0.015).
        slope      : Pendiente hidráulica S (m/m, default 0.01).
        q_max      : Capacidad máxima de flujo calculada por Manning (m³/s).

    Estado dinámico (actualizado en cada tick de simulación):
        q_current  : Caudal actual fluyendo en la tubería (m³/s).
        utilization: Porcentaje de uso = q_current / q_max * 100.
        transit_buffer: Cola FIFO de paquetes de agua en tránsito.
        transit_steps : Número de ticks que tarda el agua en cruzar la tubería.
    """

    # Velocidad de referencia para cálculo de tránsito (m/s)
    # Se puede sobreescribir por tubería si se conoce la velocidad real de Manning.
    DEFAULT_VELOCITY = 1.0  # m/s

    # Semáforo de colores según porcentaje de utilización
    COLORS: ClassVar[dict] = {
        "verde":       (0.0,  25.0,  "#2ECC71"),
        "amarillo":    (25.0, 50.0,  "#F1C40F"),
        "naranja":     (50.0, 75.0,  "#E67E22"),
        "rojo":        (75.0, 100.0, "#E74C3C"),
        "rojo_oscuro": (100.0, float("inf"), "#880E4F"),
    }

    def __init__(self, pipe_id, from_node_id, to_node_id,
                 diameter_m, length_m, n_manning=0.015, slope=0.01, q_max=None):
        self.pipe_id = pipe_id
        self.from_node = str(from_node_id)
        self.to_node = str(to_node_id)
        self.diameter = float(diameter_m)
        self.length = float(length_m)
        self.n_manning = float(n_manning)
        self.slope = float(slope)
        if not all(math.isfinite(x) and x > 0 for x in (self.diameter, self.length, self.n_manning, self.slope)):
            raise ValueError(f"Valores hidráulicos inválidos en {pipe_id}")

        # Calcular capacidad máxima por Manning a sección llena
        self.q_max = self._calc_q_max() if q_max is None else float(q_max)
        if not all(math.isfinite(x) and x > 0 for x in (self.diameter, self.length, self.n_manning, self.slope, self.q_max)):
            raise ValueError(f"Valores hidráulicos inválidos en {pipe_id}")

        # Calcular velocidad de Manning (para tránsito más preciso)
        self.velocity = self._calc_velocity()

        # Número de ticks de simulación (dt=60s) para cruzar la tubería
        self.transit_steps = max(1, math.ceil(self.length / (self.velocity * 60.0)))

        # Estado dinámico
        self.q_current = 0.0           # Caudal en la tubería este tick (m³/s)
        self.utilization = 0.0         # Porcentaje de uso (0-100+)
        self.demand = 0.0
        # Buffer FIFO de paquetes en tránsito: lista de [caudal_parcial, ...]
        # Cada posición representa un tick de retardo pendiente.
        self.transit_buffer = [0.0] * self.transit_steps

    # Hidráulica

    def _calc_q_max(self):
        """
        Capacidad máxima a sección llena, ecuación de Manning:
        Q = (1/n) * A * Rh^(2/3) * S^(1/2)
        donde A = pi*D²/4 y Rh = D/4 (sección circular completa).
        """
        A = math.pi * self.diameter ** 2 / 4.0
        Rh = self.diameter / 4.0
        return (1.0 / self.n_manning) * A * (Rh ** (2.0 / 3.0)) * (self.slope ** 0.5)

    def _calc_velocity(self):
        """
        Velocidad media de flujo a sección llena (Manning):
        V = (1/n) * Rh^(2/3) * S^(1/2)
        """
        Rh = self.diameter / 4.0
        return (1.0 / self.n_manning) * (Rh ** (2.0 / 3.0)) * (self.slope ** 0.5)

    # Estado dinámico

    def inject(self, q_in):
        """
        Inyecta caudal q_in (m³/s) en el inicio de la tubería.
        Se registra en la primera posición del buffer de tránsito.
        El caudal se limita a q_max; el exceso se retorna al nodo origen.
        Retorna el caudal efectivamente aceptado.
        """
        accepted = min(q_in, self.q_max)
        self.transit_buffer[0] += accepted
        self.demand = q_in
        self.q_current = accepted
        self.utilization = q_in / self.q_max * 100.0
        return accepted

    def advance_tick(self):
        """
        Avanza un tick de tiempo (Δt = 1 min):
        - El caudal en la última posición del buffer llega al nodo destino.
        - Todos los paquetes avanzan una posición.
        Retorna el caudal que llega al nodo destino en este tick.
        """
        arrived = self.transit_buffer[-1]       # Lo que sale por el final

        # Desplazar buffer hacia atrás (el índice 0 es el más nuevo)
        for i in range(self.transit_steps - 1, 0, -1):
            self.transit_buffer[i] = self.transit_buffer[i - 1]
        self.transit_buffer[0] = 0.0

        # Actualizar caudal actual y porcentaje de utilización
        # Se representa como el promedio del buffer o el máximo visible
        self.q_current = max(self.transit_buffer)
        self.utilization = (self.q_current / self.q_max * 100.0) if self.q_max > 0 else 0.0

        return arrived

    def reset_state(self):
        """Reinicia el estado dinámico para una nueva simulación."""
        self.q_current = 0.0
        self.utilization = 0.0
        self.demand = 0.0
        self.transit_buffer = [0.0] * self.transit_steps

    # Semáforo de colores

    def transport_utilization(self, flow):
        """Porcentaje de capacidad ocupado por el caudal transportado."""
        return 100 * flow / self.q_max if self.q_max > 0 else 0.0

    def color(self):
        """
        Retorna el código hexadecimal de color según el porcentaje de utilización.
        """
        u = self.utilization
        if u <= 25.0:
            return "#2ECC71"   # Verde
        elif u <= 50.0:
            return "#F1C40F"   # Amarillo
        elif u <= 75.0:
            return "#E67E22"   # Naranja
        elif u <= 100.0:
            return "#E74C3C"   # Rojo
        else:
            return "#880E4F"   # Rojo oscuro (sobrecarga)

    def status_label(self):
        """Etiqueta textual del estado actual."""
        u = self.utilization
        if u <= 25.0:
            return "Baja utilización"
        elif u <= 50.0:
            return "Utilización moderada"
        elif u <= 75.0:
            return "Utilización alta"
        elif u <= 100.0:
            return "Cercana al límite"
        else:
            return "SOBRECARGA"

    # Representación

    def __repr__(self):
        return (
            f"Pipe(id={self.pipe_id!r}, {self.from_node}->{self.to_node}, "
            f"D={self.diameter*100:.1f}cm, L={self.length:.1f}m, "
            f"Q_max={self.q_max:.4f}m³/s, Q={self.q_current:.4f}m³/s, "
            f"{self.utilization:.1f}%)"
        )
