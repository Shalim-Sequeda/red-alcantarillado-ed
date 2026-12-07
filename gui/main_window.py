"""
Interfaz Gráfica Principal - Red de Alcantarillado Ciudad Bicentenario
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

#Activar High DPI Awareness en Windows para eliminar pixelado y fuentes borrosas
try:
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except (AttributeError, OSError) as exc:
    print(f"No se pudo activar el escalado DPI: {exc}", file=sys.stderr)

import math
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageDraw, ImageTk

from core.model.hydrology import PRECIPITATION_SCENARIOS
from core.model.loader import NODE_COORDINATES, load_graph, validate_graph
from core.simulation.comparison import compare_scenarios
from core.simulation.simulator import Simulator
from reports.reporter import export_full_history, export_pipes_report

# Paleta de Colores Original: Interfaz Técnica de Monitoreo Hidráulico
THEME = {
    "bg_app":       "#F1F5F9",   # Fondo ventana general (gris suave neutro)
    "bg_panel":     "#FFFFFF",   # Fondo de paneles laterales y tarjetas
    "bg_card":      "#F8FAFC",   # Fondo de sub-tarjetas y contenedores de métricas
    "border":       "#CBD5E1",   # Bordes nítidos
    "border_light": "#E2E8F0",   # Separadores internos
    "text_main":    "#0F172A",   # Texto principal carbón
    "text_muted":   "#64748B",   # Etiquetas y metadatos secundarios
    "text_dim":     "#94A3B8",   # Subtítulos y unidades
    "accent":       "#0284C7",   # Azul hidráulico de ingeniería
    "accent_bg":    "#0284C7",   # Azul de acción
    "canvas_bg":    "#F8FAFC",   # Fondo claro original del plano
    "grid_line":    "#E2E8F0",   # Retícula milimétrica sutil
    "input_bg":     "#FFFFFF",   # Fondo de cajas de texto y botones

    # Nodos del sistema (Cámaras de inspección normalizadas)
    "node_fill":    "#FFFFFF",   # Interior pozo normal blanco
    "node_stroke":  "#475569",   # Borde pozo
    "source_fill":  "#ECFDF5",   # Pozo fuente (verde menta original)
    "source_stroke":"#059669",   # Borde fuente
    "sink_fill":    "#F5F3FF",   # Sumidero PTAR (lavanda original)
    "sink_stroke":  "#7C3AED",   # Borde PTAR (púrpura original)

    # Semáforo Hidráulico Original
    "pipe_idle":    "#94A3B8",   # En reposo / sin flujo
    "pipe_c1":      "#16A34A",   # 0 - 25%   Baja utilización (verde bosque)
    "pipe_c2":      "#D97706",   # 25 - 50%  Moderada (ámbar técnico)
    "pipe_c3":      "#EA580C",   # 50 - 75%  Alta (naranja terracota)
    "pipe_c4":      "#DC2626",   # 75 - 100% Límite operativo (carmesí)
    "pipe_c5":      "#7F1D1D",   # >100%     SOBRECARGA (borgoña profundo)
    "highlight":    "#2563EB",   # Resaltado de rutas en azul
}


class BicentenarioApp(tk.Tk):
    """Aplicación de simulación con interfaz gráfica"""

    def __init__(self):
        super().__init__()
        self.title("Sistema de Simulación Hidrológica - Red de Alcantarillado Ciudad Bicentenario")
        width = min(1440, self.winfo_screenwidth() - 40)
        height = min(880, self.winfo_screenheight() - 80)
        self.geometry(f"{width}x{height}+20+20")
        self.minsize(1000, 600)
        self.configure(bg=THEME["bg_app"])

        # Estado del sistema
        self.graph = None
        self.simulator = None
        self.scenario_var = tk.IntVar(value=3)  # Escenario 3
        self.speed_var = tk.DoubleVar(value=2.0)
        self.tick_var = tk.IntVar(value=0)
        self.total_ticks_var = tk.IntVar(value=120)
        self.interval_var = tk.IntVar(value=60)
        self._display_snapshot = None

        self._running = False
        self._sim_thread = None
        self._selected_pipe_id = None

        # Sistema de Zoom y Pan interactivo
        self.zoom_level = 1.0
        self.pan_x = 0.0
        self.pan_y = 0.0
        self._pan_start = None
        self._click_start = None
        self._is_dragging = False

        # Caché de círculos antialiased de alta resolución
        self._circle_cache = {}
        self._circle_img_refs = []  # Prevenir garbage collection en Tkinter

        #Elemento seleccionado
        self._selected_item = None
        self._highlighted_pipes = set()
        self._highlighted_nodes = set()
        self.line_items = {}      # {pipe_id: canvas_line_id}
        self.arrow_items = {}     # {pipe_id: canvas_polygon_id}
        self.node_items = {}      # {node_id: [circle_id, text_id]}
        self.label_items = {}     # {pipe_id: text_id}

        self._build_interface()
        self._load_network()

    # Construcción de la Interfaz Gráfica
    def _build_interface(self):
        """Construye la distribución espacial de la ventana."""
        self._build_top_bar()

        main_container = tk.Frame(self, bg=THEME["bg_app"])
        main_container.pack(fill=tk.BOTH, expand=True, padx=12, pady=(0, 8))

        self._build_left_sidebar(main_container)
        self._build_center_canvas(main_container)
        self._build_right_sidebar(main_container)

        self._build_bottom_timeline()
        for panel, canvas in self._sidebar_scroll_targets:
            self._bind_sidebar_wheel(panel, canvas)

    def _build_top_bar(self):
        """Barra de encabezado técnico de la red."""
        header = tk.Frame(self, bg=THEME["bg_panel"], height=48,
                          highlightbackground=THEME["border"], highlightthickness=1)
        header.pack(fill=tk.X, padx=12, pady=(8, 6))
        header.pack_propagate(False)

        # Título institucional de la red
        title_box = tk.Frame(header, bg=THEME["bg_panel"])
        title_box.pack(side=tk.LEFT, padx=12, pady=8)

        tk.Label(title_box, text="RED DE ALCANTARILLADO", font=("Segoe UI", 10, "bold"),
                 fg=THEME["text_main"], bg=THEME["bg_panel"]).pack(side=tk.LEFT)
        tk.Label(title_box, text=" · CIUDAD BICENTENARIO",
                 font=("Segoe UI", 10), fg=THEME["accent"], bg=THEME["bg_panel"]).pack(side=tk.LEFT)

        # Carga dinámica de archivo (RF01)
        tk.Button(header, text="Cargar Red (.xlsx / .csv)", font=("Segoe UI", 8, "bold"),
                  bg=THEME["input_bg"], fg=THEME["text_main"], activebackground=THEME["border"],
                  relief=tk.FLAT, cursor="hand2", padx=10, pady=3, command=self._on_load_network_dialog
                  ).pack(side=tk.LEFT, padx=(12, 6))

        # Búsqueda directa por identificador de pozo o tubería (RF08)
        search_box = tk.Frame(header, bg=THEME["bg_panel"])
        search_box.pack(side=tk.LEFT, padx=8)

        tk.Label(search_box, text="Buscar ID:", font=("Segoe UI", 8),
                 fg=THEME["text_muted"], bg=THEME["bg_panel"]).pack(side=tk.LEFT, padx=(0, 4))

        self.search_entry = tk.Entry(search_box, font=("Consolas", 9, "bold"), width=9,
                                     bg=THEME["input_bg"], fg=THEME["text_main"],
                                     insertbackground=THEME["text_main"],
                                     highlightbackground=THEME["border"], highlightthickness=1, relief=tk.FLAT)
        self.search_entry.pack(side=tk.LEFT, padx=(0, 4))
        self.search_entry.bind("<Return>", lambda e: self._on_search_item())

        tk.Button(search_box, text="Enfocar", font=("Segoe UI", 8, "bold"),
                  bg=THEME["input_bg"], fg=THEME["accent"], activebackground=THEME["border"],
                  relief=tk.FLAT, cursor="hand2", padx=6, pady=1, command=self._on_search_item
                  ).pack(side=tk.LEFT)

        # Indicador de estado en cabecera
        self.lbl_head_status = tk.Label(header, text="RED OPERATIVA - PTAR PUNTA CANOA CONECTADA",
                                        font=("Consolas", 8, "bold"),
                                        fg=THEME["pipe_c1"], bg=THEME["bg_panel"])
        self.lbl_head_status.pack(side=tk.RIGHT, padx=16)

    def _scrollable_sidebar(self, parent, side, width, padx):
        """Panel con barra vertical visible para que no se oculten controles."""
        outer = tk.Frame(parent, bg=THEME["bg_panel"], width=width,
                         highlightbackground=THEME["border"], highlightthickness=1)
        outer.pack(side=side, fill=tk.Y, padx=padx)
        outer.pack_propagate(False)
        canvas = tk.Canvas(outer, bg=THEME["bg_panel"], highlightthickness=0)
        scrollbar = tk.Scrollbar(outer, orient=tk.VERTICAL, command=canvas.yview, width=14)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        canvas.configure(yscrollcommand=scrollbar.set)
        panel = tk.Frame(canvas, bg=THEME["bg_panel"])
        window = canvas.create_window((0, 0), window=panel, anchor="nw")
        panel.bind("<Configure>", lambda _event: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda event: canvas.itemconfigure(window, width=event.width))
        if not hasattr(self, '_sidebar_scroll_targets'):
            self._sidebar_scroll_targets = []
        self._sidebar_scroll_targets.append((panel, canvas))
        return panel

    def _bind_sidebar_wheel(self, widget, canvas):
        def scroll(event):
            canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")
            return "break"
        widget.bind("<MouseWheel>", scroll, add="+")
        for child in widget.winfo_children():
            self._bind_sidebar_wheel(child, canvas)

    def _build_left_sidebar(self, parent):
        """Panel izquierdo: Selección de escenarios, simulación y leyenda."""
        panel = self._scrollable_sidebar(parent, tk.LEFT, 280, (0, 8))

        # Encabezado panel
        self._panel_header(panel, "01 / MODELO DE PRECIPITACIÓN")

        # Tarjetas de selección de escenario
        self.scenario_cards = {}
        for sc_id, sc_info in PRECIPITATION_SCENARIOS.items():
            card = tk.Frame(panel, bg=THEME["bg_card"],
                            highlightbackground=THEME["border_light"], highlightthickness=1,
                            cursor="hand2")
            card.pack(fill=tk.X, padx=12, pady=2)

            rb = tk.Radiobutton(card, text=f"{sc_id}. {sc_info['label']}",
                                variable=self.scenario_var, value=sc_id,
                                font=("Segoe UI", 8, "bold"),
                                fg=THEME["text_main"], bg=THEME["bg_card"],
                                selectcolor=THEME["input_bg"],
                                activebackground=THEME["bg_card"],
                                activeforeground=THEME["accent"],
                                command=self._on_scenario_changed)
            rb.pack(side=tk.LEFT, padx=6, pady=4)

            intensity_label = tk.Label(card, text=f"{sc_info['intensity_mmh']} mm/h",
                     font=("Consolas", 8, "bold"), fg=THEME["accent"], bg=THEME["bg_card"]
                     )
            intensity_label.pack(side=tk.RIGHT, padx=8)

            self.scenario_cards[sc_id] = (card, rb, intensity_label)

        # Controles de Simulación
        self._panel_header(panel, "02 / CONTROL DE SIMULACIÓN")

        ctrl_box = tk.Frame(panel, bg=THEME["bg_panel"])
        ctrl_box.pack(fill=tk.X, padx=12, pady=4)

        self.btn_play = tk.Button(ctrl_box, text="Iniciar",
                                  font=("Segoe UI", 8, "bold"),
                                  bg=THEME["accent"], fg="#FFFFFF",
                                  activebackground=THEME["accent_bg"], activeforeground="#FFFFFF",
                                  relief=tk.FLAT, padx=8, pady=4, cursor="hand2",
                                  command=self._on_play)
        self.btn_play.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))

        self.btn_pause = tk.Button(ctrl_box, text="Pausar",
                                   font=("Segoe UI", 8, "bold"),
                                   bg=THEME["input_bg"], fg=THEME["text_main"],
                                   activebackground=THEME["border"],
                                   relief=tk.FLAT, padx=8, pady=4, cursor="hand2",
                                   command=self._on_pause, state=tk.DISABLED)
        self.btn_pause.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))

        self.btn_reset = tk.Button(ctrl_box, text="Reset",
                                   font=("Segoe UI", 8, "bold"),
                                   bg=THEME["input_bg"], fg=THEME["text_muted"],
                                   activebackground=THEME["border"],
                                   relief=tk.FLAT, padx=6, pady=4, cursor="hand2",
                                   command=self._on_reset)
        self.btn_reset.pack(side=tk.LEFT)

        # Ajuste de Velocidad y Duración
        param_box = tk.Frame(panel, bg=THEME["bg_panel"])
        param_box.pack(fill=tk.X, padx=12, pady=4)

        v_row = tk.Frame(param_box, bg=THEME["bg_panel"])
        v_row.pack(fill=tk.X, pady=1)
        tk.Label(v_row, text="Velocidad:", font=("Segoe UI", 8),
                 fg=THEME["text_muted"], bg=THEME["bg_panel"]).pack(side=tk.LEFT)
        self.lbl_speed_val = tk.Label(v_row, text="2.0×", font=("Consolas", 8, "bold"),
                                      fg=THEME["accent"], bg=THEME["bg_panel"])
        self.lbl_speed_val.pack(side=tk.RIGHT)

        tk.Scale(param_box, from_=0.5, to=8.0, resolution=0.5, orient=tk.HORIZONTAL,
                 variable=self.speed_var, bg=THEME["bg_panel"], fg=THEME["text_main"],
                 troughcolor=THEME["input_bg"], highlightthickness=0, sliderlength=12,
                 command=lambda v: self.lbl_speed_val.config(text=f"{float(v):.1f}×")
                 ).pack(fill=tk.X)

        d_row = tk.Frame(param_box, bg=THEME["bg_panel"])
        d_row.pack(fill=tk.X, pady=(4, 1))
        tk.Label(d_row, text="Duración límite:", font=("Segoe UI", 8),
                 fg=THEME["text_muted"], bg=THEME["bg_panel"]).pack(side=tk.LEFT)
        tk.Spinbox(d_row, from_=10, to=300, increment=10, width=5,
                   textvariable=self.total_ticks_var, font=("Consolas", 8),
                   bg=THEME["input_bg"], fg=THEME["text_main"], insertbackground=THEME["text_main"],
                   highlightbackground=THEME["border"], highlightthickness=1, relief=tk.FLAT).pack(side=tk.RIGHT)
        tk.Label(d_row, text="min", font=("Segoe UI", 8),
                 fg=THEME["text_muted"], bg=THEME["bg_panel"]).pack(side=tk.RIGHT, padx=4)

        interval_row = tk.Frame(param_box, bg=THEME["bg_panel"])
        interval_row.pack(fill=tk.X, pady=(4, 1))
        tk.Label(interval_row, text="Intervalo (segundos):", font=("Segoe UI", 8),
                 fg=THEME["text_muted"], bg=THEME["bg_panel"]).pack(side=tk.LEFT)
        tk.Spinbox(interval_row, from_=10, to=300, increment=10, width=5,
                   textvariable=self.interval_var).pack(side=tk.RIGHT)

        # Semáforo Hidráulico
        self._panel_header(panel, "03 / ESCALA DE UTILIZACIÓN")
        legend_frame = tk.Frame(panel, bg=THEME["bg_panel"])
        legend_frame.pack(fill=tk.X, padx=12, pady=2)

        legend_data = [
            (THEME["pipe_c1"], "0 - 25%",   "Baja utilización"),
            (THEME["pipe_c2"], "25 - 50%",  "Utilización moderada"),
            (THEME["pipe_c3"], "50 - 75%",  "Utilización alta"),
            (THEME["pipe_c4"], "75 - 100%", "Cercana al límite"),
            (THEME["pipe_c5"], "> 100%",    "Sobrecarga / Exceso"),
        ]
        for color, pct, desc in legend_data:
            row = tk.Frame(legend_frame, bg=THEME["bg_panel"])
            row.pack(fill=tk.X, pady=1)
            tk.Label(row, text="   ", bg=color, width=2, height=1).pack(side=tk.LEFT, padx=(0, 6))
            tk.Label(row, text=f"{pct:<8}", font=("Consolas", 8, "bold"),
                     fg=color, bg=THEME["bg_panel"]).pack(side=tk.LEFT)
            tk.Label(row, text=desc, font=("Segoe UI", 7),
                     fg=THEME["text_muted"], bg=THEME["bg_panel"]).pack(side=tk.LEFT, padx=4)

        # Sección de Resumen y Reportes
        self._panel_header(panel, "04 / RESUMEN Y REPORTES")

        res_card = tk.Frame(panel, bg=THEME["bg_card"],
                            highlightbackground=THEME["border_light"], highlightthickness=1)
        res_card.pack(fill=tk.X, padx=12, pady=2)

        self.lbl_scen_summary_q = tk.Label(res_card, text="Caudal aporte: ---",
                                           font=("Segoe UI", 8), fg=THEME["text_main"], bg=THEME["bg_card"], anchor="w")
        self.lbl_scen_summary_q.pack(fill=tk.X, padx=8, pady=(4, 1))

        self.lbl_scen_summary_status = tk.Label(res_card, text="Estado: Red en régimen nominal",
                                                font=("Segoe UI", 7), fg=THEME["pipe_c1"], bg=THEME["bg_card"], anchor="w")
        self.lbl_scen_summary_status.pack(fill=tk.X, padx=8, pady=(0, 4))

        exp_box = tk.Frame(panel, bg=THEME["bg_panel"])
        exp_box.pack(fill=tk.X, padx=12, pady=2)

        tk.Button(exp_box, text="Comparar Escenarios (1 a 5)", font=("Segoe UI", 8, "bold"),
                  bg=THEME["input_bg"], fg=THEME["accent"], relief=tk.FLAT,
                  cursor="hand2", pady=3, command=self._show_scenarios_comparison
                  ).pack(fill=tk.X, pady=1)

        row_csv = tk.Frame(exp_box, bg=THEME["bg_panel"])
        row_csv.pack(fill=tk.X, pady=1)

        tk.Button(row_csv, text="CSV Instante", font=("Segoe UI", 8),
                  bg=THEME["input_bg"], fg=THEME["text_main"], relief=tk.FLAT,
                  cursor="hand2", pady=2, command=self._export_instant_csv
                  ).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 2))

        tk.Button(row_csv, text="CSV Historial", font=("Segoe UI", 8),
                  bg=THEME["input_bg"], fg=THEME["text_main"], relief=tk.FLAT,
                  cursor="hand2", pady=2, command=self._export_history_csv
                  ).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(2, 0))

    def _build_center_canvas(self, parent):
        """Lienzo técnico con soporte para Zoom con rueda del ratón y Arrastre (Pan)."""
        canvas_wrapper = tk.Frame(parent, bg=THEME["bg_panel"],
                                  highlightbackground=THEME["border"], highlightthickness=1)
        canvas_wrapper.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Barra de herramientas superior del lienzo
        c_header = tk.Frame(canvas_wrapper, bg=THEME["bg_panel"], height=32)
        c_header.pack(fill=tk.X, padx=10, pady=(4, 2))

        tk.Label(c_header, text="Mapa de Red Alcantarillado Ciudad Bicentenario",
                 font=("Segoe UI", 9, "bold"), fg=THEME["text_muted"], bg=THEME["bg_panel"]
                 ).pack(side=tk.LEFT)

        # Controles visibles de Zoom a la derecha
        zoom_box = tk.Frame(c_header, bg=THEME["bg_panel"])
        zoom_box.pack(side=tk.RIGHT)

        tk.Button(zoom_box, text=" - ", font=("Segoe UI", 8, "bold"),
                  bg=THEME["input_bg"], fg=THEME["text_main"], relief=tk.FLAT,
                  cursor="hand2", padx=4, command=self._zoom_out).pack(side=tk.LEFT, padx=1)

        self.lbl_zoom_val = tk.Label(zoom_box, text="100%", font=("Consolas", 8, "bold"),
                                     width=5, bg=THEME["bg_panel"], fg=THEME["accent"])
        self.lbl_zoom_val.pack(side=tk.LEFT, padx=2)

        tk.Button(zoom_box, text=" + ", font=("Segoe UI", 8, "bold"),
                  bg=THEME["input_bg"], fg=THEME["text_main"], relief=tk.FLAT,
                  cursor="hand2", padx=4, command=self._zoom_in).pack(side=tk.LEFT, padx=1)

        tk.Button(zoom_box, text="Ajustar", font=("Segoe UI", 8),
                  bg=THEME["input_bg"], fg=THEME["text_muted"], relief=tk.FLAT,
                  cursor="hand2", padx=6, command=self._zoom_reset).pack(side=tk.LEFT, padx=(4, 8))

        # Canvas vectorial interactivo
        self.canvas = tk.Canvas(canvas_wrapper, bg=THEME["canvas_bg"],
                                highlightthickness=0, cursor="hand2")
        self.canvas.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        # Eventos interactivos en el canvas
        self.canvas.bind("<Configure>", self._on_canvas_resize)

        # Clic izquierdo inteligente: Navegación por arrastre, Selección por clic
        self.canvas.bind("<ButtonPress-1>", self._on_left_down)
        self.canvas.bind("<B1-Motion>", self._on_left_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_left_up)

        # Zoom con Rueda del ratón
        self.canvas.bind("<MouseWheel>", self._on_mousewheel)
        self.canvas.bind("<Button-4>", lambda e: self._zoom_step(1.15))
        self.canvas.bind("<Button-5>", lambda e: self._zoom_step(1/1.15))

        # También permitir arrastrar con Clic Derecho o Rueda
        self.canvas.bind("<ButtonPress-3>", self._on_left_down)
        self.canvas.bind("<B3-Motion>", self._on_left_drag)
        self.canvas.bind("<ButtonRelease-3>", self._on_left_up)
        self.canvas.bind("<ButtonPress-2>", self._on_left_down)
        self.canvas.bind("<B2-Motion>", self._on_left_drag)
        self.canvas.bind("<ButtonRelease-2>", self._on_left_up)

    def _build_right_sidebar(self, parent):
        """Panel derecho: Métricas en tiempo real, Tuberías Críticas y Ficha Técnica compacta."""
        panel = self._scrollable_sidebar(parent, tk.RIGHT, 360, (8, 0))

        # 1. Métricas de Red
        self._panel_header(panel, "05 / TELEMETRÍA GLOBAL")
        met_box = tk.Frame(panel, bg=THEME["bg_panel"])
        met_box.pack(fill=tk.X, padx=12, pady=1)

        self.metric_widgets = {}
        fields = [
            ("time",       "Tiempo transcurrido",  "0 min"),
            ("q_inflow",   "Volumen total lluvia", "0.0 m³"),
            ("q_outflow",  "Descarga en PTAR (31)", "0.0 m³"),
            ("water_net",  "Volumen en tuberías",  "0.0 m³"),
            ("events",     "Eventos en tránsito",  "0 paq."),
            ("overloads",  "Tuberías saturadas",   "0 tramos"),
        ]
        for key, title, val in fields:
            row = tk.Frame(met_box, bg=THEME["bg_panel"])
            row.pack(fill=tk.X, pady=1)
            tk.Label(row, text=title, font=("Segoe UI", 8),
                     fg=THEME["text_muted"], bg=THEME["bg_panel"]).pack(side=tk.LEFT)
            lbl = tk.Label(row, text=val, font=("Consolas", 8, "bold"),
                           fg=THEME["text_main"], bg=THEME["bg_panel"])
            lbl.pack(side=tk.RIGHT)
            self.metric_widgets[key] = lbl

        # 2. Tuberías Críticas
        self._panel_header(panel, "06 / TUBERÍAS CRÍTICAS (TOP 5)")

        self.critical_rows_frame = tk.Frame(panel, bg=THEME["bg_panel"])
        self.critical_rows_frame.pack(fill=tk.X, padx=12, pady=2)

        self.critical_item_widgets = []
        for i in range(5):
            row = tk.Frame(self.critical_rows_frame, bg=THEME["bg_card"],
                           highlightbackground=THEME["border_light"], highlightthickness=1)
            row.pack(fill=tk.X, pady=1)

            lbl_id = tk.Label(row, text="---", font=("Consolas", 8, "bold"),
                              width=5, bg=THEME["bg_card"], fg=THEME["text_main"])
            lbl_id.pack(side=tk.LEFT, padx=(4, 2), pady=2)

            lbl_pct = tk.Label(row, text="0.0%", font=("Consolas", 8),
                               width=12, anchor="w", bg=THEME["bg_card"], fg=THEME["accent"])
            lbl_pct.pack(side=tk.LEFT, padx=1)

            lbl_bar = tk.Label(row, text="[░░░░░░░░░░]", font=("Consolas", 8),
                               bg=THEME["bg_card"], fg=THEME["pipe_idle"])

            lbl_tag = tk.Label(row, text="Normal", font=("Segoe UI", 7, "bold"),
                               width=12, bg=THEME["bg_card"], fg=THEME["pipe_c1"])
            lbl_tag.pack(side=tk.RIGHT, padx=4)

            self.critical_item_widgets.append((row, lbl_id, lbl_pct, lbl_bar, lbl_tag))

        # 3. Ficha Técnica Completa
        self._panel_header(panel, "07 / INSPECCIÓN TÉCNICA")

        card_tech = tk.Frame(panel, bg=THEME["bg_card"],
                             highlightbackground=THEME["border"], highlightthickness=1)
        card_tech.pack(fill=tk.X, padx=12, pady=(2, 4))

        # Encabezado del elemento seleccionado
        self.lbl_tech_title = tk.Label(card_tech, text="Seleccione tubería o pozo",
                                       font=("Segoe UI", 8, "bold"), fg=THEME["accent"],
                                       bg=THEME["bg_card"], anchor="w")
        self.lbl_tech_title.pack(fill=tk.X, padx=8, pady=(4, 2))

        # Cuadrícula técnica de 2 columnas
        grid_frame = tk.Frame(card_tech, bg=THEME["bg_card"])
        grid_frame.pack(fill=tk.X, padx=8, pady=(0, 4))
        grid_frame.columnconfigure(0, weight=1)

        self.tech_fields = {}
        pairs = [
            (("f1_lbl", "Diámetro:"),   ("f1_val", "---"), ("f2_lbl", "Longitud:"),   ("f2_val", "---")),
            (("f3_lbl", "Pendiente:"),  ("f3_val", "---"), ("f4_lbl", "Tránsito:"),   ("f4_val", "---")),
            (("f5_lbl", "Q Manning:"),  ("f5_val", "---"), ("f6_lbl", "Q actual:"),   ("f6_val", "---")),
            (("f7_lbl", "Porcentaje:"), ("f7_val", "---"), ("f8_lbl", "Estado:"),     ("f8_val", "---")),
        ]
        for row_idx, (col1_l, col1_v, col2_l, col2_v) in enumerate(pairs):
            r1 = tk.Frame(grid_frame, bg=THEME["bg_card"])
            r1.grid(row=row_idx * 2, column=0, sticky="ew", pady=1)
            l1 = tk.Label(r1, text=col1_l[1], font=("Segoe UI", 7), fg=THEME["text_muted"], bg=THEME["bg_card"])
            l1.pack(side=tk.LEFT)
            v1 = tk.Label(r1, text=col1_v[1], font=("Consolas", 8, "bold"), fg=THEME["text_main"], bg=THEME["bg_card"])
            v1.pack(side=tk.RIGHT)
            self.tech_fields[col1_l[0]] = l1
            self.tech_fields[col1_v[0]] = v1

            r2 = tk.Frame(grid_frame, bg=THEME["bg_card"])
            r2.grid(row=row_idx * 2 + 1, column=0, sticky="ew", pady=1)
            l2 = tk.Label(r2, text=col2_l[1], font=("Segoe UI", 7), fg=THEME["text_muted"], bg=THEME["bg_card"])
            l2.pack(side=tk.LEFT)
            v2 = tk.Label(r2, text=col2_v[1], font=("Consolas", 8, "bold"), fg=THEME["text_main"], bg=THEME["bg_card"])
            v2.pack(side=tk.RIGHT)
            self.tech_fields[col2_l[0]] = l2
            self.tech_fields[col2_v[0]] = v2

        # 4. Consultas y Recorridos de Grafo
        self._panel_header(panel, "08 / CONSULTAS TOPOLÓGICAS")

        algo_box = tk.Frame(panel, bg=THEME["bg_panel"])
        algo_box.pack(fill=tk.X, padx=12, pady=2)

        row_a1 = tk.Frame(algo_box, bg=THEME["bg_panel"])
        row_a1.pack(fill=tk.X, pady=1)

        tk.Button(row_a1, text="Recorrido BFS", font=("Segoe UI", 8),
                  bg=THEME["input_bg"], fg=THEME["text_main"], relief=tk.FLAT,
                  cursor="hand2", pady=3, command=self._run_bfs_query
                  ).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 2))

        tk.Button(row_a1, text="Recorrido DFS", font=("Segoe UI", 8),
                  bg=THEME["input_bg"], fg=THEME["text_main"], relief=tk.FLAT,
                  cursor="hand2", pady=3, command=self._run_dfs_query
                  ).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(2, 0))

        row_a2 = tk.Frame(algo_box, bg=THEME["bg_panel"])
        row_a2.pack(fill=tk.X, pady=1)

        tk.Button(row_a2, text="Ruta a PTAR (Dijkstra)", font=("Segoe UI", 8, "bold"),
                  bg=THEME["input_bg"], fg=THEME["accent"], relief=tk.FLAT,
                  cursor="hand2", pady=3, command=self._run_dijkstra_query
                  ).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 2))

        tk.Button(row_a2, text="Limpiar", font=("Segoe UI", 8),
                  bg=THEME["input_bg"], fg=THEME["text_muted"], relief=tk.FLAT,
                  cursor="hand2", pady=3, command=self._clear_highlight
                  ).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(2, 0))

        # Visor integrado de resultados topológicos (sin popups emergentes)
        self.algo_res_frame = tk.Frame(algo_box, bg=THEME["bg_card"],
                                       highlightbackground=THEME["border_light"], highlightthickness=1)
        self.algo_res_frame.pack(fill=tk.X, pady=(4, 0))

        self.lbl_algo_title = tk.Label(self.algo_res_frame, text="Seleccione un pozo y ejecute recorrido",
                                       font=("Segoe UI", 7, "bold"), fg=THEME["text_muted"], bg=THEME["bg_card"], anchor="w")
        self.lbl_algo_title.pack(fill=tk.X, padx=6, pady=(3, 1))

        self.lbl_algo_meta = tk.Label(self.algo_res_frame, text="Alcanzables: ---  -  A PTAR: ---",
                                      font=("Segoe UI", 7), fg=THEME["text_dim"], bg=THEME["bg_card"], anchor="w")
        self.lbl_algo_meta.pack(fill=tk.X, padx=6, pady=(0, 2))

        self.lbl_algo_seq = tk.Label(self.algo_res_frame, text="Haga clic en un pozo del plano y luego en BFS, DFS o Ruta.",
                                     font=("Consolas", 7), fg=THEME["text_main"], bg=THEME["bg_card"],
                                     justify=tk.LEFT, anchor="w", wraplength=290)
        self.lbl_algo_seq.pack(fill=tk.X, padx=6, pady=(0, 4))

    def _build_bottom_timeline(self):
        """Línea de tiempo interactiva inferior (Play/Pause/Slider temporal bidireccional)."""
        timeline = tk.Frame(self, bg=THEME["bg_panel"], height=52,
                            highlightbackground=THEME["border"], highlightthickness=1)
        timeline.pack(fill=tk.X, padx=12, pady=(0, 8))
        timeline.pack_propagate(False)

        # Botón paso atrás
        tk.Button(timeline, text="-1 min", font=("Segoe UI", 8, "bold"),
                  bg=THEME["input_bg"], fg=THEME["text_main"], relief=tk.FLAT,
                  padx=8, pady=3, command=self._step_backward
                  ).pack(side=tk.LEFT, padx=(12, 4), pady=10)

        # Indicador de tiempo actual
        self.lbl_time_badge = tk.Label(timeline, text="t = 0 min",
                                       font=("Consolas", 10, "bold"),
                                       bg=THEME["accent_bg"], fg="#FFFFFF",
                                       padx=8, pady=2)
        self.lbl_time_badge.pack(side=tk.LEFT, padx=4)

        # Botón paso adelante
        tk.Button(timeline, text="+1 min", font=("Segoe UI", 8, "bold"),
                  bg=THEME["input_bg"], fg=THEME["text_main"], relief=tk.FLAT,
                  padx=8, pady=3, command=self._step_forward
                  ).pack(side=tk.LEFT, padx=4)

        # Slider continuo de tiempo
        self.time_slider = ttk.Scale(timeline, from_=0, to=120,
                                     orient=tk.HORIZONTAL, variable=self.tick_var,
                                     command=self._on_slider_scrub)
        self.time_slider.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=12)

        # Resumen de balance de masa
        self.lbl_mass_balance = tk.Label(timeline, text="Balance de Caudales / Masa: 100.00%",
                                         font=("Consolas", 8, "bold"),
                                         fg=THEME["pipe_c1"], bg=THEME["bg_panel"])
        self.lbl_mass_balance.pack(side=tk.RIGHT, padx=16)

    def _panel_header(self, parent, text):
        """Helper para encabezados de sección limpios."""
        f = tk.Frame(parent, bg=THEME["bg_panel"])
        f.pack(fill=tk.X, padx=12, pady=(10, 4))
        tk.Label(f, text=text, font=("Segoe UI", 8, "bold"),
                 fg=THEME["accent"], bg=THEME["bg_panel"]).pack(side=tk.LEFT)
        tk.Frame(f, bg=THEME["border_light"], height=1).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(8, 0), pady=4)

    def _load_network(self, filepath=None):
        """Carga el grafo desde el archivo Excel o CSV y renderiza la red (RF01, RF02)."""
        if filepath is None:
            filepath = os.path.join(os.path.dirname(__file__), "..", "DataSetBicentenario.xlsx")
            if not os.path.exists(filepath):
                filepath = os.path.join(os.path.dirname(__file__), "..", "DataSetBicentenario.csv")
        filepath = os.path.normpath(filepath)
        graph = load_graph(filepath)
        if not validate_graph(graph):
            raise ValueError("La red no supera la validación de conectividad o ciclos")
        self.graph = graph
        for sid, (_, radio, label) in self.scenario_cards.items():
            info = graph.scenarios[sid]
            radio.config(text=f"{sid}. {info['label']}")
            label.config(text=f"{info['intensity_mmh']:g} mm/h")

        self.simulator = self._new_simulator()
        self.simulator.reset()

        self._render_network_elements()
        self._on_scenario_changed()
        self._update_display(self.simulator.history.tail_data())
        self.lbl_head_status.config(text=f"Red cargada: {self.graph.pipe_count()} tuberías, {self.graph.node_count()} pozos")

    def _get_smooth_circle_image(self, radius, fill_hex, stroke_hex, stroke_w=1.5):
        """
        Genera una imagen con un círculo 100% perfecto con antialiasing real (Pillow 4x).
        Cero pixelado en los bordes.
        """
        key = (int(radius), fill_hex, stroke_hex, stroke_w)
        if key in self._circle_cache:
            return self._circle_cache[key]

        scale = 4
        s_rad = int(radius * scale)
        s_stroke = max(2, int(stroke_w * scale))
        size = s_rad * 2 + s_stroke * 2 + 4

        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        cx, cy = size / 2.0, size / 2.0
        bbox = [cx - s_rad, cy - s_rad, cx + s_rad, cy + s_rad]
        draw.ellipse(bbox, fill=fill_hex, outline=stroke_hex, width=s_stroke)

        final_size = int(size / scale)
        smooth_img = img.resize((final_size, final_size), Image.Resampling.LANCZOS)
        tk_img = ImageTk.PhotoImage(smooth_img)

        self._circle_cache[key] = tk_img
        return tk_img

    def _render_network_elements(self):
        """
        Dibuja los elementos vectoriales en el Canvas UNA SOLA VEZ.
        En cada tick de simulación solo mutamos atributos (ultra-rápido).
        """
        self.canvas.delete("all")
        self.line_items.clear()
        self.arrow_items.clear()
        self.node_items.clear()
        self.label_items.clear()

        cw = self.canvas.winfo_width() or 820
        ch = self.canvas.winfo_height() or 680

        # Centro y escala con soporte para Zoom y Pan interactivo
        src_min_x, src_max_x = 50, 880
        src_min_y, src_max_y = 30, 880
        src_cx = (src_min_x + src_max_x) / 2.0
        src_cy = (src_min_y + src_max_y) / 2.0

        base_scale = min((cw - 80) / (src_max_x - src_min_x), (ch - 80) / (src_max_y - src_min_y))
        scale = base_scale * self.zoom_level

        center_x = (cw / 2.0) + self.pan_x
        center_y = (ch / 2.0) + self.pan_y

        def transform(px, py):
            return center_x + (px - src_cx) * scale, center_y + (py - src_cy) * scale

        # Retícula cartográfica tenue de fondo que se mueve con el pan
        step_grid = int(50 * self.zoom_level)
        if step_grid >= 25:
            start_x = int(self.pan_x % step_grid)
            start_y = int(self.pan_y % step_grid)
            for gx in range(start_x, cw, step_grid):
                self.canvas.create_line(gx, 0, gx, ch, fill=THEME["grid_line"], dash=(1, 5))
            for gy in range(start_y, ch, step_grid):
                self.canvas.create_line(0, gy, cw, gy, fill=THEME["grid_line"], dash=(1, 5))

        # Tamaño armónico de nodos y fuentes según el nivel de zoom
        R = max(9, min(22, int(12 * (self.zoom_level ** 0.45))))
        f_node = max(6, min(10, int(7 * (self.zoom_level ** 0.4))))
        f_pipe = max(5, min(9, int(6 * (self.zoom_level ** 0.4))))

        # Aristas con sus puntas de flecha orientadas
        for pipe in self.graph.all_pipes():
            u_pt = NODE_COORDINATES.get(pipe.from_node, (400, 300))
            v_pt = NODE_COORDINATES.get(pipe.to_node, (400, 300))
            x1, y1 = transform(*u_pt)
            x2, y2 = transform(*v_pt)

            dx = x2 - x1
            dy = y2 - y1
            dist = math.hypot(dx, dy)
            if dist == 0:
                continue

            # Recorte preciso para que la línea y la flecha toquen exactamente el borde exterior
            lx1 = x1 + (dx / dist) * R
            ly1 = y1 + (dy / dist) * R
            lx2 = x2 - (dx / dist) * (R + 6)
            ly2 = y2 - (dy / dist) * (R + 6)

            # Ancho y color según diámetro y estado de resaltado de consultas
            is_high = pipe.pipe_id in self._highlighted_pipes
            line_w = max(1.8, min(5.0, (2.0 if pipe.diameter <= 0.254 else (2.8 if pipe.diameter <= 0.3556 else 3.8)) * (self.zoom_level ** 0.35)))
            if is_high:
                line_w += 2.2
                p_color = THEME["highlight"]
            else:
                p_color = THEME["pipe_idle"]

            line_id = self.canvas.create_line(lx1, ly1, lx2, ly2,
                                               width=line_w, fill=p_color,
                                               capstyle=tk.ROUND)

            # Punta de flecha
            tip_x = x2 - (dx / dist) * R
            tip_y = y2 - (dy / dist) * R
            base_x = tip_x - (dx / dist) * 6
            base_y = tip_y - (dy / dist) * 6
            perp_x = -dy / dist * 3.5
            perp_y = dx / dist * 3.5

            arrow_id = self.canvas.create_polygon(
                tip_x, tip_y,
                base_x + perp_x, base_y + perp_y,
                base_x - perp_x, base_y - perp_y,
                fill=p_color, outline=""
            )

            # Etiqueta de tubería sutil
            mx = (x1 + x2) / 2 + (-dy / dist * (R * 0.75))
            my = (y1 + y2) / 2 + (dx / dist * (R * 0.75))
            lbl_id = self.canvas.create_text(mx, my, text=pipe.pipe_id,
                                             font=("Segoe UI", f_pipe), fill=THEME["text_dim"])

            self.line_items[pipe.pipe_id] = line_id
            self.arrow_items[pipe.pipe_id] = arrow_id
            self.label_items[pipe.pipe_id] = lbl_id

        self._circle_img_refs.clear()

        # Nodos con círculos pillow antialias
        for node in self.graph.all_nodes():
            n_pt = NODE_COORDINATES.get(node.node_id, (400, 300))
            nx, ny = transform(*n_pt)

            if node.node_id in self._highlighted_nodes:
                c_fill = "#164A60" if THEME["bg_app"] == "#070D16" else "#DBEAFE"
                c_stroke = THEME["highlight"]
            elif node.is_source:
                c_fill = THEME["source_fill"]
                c_stroke = THEME["source_stroke"]
            elif node.is_sink:
                c_fill = THEME["sink_fill"]
                c_stroke = THEME["sink_stroke"]
                # Indicador de descarga hacia PTAR
                self.canvas.create_text(nx - R - 18, ny, text="PTAR",
                                        font=("Segoe UI", 8, "bold"), fill=THEME["sink_stroke"])
            else:
                c_fill = THEME["node_fill"]
                c_stroke = THEME["node_stroke"]

            c_img = self._get_smooth_circle_image(R, c_fill, c_stroke, stroke_w=1.6)
            self._circle_img_refs.append(c_img)
            c_id = self.canvas.create_image(nx, ny, image=c_img)

            t_id = self.canvas.create_text(nx, ny, text=node.node_id,
                                           font=("Segoe UI", f_node, "bold"), fill=THEME["text_main"])

            self.node_items[node.node_id] = (c_id, t_id, (nx, ny, R))

    def _on_canvas_resize(self, event):
        """Redibuja adaptándose a cambios de tamaño de ventana."""
        if self.graph:
            self._render_network_elements()
            if self.simulator and self.simulator.history.size() > 0:
                self._update_display(self.simulator.history.tail_data())

    # Control Interactivo de zoom y arrastre
    def _zoom_in(self):
        self._zoom_step(1.2)

    def _zoom_out(self):
        self._zoom_step(1.0 / 1.2)

    def _zoom_step(self, factor):
        new_zoom = max(0.6, min(3.5, self.zoom_level * factor))
        if abs(new_zoom - self.zoom_level) > 0.01:
            self.zoom_level = new_zoom
            self.lbl_zoom_val.config(text=f"{int(self.zoom_level * 100)}%")
            self._render_network_elements()
            if self.simulator and self.simulator.history.size() > 0:
                self._update_display(self.simulator.history.tail_data())

    def _zoom_reset(self):
        self.zoom_level = 1.0
        self.pan_x = 0.0
        self.pan_y = 0.0
        self.lbl_zoom_val.config(text="100%")
        self._render_network_elements()
        if self.simulator and self.simulator.history.size() > 0:
            self._update_display(self._display_snapshot or self.simulator.history.tail_data())

    def _on_mousewheel(self, event):
        factor = 1.15 if event.delta > 0 else (1.0 / 1.15)
        self._zoom_step(factor)

    def _on_pan_start(self, event):
        self._pan_start = (event.x, event.y)
        self.canvas.config(cursor="fleur")

    def _on_pan_drag(self, event):
        if self._pan_start:
            dx = event.x - self._pan_start[0]
            dy = event.y - self._pan_start[1]
            self.pan_x += dx
            self.pan_y += dy
            self._pan_start = (event.x, event.y)
            self._render_network_elements()
            if self.simulator and self.simulator.history.size() > 0:
                self._update_display(self.simulator.history.tail_data())

    def _on_pan_end(self, event):
        self._pan_start = None
        self.canvas.config(cursor="crosshair")

    # Ciclo de Simulación y Actualización Vectorial
    def _new_simulator(self):
        duration = self.total_ticks_var.get()
        interval = self.interval_var.get()
        if duration <= 0 or interval <= 0 or duration * 60 % interval:
            raise ValueError("La duración debe ser positiva y divisible por el intervalo")
        return Simulator(self.graph, scenario=self.scenario_var.get(),
                         total_ticks=duration * 60 // interval, delta_t_seconds=interval)

    def _on_play(self):
        if self._running:
            return
        if self.simulator.current_tick == 0:
            try:
                self.simulator = self._new_simulator()
                self.simulator.reset()
                self.time_slider.config(to=self.simulator.total_ticks)
            except (ValueError, tk.TclError) as exc:
                messagebox.showerror("Configuración inválida", str(exc))
                return
        self._running = True
        self.btn_play.config(state=tk.DISABLED)
        self.btn_pause.config(state=tk.NORMAL)
        self.lbl_head_status.config(text="Simulación en curso...", fg=THEME["accent"])

        if self.simulator.is_finished:
            self.simulator.reset(scenario=self.scenario_var.get())

        self._sim_worker()

    def _on_pause(self):
        self._running = False
        if getattr(self, '_after_id', None) is not None:
            self.after_cancel(self._after_id)
            self._after_id = None
        self.btn_play.config(state=tk.NORMAL)
        self.btn_pause.config(state=tk.DISABLED)
        elapsed = self.simulator.current_tick * self.simulator.DELTA_T_SECONDS / 60 if self.simulator else 0
        self.lbl_head_status.config(text=f"Pausado en t={elapsed:g} min", fg=THEME["pipe_c2"])

    def _on_reset(self):
        self._on_pause()
        self.btn_play.config(state=tk.NORMAL)
        self.btn_pause.config(state=tk.DISABLED)
        if self.simulator:
            try:
                self.simulator = self._new_simulator()
            except (ValueError, tk.TclError) as exc:
                messagebox.showerror("Configuración inválida", str(exc))
                return
            self.simulator.reset()
            self.time_slider.config(to=self.simulator.total_ticks)
            self.tick_var.set(0)
            self._update_display(self.simulator.history.tail_data())
        self.lbl_head_status.config(text="Red reiniciada a t=0 min", fg=THEME["text_muted"])

    def _sim_worker(self):
        """Hilo de simulación continuo."""
        if not self._running:
            return
        if self.simulator.is_finished:
            self._on_pause()
            self.lbl_head_status.config(text="Simulación completada", fg=THEME["pipe_c1"])
            return
        snapshot = self.simulator.step()
        self._update_display(snapshot)
        delay = max(40, int(1000 / (self.speed_var.get() * 2.0)))
        self._after_id = self.after(delay, self._sim_worker)

    def _update_display(self, snapshot):
        """
        Actualiza el estado visual del canvas y los paneles con costo mínimo de CPU.
        """
        if snapshot is None:
            return
        self._display_snapshot = snapshot

        #Slider y medidor de tiempo
        self.tick_var.set(snapshot.tick)
        self.lbl_time_badge.config(text=f"t = {snapshot.elapsed_seconds / 60:g} min")

        # Mutar colores de tuberías vectoriales (O(1) por arista)
        for pipe_id, state in snapshot.pipe_states.items():
            _, util, _ = state
            if pipe_id in self._highlighted_pipes:
                c = THEME["highlight"]
            else:
                c = self._get_hydraulic_color(util)

            if pipe_id in self.line_items:
                self.canvas.itemconfig(self.line_items[pipe_id], fill=c)
            if pipe_id in self.arrow_items:
                self.canvas.itemconfig(self.arrow_items[pipe_id], fill=c)

        # Métricas de monitoreo
        self.metric_widgets["time"].config(text=f"{snapshot.elapsed_seconds / 60:g} min")
        self.metric_widgets["q_inflow"].config(text=f"{snapshot.total_inflow:,.1f} m³")
        self.metric_widgets["q_outflow"].config(text=f"{snapshot.total_outflow:,.1f} m³")

        # Volumen total en tránsito dentro de las conducciones
        v_transit = snapshot.transit_volume
        self.metric_widgets["water_net"].config(text=f"{v_transit:,.1f} m³")
        self.metric_widgets["events"].config(text=f"{snapshot.pending_events} paq.")

        overloads = len(snapshot.overloaded_pipes())
        self.metric_widgets["overloads"].config(
            text=f"{overloads} tramos",
            fg=THEME["pipe_c5"] if overloads > 0 else THEME["pipe_c1"]
        )

        # Actualizar indicador de conservación de masa en la barra inferior
        self.lbl_mass_balance.config(text=f"Balance de Caudales / Masa: {100.0 - snapshot.mass_error:.2f}%")

        # Actualizar estado analítico del escenario
        if hasattr(self, 'lbl_scen_summary_status'):
            if overloads > 0:
                self.lbl_scen_summary_status.config(text=f"Alerta: {overloads} tuberías sobrecargadas", fg=THEME["pipe_c5"])
            elif snapshot.total_outflow > 0:
                self.lbl_scen_summary_status.config(text=f"Descarga activa en PTAR ({snapshot.total_outflow:,.0f} m³)", fg=THEME["pipe_c1"])
            else:
                self.lbl_scen_summary_status.config(text="Red en régimen nominal estable", fg=THEME["pipe_c1"])

        #Tuberías Críticas (Top 5 con barras limpias)
        sorted_crit = self.simulator.get_critical_pipes_sorted(snapshot.tick)[:5]
        for idx in range(5):
            _row_w, lbl_id, lbl_pct, lbl_bar, lbl_tag = self.critical_item_widgets[idx]
            if idx < len(sorted_crit):
                pid, _q, util, _ = sorted_crit[idx]
                color = self._get_hydraulic_color(util)
                tag_txt, tag_fg = self._get_status_text_and_fg(util)
                bar_str = self._make_progress_bar(util)

                lbl_id.config(text=pid)
                lbl_pct.config(text=f"{util:.1f}%")
                lbl_bar.config(text=bar_str, fg=color)
                lbl_tag.config(text=tag_txt, fg=tag_fg)
            else:
                lbl_id.config(text="---")
                lbl_pct.config(text="0.0%")
                lbl_bar.config(text="[░░░░░░░░░░]", fg=THEME["pipe_idle"])
                lbl_tag.config(text="Normal", fg=THEME["pipe_c1"])

        #Ficha Técnica en tiempo real si hay elemento seleccionado
        if self._selected_item:
            itype, iid = self._selected_item
            if itype == "pipe":
                self._update_technical_card(iid)
            elif itype == "node":
                self._update_node_technical_card(iid)

    # Navegación Histórica Bidireccional (DoublyLinkedList)
    def _on_slider_scrub(self, val):
        """Desplazamiento manual en el slider de tiempo."""
        if self.simulator is None:
            return
        tick = int(float(val))
        if tick < self.simulator.history.size():
            snap = self.simulator.get_snapshot_at(tick)
            self._update_display(snap)

    def _step_forward(self):
        """Avanza 1 tick en el historial o simula uno nuevo."""
        if self.simulator is None:
            return
        cur = self._display_snapshot.tick if self._display_snapshot else self.simulator.current_tick
        if cur + 1 < self.simulator.history.size():
            snap = self.simulator.get_snapshot_at(cur + 1)
            self._update_display(snap)
        else:
            snap = self.simulator.step()
            self._update_display(snap)

    def _step_backward(self):
        """Retrocede 1 tick usando la Lista Doblemente Enlazada."""
        if self.simulator is None:
            return
        cur = self._display_snapshot.tick if self._display_snapshot else self.simulator.current_tick
        if cur > 0:
            snap = self.simulator.get_snapshot_at(cur - 1)
            self._update_display(snap)

    # Interacción: Clic Inteligente
    def _on_left_down(self, event):
        """Inicia posible arrastre o clic."""
        self._click_start = (event.x, event.y)
        self._is_dragging = False

    def _on_left_drag(self, event):
        """Si el cursor se mueve más de 3px, se convierte en navegación (Pan)."""
        if self._click_start:
            dx = event.x - self._click_start[0]
            dy = event.y - self._click_start[1]
            if not self._is_dragging and math.hypot(dx, dy) > 3.5:
                self._is_dragging = True
                self.canvas.config(cursor="fleur")

            if self._is_dragging:
                self.pan_x += dx
                self.pan_y += dy
                self._click_start = (event.x, event.y)
                self._render_network_elements()
                if self.simulator and self.simulator.history.size() > 0:
                    self._update_display(self.simulator.history.tail_data())

    def _on_left_up(self, event):
        """Al soltar: si no hubo arrastre, es un clic de selección puntual."""
        self.canvas.config(cursor="hand2")
        if not self._is_dragging and self._click_start:
            self._handle_selection(event.x, event.y)
        self._click_start = None
        self._is_dragging = False

    def _handle_selection(self, cx, cy):
        """Detecta si se seleccionó un pozo o una tubería."""
        #Probar primero si se tocó un pozo
        clicked_node_id = self._find_node_near(cx, cy)
        if clicked_node_id:
            self._selected_item = ("node", clicked_node_id)
            self._update_node_technical_card(clicked_node_id)
            self.lbl_head_status.config(text=f"Pozo seleccionado: {clicked_node_id}")
            return

        #Probar si se tocó una tubería
        nearest_pipe = self._find_pipe_near(cx, cy)
        if nearest_pipe:
            self._selected_item = ("pipe", nearest_pipe.pipe_id)
            self._selected_pipe_id = nearest_pipe.pipe_id
            self._update_technical_card(nearest_pipe.pipe_id)
            self.lbl_head_status.config(text=f"Tubería seleccionada: {nearest_pipe.pipe_id} ({nearest_pipe.from_node} -> {nearest_pipe.to_node})")

    def _find_node_near(self, cx, cy):
        """Busca si el clic cayó dentro del círculo de algún pozo."""
        for nid, node_info in self.node_items.items():
            if len(node_info) >= 3:
                nx, ny, r = node_info[2]
                if math.hypot(cx - nx, cy - ny) <= r + 4:
                    return nid
        return None

    def _find_pipe_near(self, cx, cy):
        """Busca el segmento de tubería más próximo al clic."""
        min_dist = 16.0
        found = None
        for pipe in self.graph.all_pipes():
            if pipe.pipe_id in self.line_items:
                coords = self.canvas.coords(self.line_items[pipe.pipe_id])
                if len(coords) == 4:
                    x1, y1, x2, y2 = coords
                    dx, dy = x2 - x1, y2 - y1
                    if dx == 0 and dy == 0:
                        continue
                    t = max(0, min(1, ((cx - x1) * dx + (cy - y1) * dy) / (dx**2 + dy**2)))
                    px = x1 + t * dx
                    py = y1 + t * dy
                    d = math.hypot(cx - px, cy - py)
                    if d < min_dist:
                        min_dist = d
                        found = pipe
        return found

    def _update_technical_card(self, pipe_id):
        """Rellena la ficha técnica con valores de tubería"""
        pipe = self.graph.get_pipe(pipe_id)
        if not pipe:
            return

        snap = self._display_snapshot
        q_act = 0.0
        util = 0.0
        if snap and pipe_id in snap.pipe_states:
            q_act, util, _ = snap.pipe_states[pipe_id]

        status_txt, status_fg = self._get_status_text_and_fg(util)

        self.lbl_tech_title.config(text=f"Tubería {pipe.pipe_id}  ·  Tramo: {pipe.from_node} -> {pipe.to_node}")
        self.tech_fields["f1_lbl"].config(text="Diámetro:")
        self.tech_fields["f1_val"].config(text=f'{int(pipe.diameter*39.3701)}" ({pipe.diameter:.3f}m)', fg=THEME["text_main"])
        self.tech_fields["f2_lbl"].config(text="Longitud:")
        self.tech_fields["f2_val"].config(text=f"{pipe.length:.1f} m", fg=THEME["text_main"])

        self.tech_fields["f3_lbl"].config(text="Pendiente:")
        self.tech_fields["f3_val"].config(text=f"{pipe.slope:.4f} m/m", fg=THEME["text_main"])
        self.tech_fields["f4_lbl"].config(text="Tránsito:")
        self.tech_fields["f4_val"].config(text=f"{pipe.transit_steps * self.simulator.DELTA_T_SECONDS / 60:g} min", fg=THEME["text_main"])

        self.tech_fields["f5_lbl"].config(text="Q Manning:")
        self.tech_fields["f5_val"].config(text=f"{pipe.q_max:.4f} m³/s", fg=THEME["text_main"])
        self.tech_fields["f6_lbl"].config(text="Q transportado:")
        self.tech_fields["f6_val"].config(text=f"{q_act:.4f} m³/s", fg=THEME["text_main"])

        self.tech_fields["f7_lbl"].config(text="Demanda / capacidad:")
        self.tech_fields["f7_val"].config(text=f"{util:.1f}%", fg=status_fg)
        self.tech_fields["f8_lbl"].config(text="Estado:")
        self.tech_fields["f8_val"].config(text=status_txt, fg=status_fg)

    def _update_node_technical_card(self, node_id):
        """Rellena la ficha técnica con valores hidráulicos del pozo de inspección."""
        node = self.graph.get_node(node_id)
        if not node:
            return
        state = self._display_snapshot.node_states.get(node_id) if self._display_snapshot else None
        storage, overflow, level, fill_pct, inflow, outflow = state if state else (node.storage, node.overflow, node.water_level(), node.fill_percentage(), node.inflow_current, node.outflow_current)

        in_pipes = ", ".join(p.pipe_id for p in node.adj_in) or "Ninguna (Fuente)"
        out_pipes = ", ".join(p.pipe_id for p in node.adj_out) or "Descarga PTAR"
        tipo_desc = "Fuente pluvial" if node.is_source else ("Sumidero PTAR" if node.is_sink else "Pozo intermedio")

        self.lbl_tech_title.config(text=f"Pozo {node.node_id}  ·  {tipo_desc}")
        self.tech_fields["f1_lbl"].config(text="Entrantes:")
        self.tech_fields["f1_val"].config(text=in_pipes, fg=THEME["text_main"])
        self.tech_fields["f2_lbl"].config(text="Salientes:")
        self.tech_fields["f2_val"].config(text=out_pipes, fg=THEME["text_main"])

        self.tech_fields["f3_lbl"].config(text="Q entrada:")
        self.tech_fields["f3_val"].config(text=f"{inflow:.4f} m³/s", fg=THEME["text_main"])
        self.tech_fields["f4_lbl"].config(text="Q salida:")
        self.tech_fields["f4_val"].config(text=f"{outflow:.4f} m³/s", fg=THEME["text_main"])

        #Capacidad física y nivel de la cámara de inspección
        lvl_m = level
        self.tech_fields["f5_lbl"].config(text="Cámara útil:")
        self.tech_fields["f5_val"].config(text=f"{storage:.2f} / {node.max_storage:.2f}m³", fg=THEME["accent"])
        self.tech_fields["f6_lbl"].config(text="Nivel agua:")
        self.tech_fields["f6_val"].config(text=f"{fill_pct:.1f}% ({lvl_m:.2f}m)",
                                          fg=THEME["pipe_c4"] if fill_pct >= 90 else THEME["text_main"])

        self.tech_fields["f7_lbl"].config(text="Desborde:")
        self.tech_fields["f7_val"].config(text=f"{overflow:.2f} m³",
                                         fg=THEME["pipe_c5"] if overflow > 0 else THEME["pipe_c1"])
        self.tech_fields["f8_lbl"].config(text="Estado pozo:")
        status_pozo = "Normal" if overflow == 0 else "DESBORDE"
        color_pozo = THEME["pipe_c1"] if overflow == 0 else THEME["pipe_c5"]
        self.tech_fields["f8_val"].config(text=status_pozo, fg=color_pozo)

    # Helpers Visuales
    def _get_hydraulic_color(self, util):
        if util <= 25.0:
            return THEME["pipe_c1"]
        elif util <= 50.0:
            return THEME["pipe_c2"]
        elif util <= 75.0:
            return THEME["pipe_c3"]
        elif util <= 100.0:
            return THEME["pipe_c4"]
        else:
            return THEME["pipe_c5"]

    def _get_status_text_and_fg(self, util):
        if util <= 25.0:
            return "Baja", THEME["pipe_c1"]
        elif util <= 50.0:
            return "Moderada", THEME["pipe_c2"]
        elif util <= 75.0:
            return "Alta", THEME["pipe_c3"]
        elif util <= 100.0:
            return "Límite", THEME["pipe_c4"]
        else:
            return "SOBRECARGA", THEME["pipe_c5"]

    def _make_progress_bar(self, util):
        """Genera una barra gráfica proporcional compacta [████░░░░░░]."""
        filled = max(0, min(10, int(util / 10.0)))
        return "[" + "█" * filled + "░" * (10 - filled) + "]"

    def _on_scenario_changed(self):
        """Cambio de escenario en caliente."""
        sc = self.scenario_var.get()
        self._on_reset()
        info = self.graph.scenarios[sc]
        from core.model.hydrology import rational_method
        q_rain = rational_method(self.graph.runoff_coefficient, info["intensity_mmh"], self.graph.drainage_area)
        if hasattr(self, 'lbl_scen_summary_q'):
            self.lbl_scen_summary_q.config(text=f"Aporte lluvia: {q_rain:.3f} m³/s ({info['intensity_mmh']} mm/h)")
        self.lbl_head_status.config(text=f"Escenario {sc}: {info['label']} ({info['intensity_mmh']} mm/h)")

    def _export_instant_csv(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
            initialfile=f"reporte_tuberias_t{self._display_snapshot.elapsed_seconds / 60:g}m.csv"
        )
        if path and self.simulator:
            export_pipes_report(self.simulator, path, self._display_snapshot.tick)
            messagebox.showinfo("Reporte Exportado", f"Datos exportados a:\n{os.path.basename(path)}")

    def _export_history_csv(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
            initialfile=f"historial_completo_escenario_{self.scenario_var.get()}.csv"
        )
        if path and self.simulator:
            export_full_history(self.simulator, path)
            messagebox.showinfo("Historial Exportado", f"Historial exportado a:\n{os.path.basename(path)}")


    def _show_scenarios_comparison(self):
        """
        Ejecuta la simulación de los 5 escenarios y despliega una ventana
        técnica comparativa (Requisito Funcional RF11).
        """
        win = tk.Toplevel(self)
        win.title("Comparativa de Escenarios de Precipitación — RF11")
        win.geometry("820x450")
        win.configure(bg=THEME["bg_panel"])
        win.transient(self)

        tk.Label(win, text="ANÁLISIS COMPARATIVO DE ESCENARIOS DE PRECIPITACIÓN",
                 font=("Segoe UI", 10, "bold"), fg=THEME["text_main"], bg=THEME["bg_panel"]).pack(pady=(16, 2))
        tk.Label(win, text="Comportamiento hidráulico simulado para la duración establecida · Bicentenario",
                 font=("Segoe UI", 8), fg=THEME["text_muted"], bg=THEME["bg_panel"]).pack(pady=(0, 12))

        # Tabla comparativa
        table_frame = tk.Frame(win, bg=THEME["bg_panel"])
        table_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=4)

        headers = ["Escenario", "Intensidad", "Q Lluvia (m³/s)", "V PTAR (m³)", "En Alerta (>75%)", "Sobrecargas (>100%)", "Exigencia"]
        widths = [11, 13, 16, 14, 15, 18, 15]

        # Cabecera de la tabla
        h_row = tk.Frame(table_frame, bg=THEME["bg_card"], highlightbackground=THEME["border"], highlightthickness=1)
        h_row.pack(fill=tk.X)
        for h, w in zip(headers, widths):
            tk.Label(h_row, text=h, font=("Segoe UI", 8, "bold"), width=w,
                     fg=THEME["text_main"], bg=THEME["bg_card"], pady=6).pack(side=tk.LEFT)

        # Ejecutar simulación rápida de los 5 escenarios en una copia del simulador
        results = compare_scenarios(self.graph, self.simulator.total_ticks, self.simulator.DELTA_T_SECONDS)
        for result in results:
            sc_id = result.scenario
            crit_count = result.critical_count
            over_count = result.overload_count

            if sc_id == 1:
                exig = "Nula (Seco)"
                fg_exig = THEME["pipe_c1"]
            elif sc_id == 2:
                exig = "Baja"
                fg_exig = THEME["pipe_c1"]
            elif sc_id == 3:
                exig = "Moderada"
                fg_exig = THEME["pipe_c2"]
            elif sc_id == 4:
                exig = "Alta"
                fg_exig = THEME["pipe_c3"]
            else:
                exig = "Extrema / Crítica"
                fg_exig = THEME["pipe_c5"]

            row_bg = THEME["bg_card"] if sc_id % 2 == 1 else THEME["bg_panel"]
            row = tk.Frame(table_frame, bg=row_bg, highlightbackground=THEME["border_light"], highlightthickness=1)
            row.pack(fill=tk.X, pady=1)

            vals = [
                f"Escenario {sc_id}",
                f"{result.intensity} mm/h",
                f"{result.rainfall_flow:.4f}",
                f"{result.sink_volume:.4f}",
                f"{crit_count} tramos",
                f"{over_count} tramos",
                exig
            ]
            for idx, (v, w) in enumerate(zip(vals, widths)):
                fg_col = fg_exig if idx == 6 else (THEME["pipe_c5"] if idx == 5 and over_count > 0 else THEME["text_main"])
                tk.Label(row, text=v, font=("Consolas" if idx in (2, 3) else "Segoe UI", 8),
                         width=w, fg=fg_col, bg=row_bg, pady=5).pack(side=tk.LEFT)

        tk.Button(win, text="Cerrar Comparativa", font=("Segoe UI", 8, "bold"),
                  bg=THEME["bg_card"], fg=THEME["text_main"], activebackground=THEME["border"],
                  activeforeground=THEME["text_main"], relief=tk.SOLID, bd=1, highlightbackground=THEME["border"],
                  padx=16, pady=6, cursor="hand2", command=win.destroy).pack(pady=14)

    # Consultas Topológicas y Carga de Archivos
    def _on_load_network_dialog(self):
        """Permite cargar interactivamente una red desde archivo Excel o CSV (RF01)."""
        filetypes = [
            ("Archivos de red (*.xlsx, *.csv)", "*.xlsx;*.csv"),
            ("Archivos Excel (*.xlsx)", "*.xlsx"),
            ("Archivos CSV (*.csv)", "*.csv"),
            ("Todos los archivos", "*.*")
        ]
        path = filedialog.askopenfilename(title="Seleccionar archivo de red de alcantarillado", filetypes=filetypes)
        if path:
            try:
                self._on_pause()
                self.btn_play.config(state=tk.NORMAL)
                self.btn_pause.config(state=tk.DISABLED)
                self._load_network(path)
                messagebox.showinfo("Carga Exitosa", f"Se ha cargado correctamente la red desde:\n{os.path.basename(path)}")
            except Exception as e:  # noqa: BLE001 - reportar errores de archivos en la frontera GUI
                messagebox.showerror("Error de Carga", f"Fallo al cargar el archivo:\n{e}")

    def _center_on_point(self, px, py):
        """Centra la vista del lienzo cartográfico sobre la coordenada dada (px, py)."""
        cw = self.canvas.winfo_width() or 820
        ch = self.canvas.winfo_height() or 680
        src_min_x, src_max_x = 50, 880
        src_min_y, src_max_y = 30, 880
        src_cx = (src_min_x + src_max_x) / 2.0
        src_cy = (src_min_y + src_max_y) / 2.0
        base_scale = min((cw - 80) / (src_max_x - src_min_x), (ch - 80) / (src_max_y - src_min_y))
        scale = base_scale * self.zoom_level

        self.pan_x = -(px - src_cx) * scale
        self.pan_y = -(py - src_cy) * scale
        self._render_network_elements()
        if self.simulator and self.simulator.history.size() > 0:
            self._update_display(self.simulator.history.tail_data())

    def _on_search_item(self):
        """Búsqueda y enfoque directo de pozos o tuberías por identificador (RF08)."""
        query = self.search_entry.get().strip().upper()
        if not query:
            return

        #Búsqueda en tuberías
        pipe = self.graph.get_pipe(query)
        if pipe:
            self._selected_item = ("pipe", pipe.pipe_id)
            self._update_technical_card(pipe.pipe_id)
            self._highlighted_pipes = {pipe.pipe_id}
            self._highlighted_nodes.clear()
            u_pt = NODE_COORDINATES.get(pipe.from_node, (400, 300))
            v_pt = NODE_COORDINATES.get(pipe.to_node, (400, 300))
            mid_x = (u_pt[0] + v_pt[0]) / 2.0
            mid_y = (u_pt[1] + v_pt[1]) / 2.0
            self._center_on_point(mid_x, mid_y)
            self.lbl_head_status.config(text=f"Búsqueda: Tubería {pipe.pipe_id} localizada ({pipe.from_node} -> {pipe.to_node})")
            return

        #Búsqueda en pozos
        node = self.graph.get_node(query)
        if node:
            self._selected_item = ("node", node.node_id)
            self._update_node_technical_card(node.node_id)
            self._highlighted_nodes = {node.node_id}
            self._highlighted_pipes.clear()
            pt = NODE_COORDINATES.get(node.node_id, (400, 300))
            self._center_on_point(pt[0], pt[1])
            self.lbl_head_status.config(text=f"Búsqueda: Pozo {node.node_id} localizado")
            return

        messagebox.showwarning("Elemento No Encontrado", f"No se encontró pozo o tubería con ID: '{query}'")

    def _run_bfs_query(self):
        """Ejecuta recorrido en amplitud (BFS) y resalta el subgrafo alcanzable."""
        if not self.graph:
            return
        start_id = "1"
        if self._selected_item and self._selected_item[0] == "node":
            start_id = self._selected_item[1]

        visited_order, distances = self.graph.bfs(start_id)
        self._highlighted_nodes = set(visited_order)
        self._highlighted_pipes = set()

        for u in visited_order:
            node = self.graph.get_node(u)
            if node:
                for p in node.adj_out:
                    if p.to_node in self._highlighted_nodes:
                        self._highlighted_pipes.add(p.pipe_id)

        self._render_network_elements()
        if self.simulator and self.simulator.history.size() > 0:
            self._update_display(self._display_snapshot or self.simulator.history.tail_data())

        dist_ptar = distances.get("31", None)
        ptar_info = f"{dist_ptar} tramos" if dist_ptar is not None else "Inalcanzable"
        seq_str = ", ".join(visited_order)

        self.lbl_algo_title.config(text=f"Recorrido BFS · Origen Pozo {start_id}", fg=THEME["accent"])
        self.lbl_algo_meta.config(text=f"Alcanzables: {len(visited_order)} de {self.graph.node_count()}  ·  Dist. PTAR: {ptar_info}")
        self.lbl_algo_seq.config(text=f"Orden de visita BFS: {seq_str}")
        self.lbl_head_status.config(text=f"BFS ejecutado desde Pozo {start_id}: {len(visited_order)} pozos alcanzables")

    def _run_dfs_query(self):
        """Ejecuta recorrido en profundidad (DFS) y resalta el camino explorado."""
        if not self.graph:
            return
        start_id = "1"
        if self._selected_item and self._selected_item[0] == "node":
            start_id = self._selected_item[1]

        visited_order = self.graph.dfs(start_id)
        self._highlighted_nodes = set(visited_order)
        self._highlighted_pipes = set()

        for u in visited_order:
            node = self.graph.get_node(u)
            if node:
                for p in node.adj_out:
                    if p.to_node in self._highlighted_nodes:
                        self._highlighted_pipes.add(p.pipe_id)

        self._render_network_elements()
        if self.simulator and self.simulator.history.size() > 0:
            self._update_display(self._display_snapshot or self.simulator.history.tail_data())

        seq_str = ", ".join(visited_order)

        self.lbl_algo_title.config(text=f"Recorrido DFS · Origen Pozo {start_id}", fg=THEME["accent"])
        self.lbl_algo_meta.config(text=f"Alcanzables: {len(visited_order)} de {self.graph.node_count()}  ·  Profundidad")
        self.lbl_algo_seq.config(text=f"Orden de visita DFS: {seq_str}")
        self.lbl_head_status.config(text=f"DFS ejecutado desde Pozo {start_id}: {len(visited_order)} pozos explorados")

    def _run_dijkstra_query(self):
        """Ejecuta Dijkstra para identificar la ruta de mayor retardo hasta la PTAR."""
        if not self.graph:
            return
        start_id = "1"
        if self._selected_item and self._selected_item[0] == "node":
            start_id = self._selected_item[1]

        try:
            path, total_delay = self.graph.dijkstra_max_delay(start_id, "31")
            self._highlighted_nodes = set(path)
            self._highlighted_pipes = set()
            for i in range(len(path) - 1):
                u, v = path[i], path[i + 1]
                node = self.graph.get_node(u)
                if node:
                    for p in node.adj_out:
                        if p.to_node == v:
                            self._highlighted_pipes.add(p.pipe_id)
                            break

            self._render_network_elements()
            if self.simulator and self.simulator.history.size() > 0:
                self._update_display(self.simulator.history.tail_data())

            path_str = " -> ".join(path)
            self.lbl_algo_title.config(text=f"Ruta Dijkstra · Pozo {start_id} a PTAR (31)", fg=THEME["accent"])
            self.lbl_algo_meta.config(text=f"Tránsito: {total_delay} min  ·  {len(path) - 1} tramos")
            self.lbl_algo_seq.config(text=f"Ruta: {path_str}")
            self.lbl_head_status.config(text=f"Ruta calculada a PTAR: {total_delay} min de tránsito")
        except Exception as e:  # noqa: BLE001 - mostrar errores de consulta sin cerrar la interfaz
            self.lbl_algo_title.config(text="Ruta no disponible", fg=THEME["pipe_c4"])
            self.lbl_algo_meta.config(text=f"No hay ruta desde Pozo {start_id} a PTAR")
            self.lbl_algo_seq.config(text=str(e))

    def _clear_highlight(self):
        """Limpia cualquier selección o resaltado de algoritmos de recorrido."""
        self._highlighted_pipes.clear()
        self._highlighted_nodes.clear()
        self.lbl_algo_title.config(text="Seleccione un pozo y ejecute recorrido", fg=THEME["text_muted"])
        self.lbl_algo_meta.config(text="Alcanzables: ---  ·  A PTAR: ---")
        self.lbl_algo_seq.config(text="Haga clic en un pozo del plano y luego en BFS, DFS o Ruta.")
        self._render_network_elements()
        if self.simulator and self.simulator.history.size() > 0:
            self._update_display(self.simulator.history.tail_data())
        self.lbl_head_status.config(text="Resaltado topológico limpiado.")
        self._render_network_elements()
        if self.simulator and self.simulator.history.size() > 0:
            self._update_display(self.simulator.history.tail_data())
        self.lbl_head_status.config(text="Resaltado topológico limpiado.")


def launch():
    """Inicia la aplicación."""
    app = BicentenarioApp()
    app.mainloop()


if __name__ == "__main__":
    launch()
