"""
Punto de Entrada - Sistema de Simulación de Flujo Pluvial
Red de Alcantarillado · Ciudad Bicentenario, Cartagena de Indias

Modos de ejecución soportados:
  1. Interfaz Gráfica (GUI):
     python main.py

  2. Suite de Pruebas Unitarias de Estructuras de Datos y Algoritmos:
     python main.py --test

  3. Simulación Headless en Línea de Comandos (CLI):
     python main.py --cli --scenario 3 --ticks 60
"""

import argparse
import os
import sys

# Asegurar la resolución de rutas de los módulos del proyecto
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


from cli import run_cli_simulation


def main():
    parser = argparse.ArgumentParser(
        description="Sistema de Simulación Hidráulica - Red de Alcantarillado Ciudad Bicentenario"
    )
    parser.add_argument(
        "--test",
        action="store_true",
        help="Ejecuta la suite de pruebas unitarias que valida todas las estructuras de datos y algoritmos."
    )
    parser.add_argument(
        "--cli",
        action="store_true",
        help="Ejecuta una simulación en consola (CLI headless) sin abrir la interfaz gráfica."
    )
    parser.add_argument(
        "--scenario",
        type=int,
        default=3,
        choices=[1, 2, 3, 4, 5],
        help="Número de escenario de precipitación (1 a 5, por defecto 3)."
    )
    parser.add_argument(
        "--ticks",
        type=int,
        default=60,
        help="Duración de la simulación en minutos (por defecto 60)."
    )
    parser.add_argument(
        "--file",
        type=str,
        default=None,
        help="Ruta a archivo alternativo de red (.xlsx o .csv)."
    )

    args = parser.parse_args()
    if args.ticks <= 0:
        parser.error("--ticks debe ser mayor que cero")

    if args.test:
        from tests.test_suite import run_all_tests
        success = run_all_tests()
        sys.exit(0 if success else 1)
    elif args.cli:
        run_cli_simulation(scenario=args.scenario, ticks=args.ticks, file_path=args.file)
    else:
        from gui.qt.window import launch
        sys.exit(launch())


if __name__ == "__main__":
    main()
