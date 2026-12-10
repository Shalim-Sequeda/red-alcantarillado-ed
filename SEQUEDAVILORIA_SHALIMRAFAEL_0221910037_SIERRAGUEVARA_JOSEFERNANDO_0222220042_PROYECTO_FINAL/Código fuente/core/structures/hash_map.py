# Integrantes del proyecto
# Shalim Rafael Sequeda Viloria | Código: 0221910037
# José Fernando Sierra Guevara | Código: 0222220042
"""
Estructura de Datos: Tabla Hash (HashMap) - Implementación propia desde cero.
Usada en: Búsqueda O(1) de nodos y tuberías por identificador (string o int).
Colisiones resueltas por encadenamiento (chaining) con listas enlazadas propias.
"""


class _HashEntry:
    """Par clave-valor con puntero al siguiente entry (encadenamiento)."""

    def __init__(self, key, value):
        self.key = key
        self.value = value
        self.next = None   # Siguiente entry en el mismo bucket


class HashMap:
    """
    Tabla Hash con encadenamiento por colisión.
    Redimensionamiento automático cuando el factor de carga supera 0.75.
    Complejidad promedio: get/put/delete -> O(1). Peor caso: O(n).
    """

    _INITIAL_CAPACITY = 64
    _LOAD_FACTOR_THRESHOLD = 0.75

    def __init__(self, initial_capacity=None):
        self._capacity = initial_capacity if initial_capacity is not None else self._INITIAL_CAPACITY
        self._buckets = [None] * self._capacity
        self._count = 0

    # Función hash interna

    def _hash(self, key):
        """
        Convierte la clave a un índice de bucket.
        Acepta claves str o int. Para str usa hash de Python (determinístico
        dentro de la misma sesión); para cualquier otro tipo usa hash().
        """
        raw = hash(str(key))          # Normalizar a str para consistencia
        return raw % self._capacity

    # Operaciones principales

    def put(self, key, value):
        """
        Inserta o actualiza la clave con el valor dado.
        Si el factor de carga supera el umbral, redimensiona la tabla.
        O(1) amortizado.
        """
        idx = self._hash(key)
        entry = self._buckets[idx]

        # Buscar si la clave ya existe en el bucket
        while entry is not None:
            if entry.key == key:
                entry.value = value   # Actualizar valor existente
                return
            entry = entry.next

        # Clave nueva: insertar al inicio del bucket (O(1))
        new_entry = _HashEntry(key, value)
        new_entry.next = self._buckets[idx]
        self._buckets[idx] = new_entry
        self._count += 1

        # Redimensionar si es necesario
        if self._count / self._capacity >= self._LOAD_FACTOR_THRESHOLD:
            self._resize()

    def get(self, key, default=None):
        """
        Retorna el valor asociado a la clave, o `default` si no existe.
        O(1) amortizado.
        """
        idx = self._hash(key)
        entry = self._buckets[idx]
        while entry is not None:
            if entry.key == key:
                return entry.value
            entry = entry.next
        return default

    def delete(self, key):
        """
        Elimina la clave de la tabla. Retorna el valor eliminado o None.
        O(1) amortizado.
        """
        idx = self._hash(key)
        entry = self._buckets[idx]
        prev = None

        while entry is not None:
            if entry.key == key:
                if prev is None:
                    self._buckets[idx] = entry.next
                else:
                    prev.next = entry.next
                self._count -= 1
                return entry.value
            prev = entry
            entry = entry.next
        return None

    def remove(self, key):
        """Alias de delete(). Retorna True si se elimino la clave, False si no existia."""
        return self.delete(key) is not None

    def contains(self, key):
        """Retorna True si la clave existe en la tabla. O(1) amortizado."""
        return self.get(key, _SENTINEL) is not _SENTINEL

    def keys(self):
        """Genera todas las claves almacenadas. O(n)."""
        for bucket in self._buckets:
            entry = bucket
            while entry is not None:
                yield entry.key
                entry = entry.next

    def values(self):
        """Genera todos los valores almacenados. O(n)."""
        for bucket in self._buckets:
            entry = bucket
            while entry is not None:
                yield entry.value
                entry = entry.next

    def items(self):
        """Genera pares (clave, valor). O(n)."""
        for bucket in self._buckets:
            entry = bucket
            while entry is not None:
                yield (entry.key, entry.value)
                entry = entry.next

    def size(self):
        """Retorna el número de claves almacenadas."""
        return self._count

    def is_empty(self):
        """Retorna True si la tabla no tiene entradas."""
        return self._count == 0

    # Redimensionamiento

    def _resize(self):
        """
        Duplica la capacidad de la tabla y re-hashea todas las entradas.
        O(n) - solo ocurre logarítmicamente durante las inserciones.
        """
        old_buckets = self._buckets
        self._capacity *= 2
        self._buckets = [None] * self._capacity
        self._count = 0  # put() lo incrementará de nuevo

        for bucket in old_buckets:
            entry = bucket
            while entry is not None:
                self.put(entry.key, entry.value)
                entry = entry.next

    # Interfaz dict-like para comodidad

    def __setitem__(self, key, value):
        self.put(key, value)

    def __getitem__(self, key):
        result = self.get(key, _SENTINEL)
        if result is _SENTINEL:
            raise KeyError(f"Clave no encontrada: {key!r}")
        return result

    def __contains__(self, key):
        return self.contains(key)

    def __len__(self):
        return self._count

    def __iter__(self):
        return iter(self.keys())

    def __repr__(self):
        pairs = [f"{k!r}: {v!r}" for k, v in self.items()]
        return f"HashMap({{{', '.join(pairs)}}})"


# Centinela privado para distinguir None como valor válido de "no encontrado"
class _Sentinel:
    def __repr__(self):
        return "<SENTINEL>"


_SENTINEL = _Sentinel()
