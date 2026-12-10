# Integrantes del proyecto
# Shalim Rafael Sequeda Viloria | Código: 0221910037
# José Fernando Sierra Guevara | Código: 0222220042
"""Lienzo Qt con una proyección visual del grafo propio."""
import math

from networkx import MultiDiGraph
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from gui.network_layout import network_positions
from gui.qt.design import COLORS

SEARCH_COLOR = '#ffd28a'


def utilization_color(value):
    for limit, color in [(25, 'green'), (50, 'yellow'), (75, 'orange'), (100, 'red')]:
        if value <= limit:
            return COLORS[color]
    return COLORS['over']


class NetworkCanvas(QWidget):
    selected = Signal(str, str)

    def __init__(self):
        super().__init__()
        self.setMinimumSize(340, 260)
        self.setMouseTracking(True)
        self.graph = None
        self.visual_graph = MultiDiGraph()
        self.snapshot = None
        self.zoom = 1.0
        self.pan = QPointF(0, 0)
        self._positions = {}
        self._nodes = {}
        self._lines = {}
        self._label_positions = {}
        self._press = None
        self._dragged = False
        self.selected_item = None
        self.visit_order = []
        self.route_pipes = set()
        self.show_pipe_ids = True
        self.overlay = None

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.overlay is not None:
            self.overlay.move(max(0, self.width()-self.overlay.width()-12), 12)
            self.overlay.raise_()

    def set_network(self, graph):
        self.graph = graph
        self.selected_item = None
        visual = MultiDiGraph()
        visual.add_nodes_from(node.node_id for node in graph.all_nodes())
        for pipe in graph.all_pipes():
            visual.add_edge(pipe.from_node, pipe.to_node, key=pipe.pipe_id)
        self.visual_graph = visual
        self._positions = network_positions(graph)
        self.fit_network()

    def fit_network(self):
        self.zoom = 1.0
        self.pan = QPointF(0, 0)
        self.update()

    def change_zoom(self, factor):
        self.zoom = max(.6, min(4.0, self.zoom * factor))
        self.update()

    def set_snapshot(self, snapshot):
        self.snapshot = snapshot
        self.update()

    def center_item(self):
        if not self.selected_item or not self.graph:
            return False
        kind, key = self.selected_item
        if kind == 'node':
            coords = self._positions.get(key)
        else:
            pipe = self.graph.get_pipe(key)
            u, v = self._positions.get(pipe.from_node), self._positions.get(pipe.to_node)
            coords = ((u[0]+v[0])/2, (u[1]+v[1])/2) if u and v else None
        if not coords:
            return False
        p = self._point(coords)
        self.pan += QPointF(self.width()/2-p.x(), self.height()/2-p.y())
        self.update()
        return True

    def _point(self, coords):
        scale_x = max(1, self.width()-180) / 830
        scale_y = max(1, self.height()-80) / 850
        if self.graph and getattr(self.graph, "visual_coordinates", None):
            scale_x = scale_y = min(scale_x, scale_y)
        return QPointF(self.width()/2 + (coords[0]-465)*scale_x*self.zoom + self.pan.x(),
                       self.height()/2 + (coords[1]-455)*scale_y*self.zoom + self.pan.y())

    @staticmethod
    def _line_hits_label(start, end, label):
        dx, dy = end.x() - start.x(), end.y() - start.y()
        center = label.center()
        cross = dx * (center.y() - start.y()) - dy * (center.x() - start.x())
        reach = abs(dx) * label.height() / 2 + abs(dy) * label.width() / 2
        return (
            label.left() <= max(start.x(), end.x())
            and label.right() >= min(start.x(), end.x())
            and label.top() <= max(start.y(), end.y())
            and label.bottom() >= min(start.y(), end.y())
            and abs(cross) <= reach
        )

    def _draw_pipe_labels(self, painter, radius):
        """Busca espacio junto a cada tubería y prioriza la seleccionada."""
        size = max(5, min(9, int(6 * self.zoom**.4)))
        painter.setFont(QFont('Segoe UI', size))
        metrics = painter.fontMetrics()
        self._label_positions = {}
        margin = radius + 2
        occupied = [QRectF(p.x()-margin, p.y()-margin, 2*margin, 2*margin)
                    for p in self._nodes.values()]
        if self.graph.sink in self._nodes:
            sink = self._nodes[self.graph.sink]
            occupied.append(QRectF(sink.x()-radius-44, sink.y()-11, 44, 18))
        viewport = QRectF(self.rect())
        edges = sorted(self.visual_graph.edges(keys=True),
                       key=lambda edge: (self.selected_item != ('pipe', edge[2]), edge[2]))
        for source, target, pipe_id in edges:
            selected = self.selected_item == ('pipe', pipe_id)
            if not self.show_pipe_ids and not selected:
                continue
            start, end = self._nodes[source], self._nodes[target]
            dx, dy = end.x()-start.x(), end.y()-start.y()
            distance = math.hypot(dx, dy)
            if distance < .01:
                continue
            width, height = metrics.horizontalAdvance(pipe_id)+4, metrics.height()+2
            offset = (abs(dy)*width + abs(dx)*height)/(2*distance) + 4
            candidates = []
            for spacing in (offset, offset + 5):
                for fraction in (.5, .38, .62, .27, .73):
                    for side in (1, -1):
                        x = start.x()+fraction*dx-side*dy/distance*spacing
                        y = start.y()+fraction*dy+side*dx/distance*spacing
                        candidates.append(QRectF(x-width/2, y-height/2, width, height))
            label = next((
                box for box in candidates if viewport.contains(box)
                and not any(box.intersects(other) for other in occupied)
                and not any(self._line_hits_label(u, v, box) for u, v in self._lines.values())
            ), None)
            if label is None and selected:
                label = next((box for box in candidates if viewport.contains(box)
                              and not any(box.intersects(other) for other in occupied)), None)
                if label is None:
                    label = next((box for box in candidates if viewport.contains(box)), None)
                if label is not None:
                    painter.fillRect(label, QColor('#081522'))
            if label is not None:
                occupied.append(label.adjusted(-2, -1, 2, 1))
                self._label_positions[pipe_id] = label.center()
                painter.setPen(QColor(SEARCH_COLOR if selected else '#a3b7ce'))
                painter.drawText(label, Qt.AlignmentFlag.AlignCenter, pipe_id)

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor('#081522'))
        painter.setPen(QPen(QColor('#172d40'), 1, Qt.PenStyle.DotLine))
        for x in range(0, self.width(), 48): painter.drawLine(x, 0, x, self.height())
        for y in range(0, self.height(), 48): painter.drawLine(0, y, self.width(), y)
        if not self.graph: return
        self._nodes = {}
        self._lines = {}
        radius = max(10, min(17, 11.5 * self.zoom**.3))
        for node in self.graph.all_nodes():
            xy = self._positions.get(node.node_id, (400,300))
            self._nodes[node.node_id] = self._point(xy)
        for source, target, pipe_id in self.visual_graph.edges(keys=True):
            a, b = self._nodes[source], self._nodes[target]
            dx, dy = b.x()-a.x(), b.y()-a.y()
            dist = math.hypot(dx,dy)
            if dist < .01: continue
            ux,uy=dx/dist,dy/dist
            p1=QPointF(a.x()+ux*radius,a.y()+uy*radius)
            p2=QPointF(b.x()-ux*(radius+2),b.y()-uy*(radius+2))
            q, demand, _ = self.snapshot.pipe_states.get(pipe_id, (0,0,'')) if self.snapshot else (0,0,'')
            utilization = self.graph.get_pipe(pipe_id).transport_utilization(q)
            color=COLORS['accent'] if pipe_id in self.route_pipes else utilization_color(utilization)
            if demand > 100:
                painter.setPen(QPen(QColor(COLORS['over']), 5.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                painter.drawLine(p1,p2)
            painter.setPen(QPen(QColor(color), 2.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(p1,p2)
            tip=QPointF(p2.x()-ux*2,p2.y()-uy*2)
            left=QPointF(tip.x()-ux*8-uy*4,tip.y()-uy*8+ux*4)
            right=QPointF(tip.x()-ux*8+uy*4,tip.y()-uy*8-ux*4)
            painter.setBrush(QColor(color)); painter.setPen(Qt.PenStyle.NoPen)
            painter.drawPolygon(QPolygonF([tip,left,right]))
            self._lines[pipe_id]=(p1,p2)
        for node in self.graph.all_nodes():
            p=self._nodes[node.node_id]
            match=self.selected_item==('node',node.node_id)
            visited=node.node_id in self.visit_order
            stroke=COLORS['accent'] if visited else ('#ba74ff' if node.is_sink else COLORS['green'] if node.is_source else '#d5e7f4')
            painter.setPen(QPen(QColor(SEARCH_COLOR if match else stroke),2.2 if visited else 1.6))
            painter.setBrush(QColor('#123648' if visited else '#091726'))
            painter.drawEllipse(p,radius,radius)
            painter.setFont(QFont('Segoe UI', 9, QFont.Weight.DemiBold))
            painter.setPen(QColor(SEARCH_COLOR if match else '#f2f8ff'))
            painter.drawText(QRectF(p.x()-radius,p.y()-radius,2*radius,2*radius),
                             Qt.AlignmentFlag.AlignCenter,node.node_id)
            if node.is_sink:
                painter.setPen(QColor('#ba74ff')); painter.setFont(QFont('Segoe UI',9,QFont.Weight.Bold))
                painter.drawText(QPointF(p.x()-radius-42,p.y()+4),'PTAR')
            if visited:
                painter.setPen(QColor('#52d9f5')); painter.setFont(QFont('Segoe UI',8,QFont.Weight.Bold))
                painter.drawText(QPointF(p.x()+radius+3,p.y()-radius+1),str(self.visit_order.index(node.node_id)+1))

        self._draw_pipe_labels(painter, radius)

    def wheelEvent(self,event):
        self.change_zoom(1.16 if event.angleDelta().y()>0 else 1/1.16)
        event.accept()

    def mousePressEvent(self,event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._press=event.position(); self._dragged=False

    def mouseMoveEvent(self,event):
        if self._press is not None and event.buttons() & Qt.MouseButton.LeftButton:
            delta=event.position()-self._press
            if abs(delta.x())+abs(delta.y())>2: self._dragged=True
            self.pan+=delta; self._press=event.position(); self.update()

    def mouseReleaseEvent(self,event):
        if self._press is None: return
        self._press=None
        if self._dragged: return
        pos=event.position()
        for key,p in self._nodes.items():
            if math.hypot(pos.x()-p.x(),pos.y()-p.y())<16:
                self.selected_item=('node',key); self.selected.emit('node',key); self.update(); return
        best=(14,None)
        for key,(a,b) in self._lines.items():
            dx,dy=b.x()-a.x(),b.y()-a.y(); length=dx*dx+dy*dy
            if not length: continue
            t=max(0,min(1,((pos.x()-a.x())*dx+(pos.y()-a.y())*dy)/length))
            d=math.hypot(pos.x()-(a.x()+t*dx),pos.y()-(a.y()+t*dy))
            if d<best[0]: best=(d,key)
        if best[1]:
            self.selected_item=('pipe',best[1]); self.selected.emit('pipe',best[1]); self.update()
