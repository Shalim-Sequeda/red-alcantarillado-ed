# Proyecto final: simulación de la red de Ciudad Bicentenario

## 1. Objetivo y alcance

Esta aplicación académica representa la red de alcantarillado como un grafo dirigido y simula, en intervalos discretos, el desplazamiento simplificado de la escorrentía desde las fuentes hasta el sumidero. Permite seleccionar escenarios, inspeccionar tuberías y pozos, comparar resultados y exportar informes. No resuelve las ecuaciones de Saint-Venant ni sustituye un estudio hidráulico profesional.

## 2. Entradas y representación

El archivo `DataSetBicentenario.xlsx` contiene las hojas `Source(s)`, `Sink(s)`, `Pipe(s)`, `Drainage Basin` y `Precipitation Scenarios`. El cargador lee la capacidad máxima guardada en la columna Q; no recalcula el valor de entrada. Si una fórmula no dispone de valor calculado guardado, hay que recalcular y guardar el archivo en un programa de hojas de cálculo. El CSV suministrado contiene únicamente tuberías; al cargarlo se emplean los parámetros originales de fuentes, sumidero, cuenca y escenarios definidos en el programa.

El archivo original produce 46 nodos, 59 tuberías, ocho fuentes (1, 6, 9, 17, 18, 19, 20 y 27) y el sumidero 31. El algoritmo valida ciclos y conectividad desde las fuentes. Las posiciones en pantalla son coordenadas gráficas aproximadas definidas manualmente con referencia al anexo de la guía: no representan coordenadas geográficas ni distancias medidas. Las conexiones proceden del archivo de datos. El grafo central es propio. NetworkX recibe una proyección dirigida para el dibujo en PySide6.

**P57:** el Excel identifica el tramo F → H con diámetro de 12 pulgadas = 0,3048 m, longitud de 329,35 m y capacidad 0,08743095 m³/s. Una observación de un estudiante menciona una discrepancia con otro documento; la respuesta visible del docente no fija una corrección para esta tubería. Se conserva el Excel y la discrepancia queda pendiente de aclaración.

## 3. Modelo y supuestos

Se usa la fórmula de la guía: Q = 0,00278 · C · I · A, con I en mm/h y A en hectáreas. El área de 388 ha se reparte uniformemente entre las ocho fuentes: 48,5 ha por fuente, según la recomendación del docente. El coeficiente C y la intensidad se leen del Excel. Para cada escenario se mantiene constante la lluvia durante el periodo configurado; tiempo seco no incluye caudal sanitario.

El caudal que sale de un pozo se reparte proporcionalmente a la capacidad de sus tuberías salientes. Para cada tubería, el modelo distingue la **demanda asignada** del **caudal efectivamente transportado**, que no supera Qmax. El color principal indica utilización: caudal transportado/Qmax × 100. El borde rojo oscuro indica que la demanda supera la capacidad. El volumen no aceptado queda almacenado en el pozo hasta su capacidad y el excedente se contabiliza como desborde acumulado fuera de la red.

El tiempo de tránsito se aproxima por longitud/velocidad; la velocidad de referencia se calcula con Manning a sección llena y el tiempo se redondea hacia arriba a un número entero de intervalos. Se supone una cámara cilíndrica de 1,20 m de diámetro y 2 m de profundidad en cada pozo: es un supuesto del modelo, no una medición ni una certificación normativa. Los eventos se programan con una cola de prioridad. El balance volumétrico suma descarga, agua en tránsito, almacenamiento y desborde; un error pequeño verifica la contabilidad del modelo, no la validez hidráulica de los supuestos.

## 4. Arquitectura y estructuras

- `main.py`: selección del modo GUI, CLI o pruebas. `cli.py`: ejecución y presentación de consola.
- `core/model`: entidades, hidrología y lectura de archivos.
- `core/structures`: grafo dirigido, adyacencias, tabla hash, cola FIFO, pila LIFO, lista doblemente enlazada y cola de prioridad propias. BFS y DFS utilizan las estructuras propias; se incluye ordenamiento de tuberías críticas.
- `core/simulation`: avance temporal, instantáneas y comparación de escenarios sobre copias aisladas.
- `gui/qt`: presentación PySide6, lienzo vectorial, sistema de diseño y adaptador al motor. La clase de ventana aún concentra parte de la coordinación de interacciones; es una limitación de mantenibilidad. La presentación Tkinter anterior se conserva como código recuperable.
- `reports`: exportación CSV de resultados e historial.

## 5. Resultados reproducibles de referencia

Con el Excel original, 60 minutos y pasos de 60 segundos, se obtuvieron los siguientes volúmenes acumulados. Los valores son salidas del modelo académico y dependen de los supuestos anteriores.

| Escenario | Intensidad mm/h | Entrada m³ | Descarga PTAR m³ | En tránsito m³ | Tramos con demanda > 100 % al final |
|---|---:|---:|---:|---:|---:|
| 1 | 0 | 0,00 | 0,00 | 0,00 | 0 |
| 2 | 10 | 29.123,28 | 474,68 | 906,23 | 15 |
| 3 | 30 | 87.369,84 | 474,68 | 906,23 | 15 |
| 4 | 60 | 174.739,68 | 474,68 | 906,23 | 15 |
| 5 | 100 | 291.232,80 | 474,68 | 906,23 | 15 |

Los volúmenes restantes están almacenados o desbordados. Los valores redondeados mostraron un error global de balance de 0,000000000 %. No deben interpretarse como diagnóstico de la infraestructura real o como recomendación de obras. La [EPA describe SWMM](https://www.epa.gov/water-research/storm-water-management-model-swmm) como una herramienta de simulación de escorrentía y drenaje; no se ha realizado una comparación calibrada con SWMM.

## 6. Manejo de la aplicación y pruebas

Instale dependencias y ejecute desde la carpeta del proyecto:

```powershell
python -m pip install -r requirements.txt
python main.py
python main.py --cli --scenario 3 --ticks 60
python tests/test_suite.py
python -m unittest discover -s tests -v
```

En la interfaz se selecciona escenario, duración e intervalo; la duración debe ser divisible por el intervalo. Iniciar, pausar y el control temporal permiten consultar resultados. La ficha y la exportación instantánea usan el instante visualizado. La comparación usa copias del grafo. La ficha y el CSV distinguen la utilización del transporte y la demanda sobre capacidad.

La suite original contiene ocho comprobaciones; las pruebas de regresión adicionales cubren lectura de la capacidad de P57 en XLSX y CSV, tránsito de un paso, sobrecarga, balance, convergencia, divergencia, repetibilidad, intervalos y aislamiento de la comparación. Estos controles no sustituyen una validación exhaustiva de la GUI, la comparación visual con el anexo ni una calibración externa. Las capturas para la entrega y la sustentación deben prepararse a partir de la aplicación real.

La prueba de correspondencia verifica los 59 identificadores y sus extremos dirigidos en el XLSX y el CSV.
