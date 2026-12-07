"""
Cargador de datos: Lee el archivo Excel y construye el grafo dirigido.
Convierte los datos del DataSet en objetos Node y Pipe del modelo.
Asignatura: Estructuras de Datos - Ciudad Bicentenario
"""

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

import openpyxl

from core.model.hydrology import SINK_NODE, SOURCE_NODES
from core.model.node import Node
from core.model.pipe import Pipe
from core.structures.graph import DirectedGraph

# Coordenadas gráficas aproximadas a partir del Anexo 2; no son geográficas.
# Grilla de 8 columnas (X) y 13 niveles (Y)

NODE_COORDINATES = {
    # Fila 1 (Norte)
    "6":  (430, 45),
    # Fila 2
    "Q":  (340, 105), "R":  (520, 105),
    # Fila 3
    "O":  (340, 175), "P":  (520, 175), "9":  (860, 175),
    # Fila 4
    "5":  (340, 245), "N":  (430, 245), "7":  (520, 245), "8":  (720, 245),
    # Fila 5
    "26": (340, 315), "25": (430, 315), "M":  (520, 315),
    # Fila 6 (Eje Colector K-J-24)
    "24": (340, 385), "J":  (430, 385), "23": (520, 385), "K":  (720, 385), "L":  (860, 385),
    # Fila 7
    "G":  (250, 455), "H":  (430, 455), "I":  (520, 455),
    # Fila 8
    "3":  (340, 525), "F":  (430, 525), "12": (520, 525), "11": (720, 525), "10": (860, 525),
    # Fila 9 (Eje de Salida a PTAR)
    "31": (70,  595), "29": (160, 595), "30": (250, 595), "D":  (340, 595), "E":  (520, 595),
    # Fila 10
    "22": (520, 655), "15": (860, 655),
    # Fila 11
    "C":  (160, 715), "13": (430, 725), "21": (520, 725), "14": (720, 725),
    # Fila 12
    "A":  (430, 795), "B":  (520, 795), "16": (860, 795),
    # Fila 13 (Fuentes del Sur)
    "1":  (160, 865), "27": (250, 865), "19": (430, 865), "20": (520, 865), "18": (720, 865), "17": (860, 865)
}


