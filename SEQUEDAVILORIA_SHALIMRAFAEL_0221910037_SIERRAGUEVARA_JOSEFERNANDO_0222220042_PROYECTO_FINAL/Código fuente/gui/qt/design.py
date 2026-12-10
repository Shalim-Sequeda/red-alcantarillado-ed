# Integrantes del proyecto
# Shalim Rafael Sequeda Viloria | Código: 0221910037
# José Fernando Sierra Guevara | Código: 0222220042
"""Tokens de color, iconografía SVG y estilo reutilizable de HydroFlow."""
from pathlib import Path

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

COLORS = {'background':'#070d16','panel':'#0b1726','surface':'#10243a','border':'#203b56',
          'accent':'#00b8e5','text':'#eef5ff','muted':'#a3b7ce','green':'#24dc73',
          'yellow':'#e3ca14','orange':'#f08a25','red':'#ef434b','over':'#a73743'}
PATHS = {
 'sidebar':'<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M14 5v14M17 9h1m-1 3h1"/>',
 'pipe':'<path d="M3 12h5V5h10v5h-5v7H3zM6 12v5M15 5v5M3 10v9M18 3v9"/>',
 'manhole':'<ellipse cx="12" cy="8" rx="8" ry="4"/><path d="M4 8v7c0 2 4 4 8 4s8-2 8-4V8M8 8h8M12 6v4"/>',
 'rain':'<path d="M6 14a4 4 0 0 1 0-8 6 6 0 0 1 11 1 3.5 3.5 0 0 1 1 7H6ZM7 17l-2 3m7-3-2 3m7-3-2 3"/>',
 'outfall':'<path d="M3 5h10v6H3m2-6v6m13-2v5m-2-2 2 2 2-2M3 18q2-2 4 0t4 0 4 0 4 0 3 0"/>',
 'storage':'<path d="M4 4h16M6 4v12c0 4 12 4 12 0V4M6 12q3-2 6 0t6 0M9 8h3"/>',
 'drop':'<path d="M12 2C9 6 5 10 5 14a7 7 0 0 0 14 0c0-4-4-8-7-12z"/><path d="M8 15a4 4 0 0 0 4 4"/>',
 'network':'<circle cx="5" cy="5" r="2"/><circle cx="19" cy="5" r="2"/><circle cx="12" cy="19" r="2"/><path d="M7 6l4 11M17 6l-4 11M7 5h10"/>',
 'play':'<path d="M8 5v14l11-7z"/>','pause':'<path d="M8 5v14M16 5v14"/>',
 'reset':'<path d="M4 11a8 8 0 1 1 2 6M4 5v6h6"/>',
 'back':'<path d="M15 5l-7 7 7 7M5 5v14"/>','next':'<path d="M9 5l7 7-7 7M19 5v14"/>',
 'analysis':'<path d="M4 19V5M4 19h16M7 15l4-4 3 2 5-7"/>',
 'report':'<path d="M6 3h8l4 4v14H6zM14 3v5h4M9 12h6M9 16h6"/>',
 'settings':'<circle cx="12" cy="12" r="3"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5L19 19M19 5l-1.5 1.5M6.5 17.5L5 19"/>',
 'search':'<circle cx="10" cy="10" r="6"/><path d="m15 15 5 5"/>',
 'upload':'<path d="M4 19h16M12 16V3M7 8l5-5 5 5"/>',
 'zoom_in':'<circle cx="10" cy="10" r="6"/><path d="m15 15 5 5M10 7v6M7 10h6"/>',
 'zoom_out':'<circle cx="10" cy="10" r="6"/><path d="m15 15 5 5M7 10h6"/>',
 'fit':'<path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"/>',
 'center':'<circle cx="12" cy="12" r="7"/><circle cx="12" cy="12" r="2"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3"/>',
 'menu':'<path d="M4 6h16M4 12h16M4 18h16"/>',
}

def icon(name, color='#c8d9eb', size=22):
    body=PATHS[name]
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><g fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{body}</g></svg>'
    pixmap=QPixmap(size,size); pixmap.fill(Qt.GlobalColor.transparent)
    renderer=QSvgRenderer(QByteArray(svg.encode()))
    painter=QPainter(pixmap); renderer.render(painter); painter.end()
    return QIcon(pixmap)


