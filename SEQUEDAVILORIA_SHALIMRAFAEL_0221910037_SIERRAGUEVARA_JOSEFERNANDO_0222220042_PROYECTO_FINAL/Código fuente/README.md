# Simulador de redes de alcantarillado

Al abrir, usa **Cargar red** para elegir un XLSX o CSV compatible desde la ubicación que desees. En **Documentación** se incluye el archivo de referencia. Activa **Comparar
escenarios** una vez. La tabla sigue el tiempo consultado y usa las corridas
ejecutadas de la red activa. Los escenarios sin ejecutar muestran ceros atenuados.
Si una corrida no tiene un registro en el instante consultado, se muestran
guiones. Se toma la corrida más reciente de cada escenario. En Reportes, **Instante** exporta el detalle de las
tuberías de la corrida actual. **Historial** exporta las corridas de la sesión,
separadas por número de corrida. Excel (.xlsx) incluye una tabla con filtros.
El CSV se abre en Excel con las columnas separadas.

Aplicación académica de estructuras de datos para explorar el transporte simplificado de escorrentía por la red. Requiere Python 3.11 y las dependencias de `requirements.txt`.

```powershell
python -m pip install -r requirements.txt
python main.py
python -m unittest discover -s tests -v
```

El Excel suministra fuentes, sumidero, tuberías, cuenca y escenarios. La capacidad `Q` se toma del valor guardado en el archivo; si una fórmula de Excel no tiene valor calculado guardado, hay que abrir y guardar el archivo con una aplicación que calcule fórmulas. El CSV debe incluir columnas fuentes, sumidero, coeficiente, area_ha y lluvia_1 a lluvia_5. La primera fila de datos contiene los valores de la red y las fuentes se separan con |. Las columnas de tuberías conservan el formato del archivo de referencia.

En la interfaz seleccione un escenario, duración e intervalo en segundos; la duración debe ser divisible por el intervalo. Inicie, pause y recorra el historial con la línea temporal. El color de la línea indica caudal transportado/capacidad. Un borde rojo oscuro marca demanda superior a la capacidad. El exceso se almacena en el pozo hasta su capacidad y el resto se contabiliza como desborde.

La barra lateral permite cambiar entre simulación, topología, análisis, reportes y configuración. El panel de trabajo se puede ocultar y recuperar desde el mapa. La ficha técnica muestra datos del elemento seleccionado. Para comparar BFS y DFS, seleccione un pozo en el mapa o en el selector de Topología: los números sobre el grafo indican el orden de visita. Desde el pozo 1 ambos pueden coincidir; desde el pozo 6 los órdenes difieren. Ambos pueden alcanzar el mismo conjunto de nodos.

La cuenca se reparte uniformemente entre las fuentes: 388 / 8 = 48,5 ha por fuente para el archivo original, como recomendó el docente. Se aplica la fórmula indicada en la guía. El volumen desbordado se contabiliza fuera de la red; no se reintegra. La lluvia se mantiene constante durante el escenario; la velocidad se aproxima con Manning a sección llena y el tránsito se redondea hacia arriba al intervalo. La geometría de pozos es un supuesto académico. El modelo no es un diagnóstico hidráulico ni reemplaza SWMM.

Si el Excel incluye una hoja Coordenadas o Coordinates con columnas ID, X e Y y una fila por nodo, el plano respeta esas coordenadas. Si no existe esa hoja, la distribución se calcula a partir de las conexiones de la red. Es un esquema y no representa coordenadas geográficas ni distancias medidas. NetworkX se utiliza para la distribución visual; el grafo, los recorridos y la simulación se ejecutan mediante las estructuras propias. Los identificadores de las tuberías pueden ocultarse en Configuración y buscarse o seleccionarse directamente.

En P57, el Excel indica F → H, diámetro 12 pulgadas (0,3048 m), longitud 329,35 m y capacidad 0,08743095 m³/s. El comentario de un estudiante señala una diferencia con otro documento; el docente no especifica en su respuesta una corrección para P57. Se conserva el Excel y no se asume que 0,09 sea un diámetro.

La comparación utiliza las ejecuciones realizadas por el usuario en la red cargada y muestra los registros disponibles para el instante seleccionado. La exportación instantánea usa el instante consultado. Estos resultados son académicos y dependen de las entradas y simplificaciones, por lo que no deben usarse para proponer obras sin validación profesional.

`main.py` inicia la interfaz gráfica de `gui/qt`. Las estructuras y los algoritmos del grafo están en `core/structures`, la simulación en `core/simulation` y los informes en `reports`.