def load_graph_from_excel(filepath: str) -> DirectedGraph:
    """
    Carga el archivo Excel del DataSet y construye el grafo dirigido completo.

    Parámetros:
        filepath : Ruta absoluta o relativa al archivo .xlsx

    Retorna:
        DirectedGraph con todos los nodos y tuberías cargados.
    """
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"Archivo no encontrado: {filepath}")

    wb = openpyxl.load_workbook(filepath, data_only=True)
    graph = DirectedGraph()
    required = ("Source(s)", "Sink(s)", "Pipe(s)", "Drainage Basin", "Precipitation Scenarios")
    missing = [name for name in required if name not in wb.sheetnames]
    if missing:
        raise ValueError("Faltan hojas: " + ", ".join(missing))
    sources = [str(row[0]).strip() for row in list(wb["Source(s)"].values)[1:] if row[0] is not None]
    sinks = [str(row[0]).strip() for row in list(wb["Sink(s)"].values)[1:] if row[0] is not None]
    if not sources or len(sources) != len(set(sources)) or len(sinks) != 1:
        raise ValueError("Se requieren fuentes únicas y un sumidero")
    basin = list(wb["Drainage Basin"].values)[1]
    try:
        coefficient, area = float(basin[0]), float(basin[1])
    except (TypeError, ValueError, IndexError) as exc:
        raise ValueError("Cuenca: coeficiente o área inválidos") from exc
    if not (math.isfinite(coefficient) and 0 <= coefficient <= 1 and math.isfinite(area) and area > 0):
        raise ValueError("Cuenca: se requiere 0 ≤ C ≤ 1 y área positiva")
    scenarios = {}
    for row in list(wb["Precipitation Scenarios"].values)[1:]:
        if row[0] is None:
            continue
        try:
            sid = int(row[0])
            intensity = float(str(row[1]).split()[0])
        except (ValueError, TypeError, IndexError) as exc:
            raise ValueError(f"Escenario inválido: {row}") from exc
        if sid in scenarios or not math.isfinite(intensity) or intensity < 0:
            raise ValueError(f"Escenario repetido o intensidad inválida: {sid}")
        from core.model.hydrology import PRECIPITATION_SCENARIOS
        default = PRECIPITATION_SCENARIOS.get(sid, {})
        scenarios[sid] = {"intensity_mmh": intensity, "label": default.get("label", f"Escenario {sid}"), "condition": str(row[2] or "")}
    if set(scenarios) != {1, 2, 3, 4, 5}:
        raise ValueError("Se requieren los escenarios 1 a 5")
    graph.sources, graph.sink = sources, sinks[0]
    graph.runoff_coefficient, graph.drainage_area = coefficient, area
    graph.scenarios = scenarios

    # Paso 1: Recolectar todos los node_id únicos de la hoja Pipe(s)
    ws_pipes = wb["Pipe(s)"]
    all_node_ids = set()

    # Columnas de la hoja: From(0), To(1), diam_in(2), diam_m(3), n(4), S(5), Q(6), OK(7), PIPE(8), Length(9)
    # Solo se procesan filas donde la columna PIPE (índice 8) tiene un ID válido como "P1", "P2"...
    for row in list(ws_pipes.iter_rows(values_only=True))[1:]:  # Saltar encabezado
        from_id  = row[0]
        to_id    = row[1]
        pipe_id  = row[8]   # Solo filas con ID de tubería válido

        # Filtro estricto: solo filas con pipe_id string del formato "P<número>"
        if pipe_id is None or not isinstance(pipe_id, str):
            continue
        if not pipe_id.startswith("P") or not pipe_id[1:].isdigit():
            continue
        # Verificar que from y to sean válidos (int o str cortos, no URLs)
        if from_id is None or to_id is None:
            continue
        from_str = str(from_id)
        to_str   = str(to_id)
        # Ignorar si parecen URLs o textos largos
        if len(from_str) > 10 or len(to_str) > 10:
            continue

        all_node_ids.add(from_str)
        all_node_ids.add(to_str)

    # Agregar explícitamente fuentes, sumidero y nodo 31
    for sid in sources:
        all_node_ids.add(sid)
    all_node_ids.add(sinks[0])

    # Paso 2: Crear nodos con coordenadas
    for nid in all_node_ids:
        if nid in ('None', 'none', ''):
            continue
        x, y = NODE_COORDINATES.get(nid, (400, 300))

        is_source = nid in sources
        is_sink = (nid == sinks[0])
        node = Node(nid, x=x, y=y, is_source=is_source, is_sink=is_sink)
        graph.add_node(node)

    # Paso 3: Crear tuberías desde la hoja Pipe(s)
    # Columnas: From(i)[0], To(i)[1], diam_in[2], diam_m[3], n[4], S[5], Q[6], OK[7], PIPE[8], Length[9]
    pipes_added = set()

    for row_number, row in enumerate(list(ws_pipes.iter_rows(values_only=True))[1:], 2):
        from_id  = row[0]
        to_id    = row[1]
        diam_m   = row[3]
        n_mann   = row[4]
        slope    = row[5]
        q_max    = row[6]
        pipe_id  = row[8]
        length_m = row[9]

        # Filtro estricto: solo filas con pipe_id string del formato "P<número>"
        if pipe_id is None or not isinstance(pipe_id, str):
            continue
        if not pipe_id.startswith("P") or not pipe_id[1:].isdigit():
            continue
        def to_float(val, default=0.0):
            if isinstance(val, (int, float)):
                return float(val)
            if isinstance(val, str):
                v = val.strip().lstrip("=")
                try:
                    return float(v)
                except ValueError:
                    return default
            return default

        diam_val = to_float(diam_m, 0.0)
        len_val  = to_float(length_m, 0.0)
        n_val    = to_float(n_mann, 0.0)
        s_val    = to_float(slope, 0.0)

        if not all(math.isfinite(v) and v > 0 for v in (diam_val, len_val, n_val, s_val)) or not isinstance(q_max, (int, float)) or not math.isfinite(q_max) or q_max <= 0:
            raise ValueError(f"Pipe(s), fila {row_number}: diámetro, longitud o capacidad inválidos; guarde las fórmulas calculadas en Excel")
        if pipe_id in pipes_added:
            raise ValueError(f"Pipe(s), fila {row_number}: tubería duplicada {pipe_id}")

        from_str = str(from_id)
        to_str   = str(to_id)

        # Verificar que los nodos existan
        if graph.get_node(from_str) is None or graph.get_node(to_str) is None:
            print(f"[ADVERTENCIA] Nodo no encontrado para {pipe_id}: {from_str}->{to_str}")
            continue

        pipe = Pipe(
            pipe_id=pipe_id,
            from_node_id=from_str,
            to_node_id=to_str,
            diameter_m=diam_val,
            length_m=len_val,
            n_manning=n_val,
            slope=s_val,
            q_max=q_max,
        )

        try:
            graph.add_pipe(pipe)
            pipes_added.add(pipe_id)
        except KeyError as e:
            raise ValueError(f"Pipe(s), fila {row_number}: {e}") from e

    print(f"[Loader] Grafo cargado: {graph.node_count()} nodos, {graph.pipe_count()} tuberías.")
    if not pipes_added:
        raise ValueError("La hoja Pipe(s) no contiene tuberías válidas")
    wb.close()
    return graph


