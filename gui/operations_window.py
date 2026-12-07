"""Centro de operaciones: presentación Tk sobre el motor y grafo existentes."""
import queue
import threading
import tkinter as tk
from copy import deepcopy
from itertools import pairwise
from tkinter import messagebox, ttk

from core.model.hydrology import rational_method
from core.model.loader import load_graph, validate_graph
from core.simulation.comparison import compare_scenarios
from gui.main_window import THEME, BicentenarioApp

THEME.update({
    'bg_app': '#070D16', 'bg_panel': '#0B1422', 'bg_card': '#101D2D',
    'border': '#203247', 'border_light': '#203247', 'text_main': '#F1F5F9',
    'text_muted': '#A6B7CB', 'text_dim': '#8398AD', 'accent': '#00B4D8',
    'accent_bg': '#1474BC', 'canvas_bg': '#081322', 'grid_line': '#243448',
    'input_bg': '#142337', 'node_fill': '#101D2D', 'node_stroke': '#D6E5F2',
    'source_fill': '#10291E', 'source_stroke': '#22C55E',
    'sink_fill': '#271A3B', 'sink_stroke': '#C084FC', 'pipe_idle': '#55708A',
    'pipe_c1': '#22C55E', 'pipe_c2': '#EAB308', 'pipe_c3': '#F97316',
    'pipe_c4': '#EF4444', 'pipe_c5': '#A52B35', 'highlight': '#00C7E9',
})


