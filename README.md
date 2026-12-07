# Simulador de Ciudad Bicentenario

Al abrir, usa **Cargar red** para elegir el XLSX o el CSV. Activa **Comparar
escenarios** una vez. La tabla sigue el tiempo consultado y usa las corridas
ejecutadas de la red activa. Las filas sin registro en ese instante muestran
ceros atenuados. Si un escenario tiene varias corridas, se usa la última que
registró ese instante. En Reportes, **Instante** exporta el detalle de las
tuberías de la corrida actual. **Historial** exporta las corridas de la sesión,
separadas por número de corrida. Excel (.xlsx) incluye una tabla con filtros.
El CSV se abre en Excel con las columnas separadas.

Aplicación académica de estructuras de datos para explorar el transporte simplificado de escorrentía por la red. Requiere Python 3.11 y las dependencias de `requirements.txt`.

```powershell
python -m pip install -r requirements.txt
python main.py
python main.py --cli --scenario 3 --ticks 60
python tests/test_suite.py
python -m unittest discover -s tests -v
```

El Excel suministra fuentes, sumidero, tuberías, cuenca y escenarios. La capacidad `Q` se toma del valor guardado en el archivo; si una fórmula de Excel no tiene valor calculado guardado, hay que abrir y guardar el archivo con una aplicación que calcule fórmulas. El CSV contiene solo tuberías: para las demás entradas se utilizan los parámetros originales de Bicentenario definidos en `core/model/hydrology.py`.

En la interfaz seleccione un escenario, duración e intervalo en segundos; la duración debe ser divisible por el intervalo. Inicie, pause y recorra el historial con la línea temporal. El color de la línea indica caudal transportado/capacidad. Un borde rojo oscuro marca demanda superior a la capacidad. El exceso se almacena en el pozo hasta su capacidad y el resto se contabiliza como desborde.

La barra lateral permite cambiar entre simulación, topología, análisis, reportes y configuración. El panel de trabajo se puede ocultar y recuperar desde el mapa; el menú también se puede contraer. La ficha técnica muestra datos del elemento seleccionado. Para comparar BFS y DFS, seleccione un pozo en el mapa o en el selector de Topología: los números sobre el grafo indican el orden de visita. Desde el pozo 1 ambos pueden coincidir; desde el pozo 6 los órdenes difieren. Ambos pueden alcanzar el mismo conjunto de nodos.

La cuenca se reparte uniformemente entre las fuentes: 388 / 8 = 48,5 ha por fuente para el archivo original, como recomendó el docente. Se aplica la fórmula indicada en la guía. El volumen desbordado se contabiliza fuera de la red; no se reintegra. La lluvia se mantiene constante durante el escenario; la velocidad se aproxima con Manning a sección llena y el tránsito se redondea hacia arriba al intervalo. La geometría de pozos es un supuesto académico. El modelo no es un diagnóstico hidráulico ni reemplaza SWMM.

Las coordenadas de `NODE_COORDINATES` son **posiciones gráficas aproximadas** inspiradas en el anexo de la guía, no coordenadas geográficas ni mediciones. El grafo y algoritmos centrales son propios y se dibujan mediante un lienzo vectorial de PySide6. La vista conserva la escala uniforme del dibujo anterior. NetworkX se usa en una proyección dirigida del lienzo; los recorridos y el motor operan sobre el grafo propio. Los identificadores de las tuberías aparecen por defecto y se pueden ocultar en Configuración; también se pueden buscar o seleccionar directamente.

En P57, el Excel indica F → H, diámetro 12 pulgadas (0,3048 m), longitud 329,35 m y capacidad 0,08743095 m³/s. El comentario de un estudiante señala una diferencia con otro documento; el docente no especifica en su respuesta una corrección para P57. Se conserva el Excel y no se asume que 0,09 sea un diámetro.

La comparación simula los cinco escenarios con copias independientes del grafo. La exportación instantánea usa el instante consultado. Estos resultados son académicos y dependen de las entradas y simplificaciones, por lo que no deben usarse para proponer obras sin validación profesional.
