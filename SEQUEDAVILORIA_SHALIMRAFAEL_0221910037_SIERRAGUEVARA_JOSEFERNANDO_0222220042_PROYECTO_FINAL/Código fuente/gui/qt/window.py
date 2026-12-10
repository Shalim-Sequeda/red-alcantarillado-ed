# Integrantes del proyecto
# Shalim Rafael Sequeda Viloria | Código: 0221910037
# José Fernando Sierra Guevara | Código: 0222220042
"""Ventana principal Qt de HydroFlow. El cálculo permanece en core/."""
import sys
from itertools import pairwise
from pathlib import Path

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.model.hydrology import rational_method
from gui.qt.controller import SimulationController
from gui.qt.design import COLORS, STYLE, brand_icon, icon
from gui.qt.network import NetworkCanvas
from reports.reporter import export_pipes_report, export_session_history


def label(text='', name='', wrap=False):
    w=QLabel(text); w.setWordWrap(wrap)
    if name: w.setObjectName(name)
    return w


def panel(name='panel'):
    w=QFrame(); w.setObjectName(name); return w


def layout(widget, horizontal=False, margins=(0,0,0,0), spacing=0):
    item=QHBoxLayout(widget) if horizontal else QVBoxLayout(widget)
    item.setContentsMargins(*margins); item.setSpacing(spacing); return item


def button(text, callback, icon_name=None, tooltip=None, name=None):
    w=QPushButton(text)
    if name: w.setObjectName(name)
    if icon_name: w.setIcon(icon(icon_name))
    w.setToolTip(tooltip or text); w.setAccessibleName(tooltip or text)
    w.clicked.connect(callback); return w


class AtmosphereHeader(QWidget):
    """Fotografía decorativa integrada en la cabecera, con contenido real encima."""
    def __init__(self):
        super().__init__()
        self.art = QPixmap(str(Path(__file__).resolve().parent / 'assets' / 'city_header.png'))
        self.setMinimumHeight(70)

    def paintEvent(self, _event):
        painter = QPainter(self)
        if not self.art.isNull():
            target = QRectF(0, 0, self.width(), self.height())
            source = QRectF(0, self.art.height() * .19, self.art.width(), self.art.height() * .38)
            painter.drawPixmap(target, self.art, source)
        fade = QLinearGradient(0, 0, self.width(), 0)
        fade.setColorAt(0, QColor('#050e19'))
        fade.setColorAt(.32, QColor(5, 14, 25, 130))
        fade.setColorAt(.72, QColor(5, 14, 25, 170))
        fade.setColorAt(1, QColor('#050e19'))
        painter.fillRect(self.rect(), fade)
        painter.end()


class HydroWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('HydroFlow — Red de alcantarillado')
        available = QApplication.primaryScreen().availableGeometry()
        self.resize(min(1366, available.width()), min(768, available.height()))
        self.setMinimumSize(1080,650)
        self.setStyleSheet(STYLE)
        self.controller=SimulationController()
        self.comparison_active = False
        self.selected=None; self.walk=[]; self.walk_step=0
        self.timer=QTimer(self); self.timer.timeout.connect(self.advance)
        self.walk_timer=QTimer(self); self.walk_timer.timeout.connect(self.animate_walk)
        self._build()
        self.network_status_text.setText('Sin red cargada')
        self.network_status_dot.setStyleSheet('background:#68798b; border-radius:4px;')
        self.set_network_controls(False)

    def set_network_controls(self, loaded):
        self.search.setEnabled(loaded)
        self.search_button.setEnabled(loaded)
        self.context.setEnabled(loaded)
        self.timeline_controls.setEnabled(loaded)
        for key, control in self.nav.items():
            control.setEnabled(loaded or key == 'simulation')

    def _build(self):
        root=QWidget(); root.setObjectName('root'); self.setCentralWidget(root); shell=layout(root,True)
        self.rail=panel('rail'); self.rail.setFixedWidth(210); side=layout(self.rail,margins=(13,22,13,18),spacing=7); shell.addWidget(self.rail)
        brand=QWidget(); row=layout(brand,True,spacing=9)
        mark=QLabel(); mark.setPixmap(brand_icon(43)); row.addWidget(mark)
        self.brand_text=QWidget(); bt=layout(self.brand_text); title=label('HydroFlow','heading'); title.setStyleSheet('font-size:22px; font-weight:700;'); bt.addWidget(title); bt.addWidget(label('Red hidrológica','muted')); row.addWidget(self.brand_text); row.addStretch(); side.addWidget(brand); side.addSpacing(26)
        self.nav={}
        for key,caption,ic in [('simulation','Simulación','play'),('topology','Topología','network'),('analysis','Análisis hidráulico','analysis'),('reports','Reportes','report'),('settings','Configuración','settings')]:
            w=button(caption,lambda checked=False,k=key:self.select_page(k),ic,name='nav'); w.setCheckable(True); w.setMinimumHeight(43); side.addWidget(w); self.nav[key]=w
        side.addStretch(); self.footer_title=label('RED DE ALCANTARILLADO','muted'); self.footer_location=label('Simulación hidráulica','muted'); side.addWidget(self.footer_title); side.addWidget(self.footer_location)
        work=QWidget(); area=layout(work,margins=(15,11,15,13),spacing=9); shell.addWidget(work,1)
        header=AtmosphereHeader(); h=layout(header,True,spacing=9); area.addWidget(header)
        heading=QWidget(); head=layout(heading); head.addWidget(label('Red de Alcantarillado','heading')); head.addWidget(label('Modelo de simulación','muted')); h.addWidget(heading,1)
        control_height = 36
        status=panel('networkStatus'); status.setFixedHeight(control_height); status_row=layout(status,True,margins=(8,0,8,0),spacing=6)
        dot=QLabel(); dot.setFixedSize(9,9); dot.setStyleSheet('background:#24dc73; border-radius:4px;')
        self.network_status_dot = dot
        self.network_status_text = label('Red cargada')
        status_row.addWidget(dot); status_row.addWidget(self.network_status_text)
        self.net_status=status; h.addWidget(status)
        self.search=QLineEdit(); self.search.setPlaceholderText('Buscar ID'); self.search.setMaximumWidth(115); self.search.returnPressed.connect(self.search_item)
        self.search_button = button('Buscar', self.search_item, 'search', name='headerSearch')
        load_button = button('Cargar red', self.load_dialog, 'upload', name='headerLoad')
        for control in (self.search, self.search_button, load_button):
            control.setFixedHeight(control_height)
            h.addWidget(control)
        body=QWidget(); mid=layout(body,True,spacing=12); area.addWidget(body,1)
        map_panel=panel('map'); mapbox=layout(map_panel,margins=(11,10,11,10),spacing=7); mid.addWidget(map_panel,1)
        self.canvas=NetworkCanvas(); self.canvas.selected.connect(self.choose); mapbox.addWidget(self.canvas,1)
        self.map_tools=QFrame(self.canvas); self.map_tools.setObjectName('mapTools')
        tools=layout(self.map_tools,margins=(4,4,4,4),spacing=3)
        for ic,tip,fn in [('zoom_in','Acercar el plano',lambda:self.canvas.change_zoom(1.2)),
                          ('zoom_out','Alejar el plano',lambda:self.canvas.change_zoom(1/1.2)),
                          ('fit','Ajustar red completa',lambda:self.canvas.fit_network()),
                          ('center','Centrar elemento seleccionado',self.center_selected),
                          ('fit','Activar o salir de pantalla completa',self.toggle_full),
                          ('sidebar','Mostrar u ocultar panel lateral',self.toggle_context)]:
            control=button('',fn,ic,tip,'mapTool'); control.setFixedSize(36,36); tools.addWidget(control)
        self.map_tools.adjustSize(); self.canvas.overlay=self.map_tools
        leg=QFrame(self.canvas); leg.setObjectName('mapTools'); l=layout(leg,margins=(10,8,10,8),spacing=4)
        l.addWidget(label('Utilización de tuberías'))
        for color,text in [('green','0–25 %'),('yellow','>25–50 %'),('orange','>50–75 %'),('red','>75–100 %'),('over','Borde: sobrecarga')]:
            row=QWidget(); item=layout(row,True,spacing=8)
            sw=QLabel(); sw.setFixedSize(18,7); sw.setStyleSheet(f'background:{COLORS[color]}; border-radius:3px;'); item.addWidget(sw); item.addWidget(label(text,'muted'),1); l.addWidget(row)
        leg.adjustSize(); leg.move(12,12)
        self.context=panel('panel'); self.context.setMinimumWidth(305); self.context.setMaximumWidth(385); mid.addWidget(self.context)
        context=layout(self.context,margins=(12,12,12,12),spacing=8)
        self.pages=QStackedWidget(); context.addWidget(self.pages,1)
        self.page_index={}
        self._build_inspection(); self._build_topology(); self._build_analysis(); self._build_reports(); self._build_settings()
        console=panel('console'); console_layout=layout(console); area.addWidget(console)
        timeline=QWidget(); self.timeline_controls=timeline; tl=layout(timeline,True,margins=(12,8,12,8),spacing=6); console_layout.addWidget(timeline)
        timebox=QWidget(); tb=layout(timebox); tb.addWidget(label('Tiempo de simulación','muted')); self.time=label('0 / 120 min','section'); tb.addWidget(self.time); tl.addWidget(timebox); tl.addSpacing(8)
        self.play=button('',self.start,'play','Iniciar o reanudar simulación','primary'); tl.addWidget(self.play)
        self.pause=button('',self.pause_sim,'pause','Pausar simulación'); self.pause.setEnabled(False); tl.addWidget(self.pause)
        for ic,tip,fn in [('reset','Reiniciar simulación',self.reset),('back','Retroceder un intervalo',lambda:self.history_step(-1)),('next','Avanzar un intervalo',lambda:self.history_step(1))]:
            control=button('',fn,ic,tip); control.setFixedSize(38,38); tl.addWidget(control)
        for control in (self.play,self.pause): control.setFixedSize(38,38)
        self.slider=QSlider(Qt.Orientation.Horizontal); self.slider.setRange(0,0); self.slider.valueChanged.connect(self.scrub); self.slider.setToolTip('Consultar un instante ya simulado'); tl.addWidget(self.slider,1)
        tl.addWidget(label('Velocidad','muted')); self.speed=QComboBox(); self.speed.addItems(['0.5×','1×','2×','4×','8×']); self.speed.setCurrentIndex(2); self.speed.currentIndexChanged.connect(self.update_speed); tl.addWidget(self.speed)
        rule=QFrame(); rule.setObjectName('consoleRule'); rule.setFixedHeight(1); console_layout.addWidget(rule)
        metrics=QWidget(); mt=layout(metrics,True,margins=(10,5,10,5),spacing=0); console_layout.addWidget(metrics)
        self.metrics=dict(self.secondary_metrics)
        for index,(key,caption,ic) in enumerate([('rain','Aporte de lluvia','rain'),('in','Lluvia ingresada','storage'),('out','Caudal actual PTAR','outfall'),('mass','Balance de masa','center')]):
            if index:
                divider=QFrame(); divider.setFixedWidth(1); divider.setStyleSheet('background:#254661;'); mt.addWidget(divider)
            cell=QWidget(); c=layout(cell,True,margins=(12,0,12,0),spacing=12)
            symbol=QLabel(); symbol.setPixmap(icon(ic,COLORS['accent'] if key!='mass' else COLORS['green'],28).pixmap(28,28)); c.addWidget(symbol)
            content=QWidget(); content_layout=layout(content); content_layout.addWidget(label(caption,'muted')); val=label('—','metric'); content_layout.addWidget(val); c.addWidget(content,1); mt.addWidget(cell,1); self.metrics[key]=val
            if key=='mass': val.setStyleSheet('color:#24dc73;')
        self.select_page('simulation')

    def add_page(self,key):
        p=QWidget(); box=layout(p,margins=(1,1,1,1),spacing=8); self.page_index[key]=self.pages.addWidget(p); return box

    def _build_inspection(self):
        box=self.add_page('simulation')
        tabs=QWidget(); r=layout(tabs,True,spacing=6)
        self.inspect_btn=button('Inspección',lambda:self.inspect_stack.setCurrentIndex(0),name='tab'); self.inspect_btn.setCheckable(True); self.inspect_btn.setChecked(True)
        self.critical_btn=button('Tuberías críticas',lambda:self.inspect_stack.setCurrentIndex(1),name='tab'); self.critical_btn.setCheckable(True)
        r.addWidget(self.inspect_btn); r.addWidget(self.critical_btn); box.addWidget(tabs)
        self.inspect_stack=QStackedWidget(); self.inspect_stack.currentChanged.connect(lambda i:(self.inspect_btn.setChecked(i==0),self.critical_btn.setChecked(i==1))); box.addWidget(self.inspect_stack,1)
        detail=QWidget(); d=layout(detail,margins=(4,8,4,8),spacing=6)
        title_row=QWidget(); title_layout=layout(title_row,True,spacing=8)
        self.detail_icon=QLabel(); title_layout.addWidget(self.detail_icon)
        self.detail_title=label('Selecciona una tubería o pozo','section',True); title_layout.addWidget(self.detail_title,1)
        d.addWidget(title_row)
        scroll=QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.Shape.NoFrame)
        content=QWidget(); self.detail_grid=QGridLayout(content); self.detail_grid.setContentsMargins(0,2,8,2); self.detail_grid.setVerticalSpacing(2); self.detail_grid.setRowStretch(12,1); self.detail_cells=[]
        for i in range(12):
            a=label('','muted'); b=label('','detailValue',True); b.setAlignment(Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter); self.detail_grid.addWidget(a,i,0); self.detail_grid.addWidget(b,i,1); self.detail_cells.append((a,b))
            a.hide(); b.hide()
        scroll.setWidget(content); d.addWidget(scroll,1); self.inspect_stack.addWidget(detail)
        critical = QWidget()
        critical_layout = layout(critical, spacing=8)
        self.critical_mode = QComboBox()
        self.critical_mode.addItem('Mayor utilización', 'utilization')
        self.critical_mode.addItem('Sobrecargas', 'overload')
        self.critical_mode.setAccessibleName('Criterio de tuberías críticas')
        self.critical_mode.currentIndexChanged.connect(self.refresh_critical_pipes)
        critical_layout.addWidget(self.critical_mode)
        self.crit_table = QTableWidget(0, 4)
        self.crit_table.setHorizontalHeaderLabels(['Tubería', 'Uso', 'Demanda', 'Estado'])
        self.crit_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.crit_table.verticalHeader().hide()
        self.crit_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        critical_layout.addWidget(self.crit_table)
        self.inspect_stack.addWidget(critical)
        card=QWidget(); p=layout(card,margins=(4,7,4,7),spacing=4); p.addWidget(label('Escenario de precipitación','section'))
        self.scenario=QComboBox(); self.scenario.currentIndexChanged.connect(self.scenario_changed); p.addWidget(self.scenario)
        opts=QWidget(); o=layout(opts,True,spacing=10)
        duration_box=QWidget(); duration_layout=layout(duration_box,spacing=3); duration_layout.addWidget(label('Duración','muted'))
        self.duration=QSpinBox(); self.duration.setRange(1,9999); self.duration.setValue(120); self.duration.setSuffix(' min'); duration_layout.addWidget(self.duration); o.addWidget(duration_box,1)
        interval_box=QWidget(); interval_layout=layout(interval_box,spacing=3); interval_layout.addWidget(label('Intervalo','muted'))
        self.interval=QSpinBox(); self.interval.setRange(1,3600); self.interval.setValue(60); self.interval.setSuffix(' s'); interval_layout.addWidget(self.interval); o.addWidget(interval_box,1); p.addWidget(opts)
        p.addWidget(button('Ejecutar simulación',self.run_from_setup,'play',tooltip='Aplicar la configuración y comenzar',name='primary')); box.addWidget(card)

    def _build_topology(self):
        box=self.add_page('topology'); box.addWidget(label('Exploración topológica','section')); box.addWidget(label('Elige un pozo para comparar el orden de visita.','muted',True)); box.addSpacing(8)
        box.addWidget(label('Pozo de origen','muted')); self.origin=QComboBox(); box.addWidget(self.origin)
        row=QWidget(); r=layout(row,True,spacing=6); r.addWidget(button('BFS',lambda:self.start_walk('BFS'),'network')); r.addWidget(button('DFS',lambda:self.start_walk('DFS'),'network')); box.addWidget(row)
        box.addWidget(button('Ruta a PTAR',self.route,'center')); box.addWidget(button('Limpiar recorrido',self.clear_walk,'reset'))
        self.walk_info=label('Selecciona un recorrido.','accent',True); box.addWidget(self.walk_info); self.walk_seq=label('','muted',True); self.walk_seq.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse); box.addWidget(self.walk_seq); box.addStretch()

    def _build_analysis(self):
        box=self.add_page('analysis'); box.addWidget(label('Análisis hidráulico','section')); self.compare_button=button('Comparar escenarios',self.compare,'analysis',name='primary'); box.addWidget(self.compare_button)
        self.secondary_metrics={}
        for key,title in [('transit','Volumen en tuberías'),('events','Eventos en tránsito'),('over','Tuberías sobrecargadas')]:
            row=QWidget(); r=layout(row,True,spacing=8); r.addWidget(label(title,'muted')); r.addStretch(); value=label('—','accent'); r.addWidget(value); box.addWidget(row); self.secondary_metrics[key]=value
        self.compare_info=label('','muted',True); box.addWidget(self.compare_info)
        self.comparison = QTableWidget(0,4)
        self.comparison.setHorizontalHeaderLabels(['Lluvia\nmm/h','PTAR\nm³','Tramos\n>100 %','Desborde\nm³'])
        header = self.comparison.horizontalHeader()
        header.setFixedHeight(44)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.comparison.verticalHeader().hide()
        self.comparison.setShowGrid(False)
        self.comparison.setAlternatingRowColors(True)
        self.comparison.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        box.addWidget(self.comparison,1)
        self.comparison_space = QWidget()
        box.addWidget(self.comparison_space,1)
        self.comparison.hide()

    def _build_reports(self):
        box=self.add_page('reports'); box.addWidget(label('Reportes y exportación','section'))
        box.addWidget(label('Prepara los datos de la simulación para revisarlos o compartirlos.','muted',True)); box.addSpacing(6)
        self.report_context=label('','accent',True); box.addWidget(self.report_context); box.addSpacing(4)
        instant=panel('subpanel'); il=layout(instant,margins=(12,12,12,12),spacing=7)
        il.addWidget(label('Estado del instante','section')); il.addWidget(label('Tuberías, caudales y utilización del tiempo seleccionado.','muted',True))
        il.addWidget(button('Exportar instante',lambda:self.export(False),'report')); box.addWidget(instant)
        history=panel('subpanel'); hl=layout(history,margins=(12,12,12,12),spacing=7)
        hl.addWidget(label('Historial de la sesión','section')); hl.addWidget(label('Todos los instantes de las corridas de esta sesión.','muted',True))
        hl.addWidget(button('Exportar historial',lambda:self.export(True),'report')); box.addWidget(history); box.addStretch()

    def _build_settings(self):
        box=self.add_page('settings'); box.addWidget(label('Configuración','section'))
        box.addWidget(label('Personaliza la lectura del plano y revisa los parámetros de lluvia.','muted',True)); box.addSpacing(8)
        self.pipe_labels=button('Mostrar identificadores de tuberías',self.toggle_pipe_labels,'network'); self.pipe_labels.setCheckable(True); self.pipe_labels.setChecked(self.canvas.show_pipe_ids); box.addWidget(self.pipe_labels)
        box.addWidget(label('Activa o desactiva las etiquetas P de las conexiones.','muted',True))
        box.addSpacing(12); box.addWidget(button('Restablecer vista del plano',self.canvas.fit_network,'fit'))
        box.addSpacing(12); box.addWidget(button('Configurar precipitación',lambda:self.select_page('simulation'),'settings')); box.addStretch()

    def toggle_pipe_labels(self, checked):
        self.canvas.show_pipe_ids=checked
        self.canvas.update()

    def select_page(self,key):
        self.pages.setCurrentIndex(self.page_index[key])
        for k,v in self.nav.items(): v.setChecked(k==key)

    def toggle_context(self): self.context.setVisible(not self.context.isVisible())
    def toggle_full(self): self.showNormal() if self.isFullScreen() else self.showFullScreen()
    def keyPressEvent(self,event):
        if event.key()==Qt.Key.Key_Escape and self.isFullScreen(): self.showNormal(); return
        super().keyPressEvent(event)

    def populate_network(self):
        self.clear_comparison()
        self.network_status_text.setText('Red cargada')
        self.network_status_dot.setStyleSheet('background:#24dc73; border-radius:4px;')
        self.set_network_controls(True)
        g=self.controller.graph; self.canvas.set_network(g)
        counts=f'{g.pipe_count()} tuberías · {g.node_count()} pozos'
        self.net_status.setToolTip(counts); self.net_status.setAccessibleName(f'Red cargada. {counts}')
        self.scenario.blockSignals(True); self.scenario.clear()
        for sid,info in sorted(g.scenarios.items()): self.scenario.addItem(f"{info['label']}  ·  {info['intensity_mmh']:g} mm/h",sid)
        self.scenario.setCurrentIndex(self.scenario.findData(self.controller.simulator.scenario)); self.scenario.blockSignals(False)
        self.origin.clear(); self.origin.addItems(sorted((n.node_id for n in g.all_nodes()),key=lambda x:(not x.isdigit(),int(x) if x.isdigit() else x)))
        self.clear_walk()
        self.choose('node', g.sources[0])

    def load_dialog(self):
        path,_=QFileDialog.getOpenFileName(self,'Cargar red','','Archivos de red (*.xlsx *.csv)')
        if path:
            try:
                self.pause_sim(); self.controller.load(path); self.duration.setValue(120); self.interval.setValue(60); self.populate_network(); self.render_snapshot(self.controller.snapshot)
            except Exception as e:  # noqa: BLE001 - frontera de archivo seleccionada por el usuario
                QMessageBox.critical(self,'Error de carga',str(e))

    def scenario_changed(self,_index):
        if self.scenario.currentData() is not None:
            previous = self.controller.simulator.scenario
            if not self.reset():
                self.scenario.blockSignals(True)
                self.scenario.setCurrentIndex(self.scenario.findData(previous))
                self.scenario.blockSignals(False)

    def reset(self):
        self.pause_sim()
        try:
            snap=self.controller.reset(self.scenario.currentData(),self.duration.value(),self.interval.value())
            self.render_snapshot(snap)
            return True
        except ValueError as e:
            QMessageBox.warning(self,'Configuración inválida',str(e))
            return False

    def start(self):
        sim=self.controller.simulator
        if sim.current_tick==0 or sim.is_finished:
            if not self.reset(): return
            sim=self.controller.simulator
        if sim.is_finished: return
        self.play.setEnabled(False); self.pause.setEnabled(True); self.update_speed()

    def run_from_setup(self):
        if self.reset():
            self.play.setEnabled(False)
            self.pause.setEnabled(True)
            self.update_speed()

    def pause_sim(self): self.timer.stop(); self.play.setEnabled(True); self.pause.setEnabled(False)
    def update_speed(self):
        if self.timer.isActive() or not self.play.isEnabled(): self.timer.start(max(40,int(1000/(float(self.speed.currentText().rstrip('×'))*2))))
    def advance(self):
        snap=self.controller.step(); self.render_snapshot(snap)
        if self.controller.simulator.is_finished: self.pause_sim()
    def history_step(self,delta):
        self.pause_sim(); target=self.controller.snapshot.tick+delta; sim=self.controller.simulator
        if 0<=target<sim.history.size(): self.render_snapshot(self.controller.at(target))
        elif delta>0 and not sim.is_finished: self.advance()
    def scrub(self,value):
        latest=max(0,self.controller.simulator.history.size()-1)
        self.pause_sim()
        self.render_snapshot(self.controller.at(min(value,latest)))

    def render_snapshot(self,snap):
        self.controller.snapshot=snap; self.canvas.set_snapshot(snap); sim=self.controller.simulator
        self.slider.blockSignals(True)
        self.slider.setRange(0,sim.total_ticks)
        self.slider.setEnabled(sim.history.size()>1)
        self.slider.setValue(snap.tick)
        self.slider.blockSignals(False)
        self.time.setText(f'{snap.elapsed_seconds/60:g} / {sim.total_ticks*sim.DELTA_T_SECONDS/60:g} min')
        info=self.controller.graph.scenarios[sim.scenario]; g=self.controller.graph
        self.report_context.setText(f"{info['label']}  ·  {snap.elapsed_seconds/60:g} min")
        q = rational_method(g.runoff_coefficient, info['intensity_mmh'], g.drainage_area) if snap.tick else 0.0
        discharge = snap.node_states[g.sink][5]
        balance = f'{100-snap.mass_error:.2f} %' if snap.total_inflow > 0 else '—'
        for key,value in {'rain':f'{q:.3f} m³/s','in':f'{snap.total_inflow:,.1f} m³','out':f'{discharge:,.3f} m³/s','transit':f'{snap.transit_volume:,.1f} m³','events':str(snap.pending_events),'over':str(len(snap.overloaded_pipes())),'mass':balance}.items(): self.metrics[key].setText(value)
        self.metrics['mass'].setToolTip(
            f'Error de conservación: {snap.mass_error:.3g} %' if snap.total_inflow > 0
            else 'Sin volumen de entrada para calcular el balance porcentual'
        )
        self.refresh_critical_pipes()
        if self.selected: self.update_details()
        self.refresh_comparison()

    def refresh_critical_pipes(self):
        snapshot = self.controller.snapshot
        if snapshot is None:
            return
        sim = self.controller.simulator
        by_usage = self.critical_mode.currentData() == 'utilization'
        rows = []
        for pipe_id, flow, demand, _ in sim.get_critical_pipes_sorted(
            snapshot.tick, by_utilization=by_usage,
        ):
            usage = sim.graph.get_pipe(pipe_id).transport_utilization(flow)
            included = usage > 75 if by_usage else demand > 100
            if included:
                state = 'Excedida' if demand > 100 else 'Al límite'
                rows.append((pipe_id, f'{usage:.0f} %', f'{demand:.0f} %', state))
        self.crit_table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            for j, value in enumerate(row):
                self.crit_table.setItem(i, j, QTableWidgetItem(value))

    def clear_details(self):
        self.detail_icon.clear()
        for a,b in self.detail_cells: a.hide(); b.hide()

    def choose(self,kind,key):
        self.selected=(kind,key); self.canvas.selected_item=self.selected
        self.canvas.update()
        if kind=='node': self.origin.setCurrentText(key)
        self.update_details()

    def update_details(self):
        kind,key=self.selected; g=self.controller.graph; snap=self.controller.snapshot; sim=self.controller.simulator
        if kind=='pipe':
            p=g.get_pipe(key); q,u,_=snap.pipe_states[key]; self.detail_title.setText(f'Tubería {key}'); data=[('Nodo inicial',p.from_node),('Nodo final',p.to_node),('Diámetro',f'{p.diameter:.4f} m'),('Longitud',f'{p.length:.2f} m'),('Pendiente',f'{p.slope:.4f} m/m'),('Rugosidad n',f'{p.n_manning:.4f}'),('Capacidad máxima',f'{p.q_max:.4f} m³/s'),('Q transportado',f'{q:.4f} m³/s'),('Tránsito',f'{p.transit_steps*sim.DELTA_T_SECONDS/60:g} min'),('Utilización',f'{p.transport_utilization(q):.1f} %'),('Demanda/capacidad',f'{u:.1f} %'),('Estado','Sobrecarga' if u>100 else 'Operativa')]
        else:
            n=g.get_node(key); st,ov,lvl,fill,qin,qout=snap.node_states[key]; self.detail_title.setText(f'Pozo {key} · {n.tipo()}'); data=[('Entrantes',', '.join(p.pipe_id for p in n.adj_in) or '—'),('Salientes',', '.join(p.pipe_id for p in n.adj_out) or '—'),('Caudal de entrada',f'{qin:.4f} m³/s'),('Caudal de salida',f'{qout:.4f} m³/s'),('Almacenado',f'{st:.2f} m³'),('Capacidad',f'{n.max_storage:.2f} m³'),('Nivel',f'{lvl:.2f} m'),('Llenado',f'{fill:.1f} %'),('Desborde',f'{ov:.2f} m³')]
        self.clear_details()
        self.detail_icon.setPixmap(icon('pipe' if kind=='pipe' else 'manhole', COLORS['accent']).pixmap(22,22))
        for (a,b),(k,v) in zip(self.detail_cells,data): a.setText(k); b.setText(v); a.show(); b.show()

    def search_item(self):
        key=self.search.text().strip().upper(); g=self.controller.graph
        kind='node' if g.get_node(key) else 'pipe' if g.get_pipe(key) else None
        if not kind: QMessageBox.information(self,'Búsqueda','No se encontró ese identificador.'); return
        self.choose(kind,key)
        self.canvas.center_item()
        self.canvas.update()
        self.select_page('simulation')
    def center_selected(self):
        if not self.canvas.center_item(): QMessageBox.information(self,'Centrar','Selecciona primero un pozo o tubería.')

    def start_walk(self,mode):
        self.walk_timer.stop(); key=self.origin.currentText(); g=self.controller.graph
        self.walk=g.bfs(key)[0] if mode=='BFS' else g.dfs(key); self.walk_step=0
        self.walk_seq.setText(', '.join(self.walk)); self.walk_info.setText(f'{mode} desde {key}'); self.canvas.route_pipes.clear(); self.walk_timer.start(350); self.animate_walk()
    def animate_walk(self):
        if self.walk_step>=len(self.walk): self.walk_timer.stop(); return
        self.walk_step+=1; self.canvas.visit_order=self.walk[:self.walk_step]; self.canvas.update(); self.walk_info.setText(f'Visita {self.walk_step} de {len(self.walk)}  ·  pozo {self.walk[self.walk_step-1]}')
    def clear_walk(self):
        self.walk_timer.stop(); self.walk=[]; self.canvas.visit_order=[]; self.canvas.route_pipes.clear(); self.canvas.update()
        if hasattr(self,'walk_info'): self.walk_info.setText('Selecciona un recorrido.'); self.walk_seq.setText('')
    def route(self):
        self.clear_walk(); g=self.controller.graph; start=self.origin.currentText()
        if not g.is_connected_to_sink(start,g.sink): self.walk_info.setText('No hay ruta hacia PTAR desde este pozo.'); return
        path,delay=g.dijkstra_max_delay(start,g.sink)
        for a,b in pairwise(path):
            p=next((p for p in g.get_node(a).adj_out if p.to_node==b),None)
            if p: self.canvas.route_pipes.add(p.pipe_id)
        self.canvas.visit_order=path; self.canvas.update(); self.walk_info.setText(f'Retardo máximo estimado: {delay*self.controller.simulator.DELTA_T_SECONDS/60:g} min'); self.walk_seq.setText(' → '.join(path))

    def clear_comparison(self):
        self.comparison_active = False
        self.comparison.setRowCount(0)
        self.comparison.hide()
        self.comparison_space.show()
        self.compare_info.clear()
        self.compare_button.setEnabled(True)

    def compare(self):
        self.comparison_active = True
        self.compare_button.setEnabled(False)
        self.refresh_comparison()

    def refresh_comparison(self):
        if not self.comparison_active:
            return
        snapshot = self.controller.snapshot
        runs = self.controller.scenario_runs()
        recorded = self.controller.scenario_snapshots_at(snapshot.elapsed_seconds, runs)
        scenarios = sorted(self.controller.graph.scenarios.items())
        self.comparison.setRowCount(len(scenarios))
        for row, (scenario, info) in enumerate(scenarios):
            result = recorded.get(scenario)
            run = runs.get(scenario)
            if result is not None:
                values = (f'{result.total_outflow:.1f}', str(len(result.overloaded_pipes())),
                          f'{sum(state[1] for state in result.node_states.values()):.1f}')
            else:
                values = ('—', '—', '—') if run is not None else ('0.0', '0', '0.0')
            for column, value in enumerate((f"{info['intensity_mmh']:g}", *values)):
                cell = QTableWidgetItem(value)
                cell.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if result is None:
                    cell.setForeground(QColor(COLORS['muted']))
                    if run is None:
                        cell.setToolTip('Escenario sin ejecutar')
                    else:
                        last = run.current_tick * run.DELTA_T_SECONDS / 60
                        cell.setToolTip(f'Sin registro en este instante. Último registro: {last:g} min')
                self.comparison.setItem(row, column, cell)
        self.comparison_space.hide()
        self.comparison.show()
        self.compare_info.setText(f'{snapshot.elapsed_seconds / 60:g} min')

    def export(self,history):
        runs = self.controller.session_runs() if history else None
        if history and not runs:
            QMessageBox.information(self, 'Historial', 'Todavía no hay corridas en esta sesión.')
            return
        name = 'historial' if history else 'instante'
        path, selected_filter = QFileDialog.getSaveFileName(
            self, 'Guardar reporte', name, 'Excel (*.xlsx);;CSV (*.csv)',
        )
        if not path: return
        if not Path(path).suffix:
            path += '.csv' if selected_filter.startswith('CSV') else '.xlsx'
        try:
            if history: export_session_history(runs,path)
            else: export_pipes_report(self.controller.simulator,path,self.controller.snapshot.tick)
            QMessageBox.information(self,'Reporte guardado','El reporte se guardó correctamente.')
        except OSError as e: QMessageBox.critical(self,'Error al guardar',str(e))
    def closeEvent(self,event):
        self.timer.stop(); self.walk_timer.stop(); super().closeEvent(event)


def launch():
    app=QApplication.instance() or QApplication(sys.argv)
    app.setFont(QFont('Segoe UI',10))
    win=HydroWindow(); win.show()
    return app.exec()