class OperationsWindow(BicentenarioApp):
    """Nueva composición visual que reutiliza los controles y cálculos existentes."""

    def _label(self, parent, text='', size=10, color='text_main', bold=False, **kw):
        return tk.Label(parent, text=text, bg=parent.cget('bg'), fg=THEME[color],
                        font=('Segoe UI', size, 'bold' if bold else 'normal'), **kw)

    def _button(self, parent, text, command, primary=False, **kw):
        return tk.Button(parent, text=text, command=command, relief=tk.FLAT, cursor='hand2',
                         bg=THEME['accent_bg'] if primary else THEME['input_bg'],
                         fg=THEME['text_main'], activebackground=THEME['border'],
                         activeforeground=THEME['text_main'], font=('Segoe UI', 9, 'bold'),
                         padx=10, pady=6, **kw)

    def _build_interface(self):
        self._walk_after = None
        self._walk_order = []
        self._walk_index = 0
        self._nav_buttons = {}
        self._nav_collapsed = False
        self._inspector_open = True
        style = ttk.Style(self)
        style.theme_use('clam')
        style.configure('TNotebook', background=THEME['bg_panel'], borderwidth=0)
        style.configure('TNotebook.Tab', background=THEME['input_bg'], foreground=THEME['text_muted'], padding=(9, 7), font=('Segoe UI', 9))
        style.map('TNotebook.Tab', background=[('selected', THEME['border'])], foreground=[('selected', THEME['text_main'])])
        style.configure('TCombobox', fieldbackground=THEME['input_bg'], background=THEME['input_bg'], foreground=THEME['text_main'], arrowcolor=THEME['text_main'])
        style.map('TCombobox', fieldbackground=[('readonly', THEME['input_bg'])], foreground=[('readonly', THEME['text_main'])])
        style.configure('Treeview', background=THEME['bg_panel'], fieldbackground=THEME['bg_panel'], foreground=THEME['text_main'], rowheight=27, borderwidth=0)
        style.configure('Treeview.Heading', background=THEME['input_bg'], foreground=THEME['text_muted'], relief='flat')

        self.nav = tk.Frame(self, bg=THEME['bg_panel'], width=172, highlightbackground=THEME['border'], highlightthickness=1)
        self.nav.pack(side=tk.LEFT, fill=tk.Y)
        self.nav.pack_propagate(False)
        brand = tk.Frame(self.nav, bg=THEME['bg_panel'])
        brand.pack(fill=tk.X, padx=14, pady=(20, 28))
        self._label(brand, '◈', 22, 'accent', True).pack(side=tk.LEFT, padx=(0, 8))
        self.brand_text = self._label(brand, 'HydroFlow\nRed hidráulica', 9, bold=True, justify=tk.LEFT)
        self.brand_text.pack(side=tk.LEFT)
        for key, symbol, caption in [
            ('simulation', '▷', 'Simulación'), ('topology', '◇', 'Topología'),
            ('analysis', '▤', 'Análisis hidráulico'), ('reports', '▣', 'Reportes'),
            ('settings', '⚙', 'Configuración')]:
            button = self._button(self.nav, f'{symbol}   {caption}', lambda k=key: self._select_section(k), anchor='w')
            button.pack(fill=tk.X, padx=8, pady=3)
            self._nav_buttons[key] = (button, symbol, caption)
        self.nav_toggle = self._button(self.nav, '‹   Contraer menú', self._toggle_nav, anchor='w')
        self.nav_toggle.pack(side=tk.BOTTOM, fill=tk.X, padx=8, pady=12)
        self.nav_footer = self._label(self.nav, 'CIUDAD BICENTENARIO\nCartagena de Indias', 8, 'text_muted', justify=tk.LEFT, anchor='w')
        self.nav_footer.pack(side=tk.BOTTOM, fill=tk.X, padx=15, pady=15)

        shell = tk.Frame(self, bg=THEME['bg_app'])
        shell.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        head = tk.Frame(shell, bg=THEME['bg_app'], height=68)
        head.pack(fill=tk.X, padx=14, pady=(8, 4))
        self._label(head, 'Red de Alcantarillado', 18, bold=True).pack(side=tk.LEFT, padx=(0, 12))
        self._label(head, 'Ciudad Bicentenario  /  Modelo de simulación', 9, 'text_muted').pack(side=tk.LEFT)
        self._button(head, 'Cargar red', self._on_load_network_dialog).pack(side=tk.RIGHT)
        self._button(head, 'Buscar', self._on_search_item).pack(side=tk.RIGHT, padx=(3, 8))
        self.search_entry = tk.Entry(head, width=8, bg=THEME['input_bg'], fg=THEME['text_main'],
                                     insertbackground=THEME['text_main'], relief=tk.FLAT, font=('Segoe UI', 10))
        self.search_entry.pack(side=tk.RIGHT, ipady=5)
        self.search_entry.bind('<Return>', lambda _event: self._on_search_item())
        self.lbl_head_status = self._label(head, 'Preparando red…', 9, 'accent')
        self.lbl_head_status.pack(side=tk.RIGHT, padx=12)

        # Telemetría continua: una sola superficie, valores extraídos de instantáneas reales.
        telemetry = tk.Frame(shell, bg=THEME['bg_panel'], height=72, highlightbackground=THEME['border'], highlightthickness=1)
        telemetry.pack(side=tk.BOTTOM, fill=tk.X, padx=14, pady=(4, 10))
        telemetry.pack_propagate(False)
        self.metric_widgets = {}
        for key, caption in [('rain', 'APORTE DE LLUVIA'), ('q_inflow', 'VOLUMEN LLUVIA'),
                             ('q_outflow', 'DESCARGA PTAR'), ('water_net', 'EN TUBERÍAS'),
                             ('events', 'EVENTOS'), ('overloads', 'SOBRECARGAS'), ('balance', 'BALANCE DE MASA')]:
            cell = tk.Frame(telemetry, bg=THEME['bg_panel'], highlightbackground=THEME['border'], highlightthickness=1)
            cell.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
            self._label(cell, caption, 7, 'text_muted').pack(anchor='w', padx=8, pady=(9, 1))
            value = self._label(cell, '—', 10, bold=True, anchor='w')
            value.pack(fill=tk.X, padx=8)
            self.metric_widgets[key] = value
        self.metric_widgets['time'] = tk.Label(self, bg=THEME['bg_app'])
        self.lbl_mass_balance = self.metric_widgets['balance']
        self.lbl_scen_summary_q = self.metric_widgets['rain']

        timeline = tk.Frame(shell, bg=THEME['bg_panel'], height=62, highlightbackground=THEME['border'], highlightthickness=1)
        timeline.pack(side=tk.BOTTOM, fill=tk.X, padx=14, pady=4)
        timeline.pack_propagate(False)
        self.lbl_time_badge = self._label(timeline, 't = 0 min', 11, 'text_main', True)
        self.lbl_time_badge.pack(side=tk.LEFT, padx=10)
        self.btn_play = self._button(timeline, '▶', self._on_play, primary=True, width=2)
        self.btn_play.pack(side=tk.LEFT, padx=2, pady=8)
        self.btn_pause = self._button(timeline, 'Ⅱ', self._on_pause, width=2, state=tk.DISABLED)
        self.btn_pause.pack(side=tk.LEFT, padx=2, pady=8)
        for text, cmd in [('↺', self._on_reset), ('‹', self._step_backward), ('›', self._step_forward)]:
            self._button(timeline, text, cmd, width=2).pack(side=tk.LEFT, padx=2, pady=8)
        self.time_slider = ttk.Scale(timeline, from_=0, to=120, orient=tk.HORIZONTAL, variable=self.tick_var, command=self._on_slider_scrub)
        self.time_slider.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=12)
        self._label(timeline, 'Velocidad', 8, 'text_muted').pack(side=tk.LEFT)
        speed = ttk.Combobox(timeline, values=('0.5', '1.0', '2.0', '4.0', '8.0'), textvariable=self.speed_var, width=5, state='readonly')
        speed.pack(side=tk.LEFT, padx=8)

        work = tk.Frame(shell, bg=THEME['bg_app'])
        work.pack(fill=tk.BOTH, expand=True, padx=14, pady=4)
        self.right = tk.Frame(work, bg=THEME['bg_panel'], width=320, highlightbackground=THEME['border'], highlightthickness=1)
        self.right.pack(side=tk.RIGHT, fill=tk.Y, padx=(10, 0))
        self.right.pack_propagate(False)
        self._build_context(self.right)
        self._build_center_canvas(work)
        # La leyenda permanece fuera del trazado para no cubrir la red.
        legend = tk.Frame(shell, bg=THEME['bg_app'])
        legend.pack(side=tk.BOTTOM, fill=tk.X, padx=18)
        self._label(legend, 'Demanda / capacidad', 8, 'text_muted', True).pack(side=tk.LEFT, padx=(0, 12))
        for key, text in [('pipe_c1', '0–25%'), ('pipe_c2', '>25–50%'), ('pipe_c3', '>50–75%'), ('pipe_c4', '>75–100%'), ('pipe_c5', '>100%')]:
            tk.Label(legend, text='●', fg=THEME[key], bg=THEME['bg_app'], font=('Segoe UI', 9)).pack(side=tk.LEFT)
            self._label(legend, text, 8, 'text_muted').pack(side=tk.LEFT, padx=(3, 10))
        self._select_section('simulation')

    def _build_context(self, parent):
        top = tk.Frame(parent, bg=THEME['bg_panel'])
        top.pack(fill=tk.X, padx=10, pady=(10, 5))
        self._label(top, 'PANEL DE TRABAJO', 8, 'text_muted', True).pack(side=tk.LEFT)
        self._button(top, 'Ocultar', self._toggle_inspector).pack(side=tk.RIGHT)
        tabs = tk.Frame(parent, bg=THEME['bg_panel'])
        tabs.pack(fill=tk.X, padx=8, pady=3)
        self.inspect_tab = self._button(tabs, 'Inspección', lambda: self._show_view('inspection'))
        self.inspect_tab.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 2))
        self.critical_tab = self._button(tabs, 'Tuberías críticas', lambda: self._show_view('critical'))
        self.critical_tab.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(2, 0))
        settings_strip = tk.Frame(parent, bg=THEME['bg_card'], highlightbackground=THEME['border'], highlightthickness=1)
        self.settings_strip = settings_strip
        settings_strip.pack(side=tk.BOTTOM, fill=tk.X, padx=8, pady=8)
        self._label(settings_strip, 'Escenario de precipitación', 9, 'text_main', True).pack(anchor='w', padx=8, pady=(7, 3))
        self.scenario_combo = ttk.Combobox(settings_strip, state='readonly')
        self.scenario_combo.pack(fill=tk.X, padx=8, pady=(0, 5))
        self.scenario_combo.bind('<<ComboboxSelected>>', self._select_scenario)
        controls = tk.Frame(settings_strip, bg=THEME['bg_card'])
        controls.pack(fill=tk.X, padx=8, pady=(0, 7))
        for title, var, suffix in [('Duración', self.total_ticks_var, 'min'), ('Intervalo', self.interval_var, 's')]:
            self._label(controls, title, 8, 'text_muted').pack(side=tk.LEFT)
            tk.Spinbox(controls, from_=10, to=9999, increment=10, textvariable=var, width=4,
                       bg=THEME['input_bg'], fg=THEME['text_main'], insertbackground=THEME['text_main'],
                       relief=tk.FLAT).pack(side=tk.LEFT, padx=(4, 2))
            self._label(controls, suffix, 8, 'text_muted').pack(side=tk.LEFT, padx=(0, 8))
        self.notebook = tk.Frame(parent, bg=THEME['bg_panel'])
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)
        self.views = {}
        for key, title in [('inspection', 'Inspección'), ('critical', 'Críticas'), ('topology', 'Topología'),
                           ('analysis', 'Análisis'), ('reports', 'Reportes'), ('settings', 'Ajustes')]:
            frame = tk.Frame(self.notebook, bg=THEME['bg_panel'])
            frame.place(relx=0, rely=0, relwidth=1, relheight=1)
            self.views[key] = frame

        panel = self.views['inspection']
        self.lbl_tech_title = self._label(panel, 'Selecciona una tubería o pozo', 11, 'accent', True, anchor='w', wraplength=285, justify='left')
        self.lbl_tech_title.pack(fill=tk.X, padx=8, pady=(14, 10))
        detail_canvas = tk.Canvas(panel, bg=THEME['bg_panel'], highlightthickness=0)
        detail_scroll = tk.Scrollbar(panel, orient=tk.VERTICAL, command=detail_canvas.yview, width=12)
        detail_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        detail_canvas.pack(fill=tk.BOTH, expand=True, padx=(8, 0))
        detail_canvas.configure(yscrollcommand=detail_scroll.set)
        self.detail_frame = tk.Frame(detail_canvas, bg=THEME['bg_panel'])
        detail_window = detail_canvas.create_window((0, 0), window=self.detail_frame, anchor='nw')
        self.detail_frame.bind('<Configure>', lambda _e: detail_canvas.configure(scrollregion=detail_canvas.bbox('all')))
        detail_canvas.bind('<Configure>', lambda event: detail_canvas.itemconfigure(detail_window, width=event.width))
        self.detail_rows = []
        for _ in range(11):
            row = tk.Frame(self.detail_frame, bg=THEME['bg_panel'])
            row.pack(fill=tk.X, pady=2)
            left = self._label(row, '', 9, 'text_muted', anchor='w')
            left.pack(side=tk.LEFT)
            right = self._label(row, '', 9, 'text_main', anchor='e')
            right.pack(side=tk.RIGHT)
            self.detail_rows.append((left, right))

        panel = self.views['critical']
        self._label(panel, 'Tuberías con mayor demanda', 11, bold=True).pack(anchor='w', padx=8, pady=(14, 2))
        self._label(panel, 'Demanda / capacidad · instante actual', 8, 'text_muted').pack(anchor='w', padx=8, pady=(0, 10))
        self.critical_item_widgets = []
        for _ in range(5):
            row = tk.Frame(panel, bg=THEME['bg_card'])
            row.pack(fill=tk.X, padx=8, pady=2)
            a = self._label(row, '—', 10, bold=True, width=5, anchor='w'); a.pack(side=tk.LEFT, padx=8, pady=8)
            b = self._label(row, '0.0%', 10, 'accent', anchor='w'); b.pack(side=tk.LEFT, fill=tk.X, expand=True)
            bar = tk.Label(row, bg=THEME['bg_card'])
            tag = self._label(row, 'Baja', 8, 'pipe_c1', bold=True); tag.pack(side=tk.RIGHT, padx=8)
            self.critical_item_widgets.append((row, a, b, bar, tag))

        panel = self.views['topology']
        self._label(panel, 'Explorar la red dirigida', 11, bold=True).pack(anchor='w', padx=8, pady=(14, 8))
        self._label(panel, 'Pozo de origen', 9, 'text_muted').pack(anchor='w', padx=8)
        self.start_node = ttk.Combobox(panel, state='readonly', width=18)
        self.start_node.pack(fill=tk.X, padx=8, pady=(3, 10))
        row = tk.Frame(panel, bg=THEME['bg_panel']); row.pack(fill=tk.X, padx=8)
        self._button(row, 'BFS · amplitud', lambda: self._start_walk('BFS')).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 3))
        self._button(row, 'DFS · profundidad', lambda: self._start_walk('DFS')).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(3, 0))
        row = tk.Frame(panel, bg=THEME['bg_panel']); row.pack(fill=tk.X, padx=8, pady=6)
        self._button(row, 'Ruta a PTAR', self._route_query).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 3))
        self._button(row, 'Limpiar', self._clear_highlight).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(3, 0))
        self.lbl_algo_title = self._label(panel, 'Selecciona un pozo y un recorrido', 9, 'accent', True, anchor='w', wraplength=280, justify='left'); self.lbl_algo_title.pack(fill=tk.X, padx=8, pady=(14, 3))
        self.lbl_algo_meta = self._label(panel, '', 8, 'text_muted', anchor='w', wraplength=280, justify='left'); self.lbl_algo_meta.pack(fill=tk.X, padx=8)
        self.lbl_algo_seq = self._label(panel, 'El mapa mostrará el orden de visita.', 9, 'text_main', anchor='nw', wraplength=280, justify='left'); self.lbl_algo_seq.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        panel = self.views['analysis']
        self._label(panel, 'Análisis del instante', 11, bold=True).pack(anchor='w', padx=8, pady=(14, 8))
        self.lbl_scen_summary_status = self._label(panel, 'Sin resultados', 9, 'text_muted', wraplength=275, justify='left', anchor='w'); self.lbl_scen_summary_status.pack(fill=tk.X, padx=8, pady=8)
        self._label(panel, 'El balance incluye agua descargada, en tránsito, almacenada y desbordada.', 9, 'text_muted', wraplength=270, justify='left').pack(anchor='w', padx=8, pady=10)
        self._button(panel, 'Comparar escenarios', self._show_scenarios_comparison, primary=True).pack(fill=tk.X, padx=8, pady=6)

        panel = self.views['reports']
        self._label(panel, 'Exportar resultados', 11, bold=True).pack(anchor='w', padx=8, pady=(14, 8))
        self._label(panel, 'El informe instantáneo usa el tiempo seleccionado en la línea temporal.', 9, 'text_muted', wraplength=270, justify='left').pack(anchor='w', padx=8, pady=8)
        self._button(panel, 'Exportar instante · CSV', self._export_instant_csv).pack(fill=tk.X, padx=8, pady=4)
        self._button(panel, 'Exportar historial · CSV', self._export_history_csv).pack(fill=tk.X, padx=8, pady=4)
        self._button(panel, 'Comparar escenarios', self._show_scenarios_comparison).pack(fill=tk.X, padx=8, pady=4)

        panel = self.views['settings']
        self._label(panel, 'Configuración temporal', 11, bold=True).pack(anchor='w', padx=8, pady=(14, 8))
        self._label(panel, 'Al iniciar o reiniciar se aplican la duración y el intervalo.', 8, 'text_muted', wraplength=270, justify='left').pack(anchor='w', padx=8, pady=12)
        self._button(panel, 'Aplicar y reiniciar', self._on_reset, primary=True).pack(fill=tk.X, padx=8)
        self.scenario_cards = {}

    def _select_section(self, key):
        mapping = {'simulation': 'inspection', 'topology': 'topology', 'analysis': 'analysis', 'reports': 'reports', 'settings': 'settings'}
        if not self._inspector_open:
            self._toggle_inspector()
        self._show_view(mapping[key])
        for name, (button, _, _) in self._nav_buttons.items():
            button.config(bg=THEME['accent_bg'] if name == key else THEME['bg_panel'])

    def _show_view(self, key):
        if key in ('inspection', 'critical', 'settings'):
            if not self.settings_strip.winfo_manager():
                self.settings_strip.pack(side=tk.BOTTOM, fill=tk.X, padx=8, pady=8, before=self.notebook)
        else:
            self.settings_strip.pack_forget()
        self.views[key].tkraise()
        self.inspect_tab.config(bg=THEME['accent_bg'] if key == 'inspection' else THEME['input_bg'])
        self.critical_tab.config(bg=THEME['accent_bg'] if key == 'critical' else THEME['input_bg'])

    def _handle_selection(self, cx, cy):
        super()._handle_selection(cx, cy)
        if self._selected_item and self._selected_item[0] == 'node':
            self.start_node.set(self._selected_item[1])

    def _on_search_item(self):
        super()._on_search_item()
        if self._selected_item and self._selected_item[0] == 'node':
            self.start_node.set(self._selected_item[1])

    def _toggle_nav(self):
        self._nav_collapsed = not self._nav_collapsed
        self.nav.configure(width=56 if self._nav_collapsed else 172)
        if self._nav_collapsed:
            self.brand_text.pack_forget(); self.nav_footer.pack_forget()
        else:
            self.brand_text.pack(side=tk.LEFT); self.nav_footer.pack(side=tk.BOTTOM, fill=tk.X, padx=15, pady=15, before=self.nav_toggle)
        for button, symbol, caption in self._nav_buttons.values():
            button.config(text=symbol if self._nav_collapsed else f'{symbol}   {caption}')
        self.nav_toggle.config(text='›' if self._nav_collapsed else '‹   Contraer menú')

    def _toggle_inspector(self):
        if self._inspector_open:
            self.right.pack_forget()
            self._inspector_open = False
            self.show_inspector.pack(side=tk.RIGHT, padx=4)
        else:
            self.show_inspector.pack_forget()
            self.right.pack(side=tk.RIGHT, fill=tk.Y, padx=(10, 0), before=self.canvas.master)
            self._inspector_open = True

    def _build_center_canvas(self, parent):
        super()._build_center_canvas(parent)
        header = self.canvas.master.winfo_children()[0]
        self.show_inspector = self._button(header, 'Mostrar panel', self._toggle_inspector)
        self._button(header, 'Pantalla completa', self._toggle_fullscreen).pack(side=tk.RIGHT, padx=3)
        self._button(header, 'Centrar selección', self._center_selected).pack(side=tk.RIGHT, padx=3)
        self.bind('<Escape>', lambda _e: self.attributes('-fullscreen', False))

    def _toggle_fullscreen(self):
        self.attributes('-fullscreen', not bool(self.attributes('-fullscreen')))

    def _center_selected(self):
        if not self._selected_item:
            messagebox.showinfo('Centrar', 'Selecciona primero una tubería o un pozo.')
            return
        self.search_entry.delete(0, tk.END)
        self.search_entry.insert(0, self._selected_item[1])
        self._on_search_item()

    def _load_network(self, filepath=None):
        import os
        if filepath is None:
            filepath = os.path.join(os.path.dirname(__file__), '..', 'DataSetBicentenario.xlsx')
            if not os.path.exists(filepath):
                filepath = os.path.join(os.path.dirname(__file__), '..', 'DataSetBicentenario.csv')
        graph = load_graph(filepath)
        if not validate_graph(graph):
            raise ValueError('La red no supera la validación de conectividad o ciclos')
        self.graph = graph
        self.scenario_combo['values'] = [f"{sid}. {info['label']} · {info['intensity_mmh']:g} mm/h" for sid, info in sorted(graph.scenarios.items())]
        self.scenario_combo.current(self.scenario_var.get() - 1)
        self.start_node['values'] = sorted((node.node_id for node in graph.all_nodes()), key=lambda x: (not x.isdigit(), int(x) if x.isdigit() else x))
        self.start_node.set(graph.sources[0])
        self.simulator = self._new_simulator(); self.simulator.reset()
        self._render_network_elements(); self._on_scenario_changed()
        self._update_display(self.simulator.history.tail_data())
        self.lbl_head_status.config(text=f'●  Red cargada  ·  {graph.pipe_count()} tuberías  ·  {graph.node_count()} pozos')

    def _select_scenario(self, _event):
        self.scenario_var.set(self.scenario_combo.current() + 1)
        self._on_scenario_changed()

    def _set_details(self, title, values):
        self.lbl_tech_title.config(text=title)
        for index, (label, value) in enumerate(self.detail_rows):
            name, data = values[index] if index < len(values) else ('', '')
            label.config(text=name); value.config(text=data)

    def _update_technical_card(self, pipe_id):
        pipe = self.graph.get_pipe(pipe_id)
        if pipe is None: return
        state = self._display_snapshot.pipe_states.get(pipe_id, (0, 0, '')) if self._display_snapshot else (0, 0, '')
        flow, utilization, _ = state
        status, _ = self._get_status_text_and_fg(utilization)
        self._set_details(f'Tubería {pipe.pipe_id}', [
            ('Nodo inicial', pipe.from_node), ('Nodo final', pipe.to_node), ('Diámetro', f'{pipe.diameter:.4f} m'),
            ('Longitud', f'{pipe.length:.2f} m'), ('Pendiente', f'{pipe.slope:.4f} m/m'),
            ('Rugosidad n', f'{pipe.n_manning:.4f}'), ('Capacidad máxima', f'{pipe.q_max:.4f} m³/s'),
            ('Q transportado', f'{flow:.4f} m³/s'), ('Tiempo de tránsito', f'{pipe.transit_steps * self.simulator.DELTA_T_SECONDS / 60:g} min'),
            ('Demanda / capacidad', f'{utilization:.1f}%'), ('Estado', status)])

    def _update_node_technical_card(self, node_id):
        node = self.graph.get_node(node_id)
        if node is None: return
        state = self._display_snapshot.node_states.get(node_id) if self._display_snapshot else None
        storage, overflow, level, fill, inflow, outflow = state or (0, 0, 0, 0, 0, 0)
        incoming = ', '.join(p.pipe_id for p in node.adj_in) or '—'
        outgoing = ', '.join(p.pipe_id for p in node.adj_out) or '—'
        self._set_details(f'Pozo {node_id} · {node.tipo()}', [
            ('Entrantes', incoming), ('Salientes', outgoing), ('Caudal de entrada', f'{inflow:.4f} m³/s'),
            ('Caudal de salida', f'{outflow:.4f} m³/s'), ('Volumen almacenado', f'{storage:.2f} m³'),
            ('Capacidad del pozo', f'{node.max_storage:.2f} m³'), ('Nivel', f'{level:.2f} m'),
            ('Llenado', f'{fill:.1f}%'), ('Desborde acumulado', f'{overflow:.2f} m³')])

    def _update_display(self, snapshot):
        super()._update_display(snapshot)
        if snapshot is None: return
        info = self.graph.scenarios[self.scenario_var.get()]
        q = rational_method(self.graph.runoff_coefficient, info['intensity_mmh'], self.graph.drainage_area)
        self.metric_widgets['rain'].config(text=f'{q:.2f} m³/s')
        self.lbl_mass_balance.config(text=f'{100 - snapshot.mass_error:.2f}%')
        self.lbl_time_badge.config(text=f'{snapshot.elapsed_seconds / 60:g} / {self.simulator.total_ticks * self.simulator.DELTA_T_SECONDS / 60:g} min')

    def _walk_cancel(self):
        if self._walk_after is not None:
            self.after_cancel(self._walk_after); self._walk_after = None

    def _start_walk(self, mode):
        self._walk_cancel()
        start = self.start_node.get()
        if not self.graph.get_node(start):
            messagebox.showerror('Recorrido', 'Selecciona un pozo de origen válido.')
            return
        self._walk_order = self.graph.bfs(start)[0] if mode == 'BFS' else self.graph.dfs(start)
        self._walk_index = 0
        self._walk_mode = mode
        self._highlighted_pipes.clear(); self._highlighted_nodes.clear()
        self.lbl_algo_title.config(text=f'{mode} desde el pozo {start}')
        self.lbl_algo_seq.config(text=', '.join(self._walk_order))
        self._walk_next()

    def _walk_next(self):
        self._walk_after = None
        if self._walk_index >= len(self._walk_order): return
        self._walk_index += 1
        visited = self._walk_order[:self._walk_index]
        self._highlighted_nodes = set(visited)
        self._render_network_elements()
        if self._display_snapshot: self._update_display(self._display_snapshot)
        for number, node_id in enumerate(visited, 1):
            info = self.node_items.get(node_id)
            if info:
                x, y, radius = info[2]
                self.canvas.create_text(x + radius + 7, y - radius - 3, text=str(number), fill=THEME['accent'], font=('Segoe UI', 8, 'bold'))
        self.lbl_algo_meta.config(text=f'Visita {self._walk_index} de {len(self._walk_order)} · pozo {visited[-1]}')
        if self._walk_index < len(self._walk_order):
            self._walk_after = self.after(400, self._walk_next)

    def _route_query(self):
        self._walk_cancel()
        start = self.start_node.get()
        sink = self.graph.sink
        if not self.graph.is_connected_to_sink(start, sink):
            self.lbl_algo_title.config(text=f'No hay ruta de {start} a {sink}')
            self.lbl_algo_meta.config(text='Sumidero inalcanzable')
            self.lbl_algo_seq.config(text='')
            return
        path, delay = self.graph.dijkstra_max_delay(start, sink)
        self._highlighted_nodes = set(path)
        self._highlighted_pipes = set()
        for u, v in pairwise(path):
            pipe = next((p for p in self.graph.get_node(u).adj_out if p.to_node == v), None)
            if pipe:
                self._highlighted_pipes.add(pipe.pipe_id)
        self._render_network_elements()
        if self._display_snapshot:
            self._update_display(self._display_snapshot)
        self.lbl_algo_title.config(text=f'Ruta de {start} a PTAR {sink}')
        self.lbl_algo_meta.config(text=f'Retardo máximo estimado: {delay * self.simulator.DELTA_T_SECONDS / 60:g} min')
        self.lbl_algo_seq.config(text=' → '.join(path))

    def _show_scenarios_comparison(self):
        """Calcula sobre copias en un trabajador; Tk se actualiza solo en su hilo."""
        graph = deepcopy(self.graph)
        ticks = self.simulator.total_ticks
        interval = self.simulator.DELTA_T_SECONDS
        win = tk.Toplevel(self)
        win.title('Comparación de escenarios')
        win.geometry('840x390')
        win.configure(bg=THEME['bg_app'])
        self._label(win, 'Comparación de escenarios', 16, bold=True).pack(anchor='w', padx=18, pady=(16, 3))
        self._label(win, f'Duración: {ticks * interval / 60:g} min  ·  intervalo: {interval:g} s', 9, 'text_muted').pack(anchor='w', padx=18)
        status = self._label(win, 'Calculando escenarios…', 10, 'accent')
        status.pack(anchor='w', padx=18, pady=10)
        table = ttk.Treeview(win, columns=('intensity', 'rain', 'out', 'critical', 'over'), show='tree headings', height=6)
        table.heading('#0', text='Escenario'); table.column('#0', width=110, minwidth=70)
        for col, title, width in [('intensity', 'Lluvia mm/h', 120), ('rain', 'Aporte m³/s', 130),
                                  ('out', 'PTAR acumulado m³', 160), ('critical', 'Alertas >75%', 120), ('over', 'Sobrecarga >100%', 145)]:
            table.heading(col, text=title); table.column(col, width=width, minwidth=60, anchor='center')
        table.pack(fill=tk.BOTH, expand=True, padx=18, pady=(0, 12))
        result_queue = queue.Queue()
        def run():
            try:
                result_queue.put((True, compare_scenarios(graph, ticks, interval)))
            except Exception as exc:  # noqa: BLE001 - comunicar errores de cálculo al hilo gráfico
                result_queue.put((False, str(exc)))
        threading.Thread(target=run, daemon=True).start()
        def poll():
            if not win.winfo_exists():
                return
            try:
                ok, result = result_queue.get_nowait()
            except queue.Empty:
                win.after(100, poll)
                return
            if not ok:
                status.config(text=f'No se pudo comparar: {result}', fg=THEME['pipe_c4'])
                return
            for item in result:
                table.insert('', tk.END, text=f'Escenario {item.scenario}', values=(
                    f'{item.intensity:g}', f'{item.rainfall_flow:.3f}', f'{item.sink_volume:.2f}',
                    item.critical_count, item.overload_count))
            status.config(text='Cálculo finalizado', fg=THEME['pipe_c1'])
        poll()

    def _clear_highlight(self):
        self._walk_cancel()
        super()._clear_highlight()


def launch():
    app = OperationsWindow()
    app.mainloop()