def brand_icon(size=44):
    svg = b'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48">
    <defs><linearGradient id="water" x1="0" y1="0" x2="0" y2="1">
    <stop stop-color="#35e7ff"/><stop offset="0.55" stop-color="#008bef"/>
    <stop offset="1" stop-color="#0456b4"/></linearGradient></defs>
    <path d="M24 2 C19 10 8 20 8 30 A16 16 0 0 0 40 30 C40 20 29 10 24 2Z"
    fill="url(#water)" stroke="#55eaff" stroke-width="1.5"/>
    <path d="M13 30 A11 11 0 0 0 34 35" fill="none" stroke="#b7f8ff" stroke-width="2" stroke-linecap="round"/>
    </svg>'''
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    QSvgRenderer(QByteArray(svg)).render(painter)
    painter.end()
    return pixmap

STYLE = """
QMainWindow, QWidget#root { background:#050e19; color:#eef5ff; }
QWidget { background:transparent; color:#eef5ff; font-family:'Segoe UI'; font-size:14px; }
QFrame#rail { background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #06111e,stop:1 #0a1d30); border-right:1px solid #1a3852; }
QFrame#panel, QFrame#map, QFrame#console { background:#091727; border:1px solid #234866; border-radius:10px; }
QFrame#subpanel { background:#0a192a; border:1px solid #28516f; border-radius:14px; }
QFrame#networkStatus { background:#071827; border:1px solid #28516f; border-radius:6px; }
QFrame#consoleRule { background:#1a344b; }
QFrame#mapTools { background:#0b1c2e; border:1px solid #28516f; border-radius:12px; }
QPushButton#mapTool { background:transparent; border:0; border-radius:7px; padding:4px; }
QPushButton#mapTool:hover { background:#173a55; }
QPushButton#mapTool:pressed { background:#07577d; }
QPushButton#mapTool:focus { border:1px solid #00b8e5; }
QLabel { background:transparent; border:0; }
QLabel#heading { font-size:28px; font-weight:700; color:#f7fbff; }
QLabel#section { font-size:16px; font-weight:650; color:#eef5ff; }
QLabel#muted { color:#a3b7ce; }
QLabel#metric { font-size:20px; font-weight:700; color:#f4f8ff; }
QLabel#accent { color:#00b8e5; font-weight:700; }
QLabel#detailValue { font-weight:600; color:#eef5ff; }
QLabel#netStatus { background:#091c2e; color:#62e8ff; border:1px solid #244c68; border-radius:11px; padding:8px 11px; font-weight:600; }
QPushButton { background:#0c2034; color:#dce9f7; border:1px solid #254b68; border-radius:9px; padding:8px 12px; font-weight:600; }
QPushButton:hover { background:#193754; border-color:#34769a; }
QPushButton:pressed { background:#0b5477; }
QPushButton:focus { border:1px solid #00b8e5; }
QPushButton:disabled { color:#566b81; background:#0d1927; border-color:#1c3043; }
QPushButton#primary { background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #04bced,stop:1 #0757b8); border:1px solid #16d0f5; color:white; }
QPushButton#primary:hover { background:#079cda; }
QPushButton#nav { background:transparent; text-align:left; border:0; padding:12px 14px; font-size:15px; color:#c4d2e3; }
QPushButton#nav:hover { background:#102b44; color:white; }
QPushButton#nav:checked { background:#10344f; border:1px solid #226185; border-radius:7px; padding:11px 13px; color:white; }
QPushButton#headerSearch { background:#091727; }
QPushButton#headerLoad { background:#10344f; border-color:#2e6085; }
QPushButton#headerSearch:hover, QPushButton#headerLoad:hover { background:#193754; }
QPushButton#tab { background:transparent; border:0; border-bottom:2px solid transparent; border-radius:0; padding:9px; }
QPushButton#tab:checked { color:#eafaff; border-bottom:2px solid #00b8e5; background:#112b42; }
QComboBox,QSpinBox,QLineEdit { color:#edf6ff; background:#10243a; border:1px solid #2b4d6a; border-radius:6px; padding:7px; selection-background-color:#086e9d; }
QComboBox:hover,QSpinBox:hover,QLineEdit:hover { border-color:#00b8e5; }
QComboBox:focus,QSpinBox:focus,QLineEdit:focus { border:1px solid #00b8e5; }
QComboBox::drop-down { border:0; width:26px; }
QComboBox QAbstractItemView { background:#10243a; color:white; selection-background-color:#0b628b; }
QSpinBox::up-button,QSpinBox::down-button { width:18px; border:0; background:#17334d; }
QSlider::groove:horizontal { height:6px; background:#263e59; border-radius:3px; }
QSlider::sub-page:horizontal { background:#00a9d1; border-radius:3px; }
QSlider::handle:horizontal { background:#00c7ea; width:16px; margin:-5px 0; border-radius:8px; }
QTableWidget { background:#0b1726; alternate-background-color:#102338; border:0; gridline-color:#203b56; selection-background-color:#164a67; }
QHeaderView::section { background:#10243a; color:#a3b7ce; border:0; padding:7px; }
QScrollBar:vertical { background:#0c1929; width:10px; }
QScrollBar::handle:vertical { background:#345777; border-radius:5px; min-height:28px; }
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical { height:0; }
"""

_icons = Path(__file__).resolve().parent / 'icons'
STYLE += f"""
QComboBox::down-arrow {{ image: url("{_icons.as_posix()}/down.svg"); width: 12px; height: 12px; }}
QSpinBox::up-arrow {{ image: url("{_icons.as_posix()}/up.svg"); width: 10px; height: 10px; }}
QSpinBox::down-arrow {{ image: url("{_icons.as_posix()}/down.svg"); width: 10px; height: 10px; }}
"""
