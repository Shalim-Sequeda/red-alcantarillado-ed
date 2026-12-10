# Integrantes del proyecto
# Shalim Rafael Sequeda Viloria | Código: 0221910037
# José Fernando Sierra Guevara | Código: 0222220042
"""
Cargador de datos: Lee el archivo Excel y construye el grafo dirigido.
Convierte los datos del DataSet en objetos Node y Pipe del modelo.
"""

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

import openpyxl

from core.model.node import Node
from core.model.pipe import Pipe
from core.structures.graph import DirectedGraph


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
        condition = str(row[2] or "").strip()
        labels = {
            "dry weather": "Tiempo seco",
            "light rain": "Lluvia ligera",
            "moderate rain": "Lluvia moderada",
            "heavy rain": "Lluvia fuerte",
            "extreme rain": "Lluvia extrema",
        }
        label = labels.get(condition.casefold(), condition or f"Escenario {sid}")
        scenarios[sid] = {"intensity_mmh": intensity, "label": label, "condition": condition}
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

    # Agregar fuentes y sumidero
    for sid in sources:
        all_node_ids.add(sid)
    all_node_ids.add(sinks[0])

    coordinate_sheet = next((name for name in ("Coordenadas", "Coordinates") if name in wb.sheetnames), None)
    if coordinate_sheet:
        coordinates = {}
        for row_number, row in enumerate(wb[coordinate_sheet].iter_rows(min_row=2, values_only=True), 2):
            if not row or all(value is None for value in row):
                continue
            if len(row) < 3 or row[0] is None:
                raise ValueError(f"{coordinate_sheet}, fila {row_number}: se requieren ID, X e Y")
            node_id = str(row[0]).strip()
            try:
                x, y = float(row[1]), float(row[2])
            except (TypeError, ValueError) as exc:
                raise ValueError(f"{coordinate_sheet}, fila {row_number}: coordenadas inválidas") from exc
            if node_id in coordinates or not math.isfinite(x) or not math.isfinite(y):
                raise ValueError(f"{coordinate_sheet}, fila {row_number}: ID repetido o coordenadas inválidas")
            coordinates[node_id] = (x, y)
        if set(coordinates) != all_node_ids:
            raise ValueError(f"{coordinate_sheet}: se requiere una coordenada para cada nodo de la red")
        if len(set(coordinates.values())) != len(coordinates):
            raise ValueError(f"{coordinate_sheet}: hay nodos con coordenadas repetidas")
        graph.visual_coordinates = coordinates

    # Paso 2: Crear nodos de la red
    for nid in all_node_ids:
        if nid in ('None', 'none', ''):
            continue

        is_source = nid in sources
        is_sink = (nid == sinks[0])
        node = Node(nid, is_source=is_source, is_sink=is_sink)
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

        metadata_columns = ["fuentes", "sumidero", "coeficiente", "area_ha"] + [f"lluvia_{i}" for i in range(1, 6)]
        metadata_map = {str(name).strip().lower(): index for index, name in enumerate(header or [])}
        missing = [name for name in metadata_columns if name not in metadata_map]
        if missing:
            raise ValueError("El CSV debe incluir los datos de la red en estas columnas: " + ", ".join(missing))
        rows = list(reader)
        if not rows:
            raise ValueError("El CSV no contiene datos")
        metadata = rows[0]
        try:
            sources = [value.strip() for value in metadata[metadata_map["fuentes"]].split("|") if value.strip()]
            sink = metadata[metadata_map["sumidero"]].strip()
            coefficient = float(metadata[metadata_map["coeficiente"]])
            area = float(metadata[metadata_map["area_ha"]])
            intensities = [float(metadata[metadata_map[f"lluvia_{i}"]]) for i in range(1, 6)]
        except (IndexError, TypeError, ValueError) as exc:
            raise ValueError("El CSV contiene datos de cuenca o lluvia incompletos o inválidos") from exc
        if (not sources or len(set(sources)) != len(sources) or not sink
                or not math.isfinite(coefficient) or not 0 <= coefficient <= 1
                or not math.isfinite(area) or area <= 0
                or any(not math.isfinite(value) or value < 0 for value in intensities)):
            raise ValueError("El CSV contiene fuentes, sumidero, cuenca o lluvia inválidos")
        graph.sources, graph.sink = sources, sink
        graph.runoff_coefficient, graph.drainage_area = coefficient, area
        graph.scenarios = {i: {"intensity_mmh": value, "label": f"Escenario {i}", "condition": ""}
                           for i, value in enumerate(intensities, 1)}

        i_from = col_map.get("from", 0)
        i_to = col_map.get("to", 1)
        i_diam = col_map.get("diam_m", 3)
        i_n = col_map.get("n", 4)
        i_s = col_map.get("s", 5)
        i_q = 6
        i_pipe = col_map.get("pipe", 8)
        i_len = col_map.get("length", 9)

        for row_number, row in enumerate(rows, 2):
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
                raise ValueError(f"CSV, fila {row_number}: datos hidráulicos inválidos") from exc

    if not set(sources).issubset(all_node_ids) or sink not in all_node_ids:
        raise ValueError("Las fuentes y el sumidero del CSV deben existir en las tuberías")

    for nid in all_node_ids:
        if nid in ('None', 'none', ''):
            continue
        node = Node(nid, is_source=(nid in sources), is_sink=(nid == sink))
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

    # Verificar conectividad entre fuentes y sumidero
    if not getattr(graph, 'sources', None) or not getattr(graph, 'sink', None):
        print("[VALIDACIÓN ERROR] Faltan fuentes o sumidero.")
        return False
    for src in graph.sources:
        if graph.get_node(src) is None:
            print(f"[VALIDACION ERROR] Nodo fuente '{src}' no encontrado en el grafo.")
            ok = False
            continue
        if graph.is_connected_to_sink(src, getattr(graph, 'sink', None)):
            print(f"[VALIDACION OK] Fuente '{src}' alcanza sumidero '{getattr(graph, 'sink', None)}'.")
        else:
            print(f"[VALIDACION ERROR] Fuente '{src}' NO alcanza sumidero '{getattr(graph, 'sink', None)}'.")
            ok = False

    return ok
