# Integrantes del proyecto
# Shalim Rafael Sequeda Viloria | Código: 0221910037
# José Fernando Sierra Guevara | Código: 0222220042
"""Distribución esquemática de la red para la presentación."""
import networkx as nx


def network_positions(graph):
    visual = nx.Graph()
    visual.add_nodes_from(sorted(node.node_id for node in graph.all_nodes()))
    visual.add_edges_from(sorted((pipe.from_node, pipe.to_node) for pipe in graph.all_pipes()))
    coordinates = getattr(graph, "visual_coordinates", None)
    if coordinates:
        xs = [point[0] for point in coordinates.values()]
        ys = [point[1] for point in coordinates.values()]
        span = max(max(xs)-min(xs), max(ys)-min(ys), 1e-9)
        center_x = (min(xs)+max(xs))/2
        center_y = (min(ys)+max(ys))/2
        return {node: (465+(x-center_x)*780/span, 455-(y-center_y)*780/span)
                for node, (x, y) in coordinates.items()}
    positions = nx.spring_layout(visual, seed=42, iterations=250)
    return {node: (465 + float(point[0]) * 390, 455 + float(point[1]) * 390)
            for node, point in positions.items()}