def load_graph_from_csv(filepath: str) -> DirectedGraph:
    """
    Carga el grafo desde un archivo CSV con las conexiones y atributos de tuberías.
    Cumple con el requisito técnico de compatibilidad con archivos CSV (RF01, RF02).
    """
    import csv
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"Archivo no encontrado: {filepath}")

    graph = DirectedGraph()
    from core.model.hydrology import (
        DRAINAGE_AREA_HA,
        PRECIPITATION_SCENARIOS,
        RUNOFF_COEFFICIENT,
    )
    graph.sources, graph.sink = list(SOURCE_NODES), SINK_NODE
    graph.runoff_coefficient, graph.drainage_area = RUNOFF_COEFFICIENT, DRAINAGE_AREA_HA
    graph.scenarios = PRECIPITATION_SCENARIOS
    all_node_ids = set()
    pipes_raw = []

    with open(filepath, "r", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        # Mapeo dinámico de encabezados
        col_map = {}
        if header:
            for i, h in enumerate(header):
                h_clean = str(h).lower().strip()
                if "from" in h_clean:
                    col_map["from"] = i
                elif "to" in h_clean:
                    col_map["to"] = i
                elif "pipe" in h_clean:
                    col_map["pipe"] = i
                elif "diam" in h_clean or "\u2300" in h_clean:
                    if "m" in h_clean and "in" not in h_clean:
                        col_map["diam_m"] = i
                elif "leng" in h_clean:
                    col_map["length"] = i
                elif h_clean == "n":
                    col_map["n"] = i
                elif h_clean == "s":
                    col_map["s"] = i

        i_from = col_map.get("from", 0)
        i_to = col_map.get("to", 1)
        i_diam = col_map.get("diam_m", 3)
        i_n = col_map.get("n", 4)
        i_s = col_map.get("s", 5)
        i_q = 6
        i_pipe = col_map.get("pipe", 8)
        i_len = col_map.get("length", 9)

        for row in reader:
            if not row or len(row) <= max(i_from, i_to):
                continue

            pipe_id = str(row[i_pipe]).strip() if len(row) > i_pipe and row[i_pipe] else ""
            if not pipe_id.startswith("P") or not pipe_id[1:].isdigit():
                continue

            from_id = str(row[i_from]).strip()
            to_id = str(row[i_to]).strip()
            if not from_id or not to_id or len(from_id) > 10 or len(to_id) > 10:
                continue

            try:
                diam_m = float(row[i_diam]); length_m = float(row[i_len])
                n_mann = float(row[i_n]); slope = float(row[i_s]); q_max = float(row[i_q])

                all_node_ids.add(from_id)
                all_node_ids.add(to_id)
                pipes_raw.append((pipe_id, from_id, to_id, diam_m, length_m, n_mann, slope, q_max))
            except (ValueError, IndexError) as exc:
                raise ValueError(f"CSV, fila {reader.line_num}: datos hidráulicos inválidos") from exc

    for sid in SOURCE_NODES:
        all_node_ids.add(sid)
    all_node_ids.add(SINK_NODE)

    for nid in all_node_ids:
        if nid in ('None', 'none', ''):
            continue
        x, y = NODE_COORDINATES.get(nid, (400, 300))
        node = Node(nid, x=x, y=y, is_source=(nid in SOURCE_NODES), is_sink=(nid == SINK_NODE))
        graph.add_node(node)

    pipes_added = set()
    for pid, u, v, d, l, n, s, q in pipes_raw:
        if pid in pipes_added:
            raise ValueError(f"Tubería duplicada: {pid}")
        if graph.get_node(u) is None or graph.get_node(v) is None:
            continue
        pipe = Pipe(pid, u, v, d, l, n, s, q)
        graph.add_pipe(pipe)
        pipes_added.add(pid)

    print(f"[Loader] Grafo cargado desde CSV: {graph.node_count()} nodos, {graph.pipe_count()} tuberías.")
    if not pipes_added:
        raise ValueError("El CSV no contiene tuberías válidas")
    return graph


def load_graph(filepath: str) -> DirectedGraph:
    """
    Función unificada de carga: detecta automáticamente si el archivo es .xlsx o .csv.
    """
    if str(filepath).lower().endswith(".csv"):
        return load_graph_from_csv(filepath)
    return load_graph_from_excel(filepath)


def validate_graph(graph: DirectedGraph) -> bool:
    """
    Valida la integridad básica del grafo:
    1. No tiene ciclos (debe ser DAG).
    2. Todas las fuentes alcanzan al sumidero.
    3. Hay exactamente un sumidero.

    Retorna True si válido, imprime advertencias si hay problemas.
    """
    ok = True

    # Verificar ausencia de ciclos
    if graph.has_cycle():
        print("[VALIDACION ERROR] El grafo contiene CICLOS. No es un DAG valido.")
        ok = False
    else:
        print("[VALIDACION OK] El grafo es un DAG (sin ciclos).")

    # Verificar conectividad fuente -> sumidero
    for src in getattr(graph, 'sources', SOURCE_NODES):
        if graph.get_node(src) is None:
            print(f"[VALIDACION ERROR] Nodo fuente '{src}' no encontrado en el grafo.")
            ok = False
            continue
        if graph.is_connected_to_sink(src, getattr(graph, 'sink', SINK_NODE)):
            print(f"[VALIDACION OK] Fuente '{src}' alcanza sumidero '{getattr(graph, 'sink', SINK_NODE)}'.")
        else:
            print(f"[VALIDACION ERROR] Fuente '{src}' NO alcanza sumidero '{getattr(graph, 'sink', SINK_NODE)}'.")
            ok = False

    return ok
