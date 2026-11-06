"""Configuración común de las pruebas.

Organización de la batería (marcadores de pytest, ver pyproject.toml). Cada
prueba recibe su categoría automáticamente según su nombre o su archivo:

    basico      casos normales con resultado conocido
    limite      bordes del dominio (ventana de ancho cero, un bus, 22:00, ...)
    adverso     casos difíciles o diseñados para que una estrategia falle
    aleatorio   instancias aleatorias reproducibles (semillas fijas)
    referencia  comparación con fuerza bruta, B&B o resultados conocidos
    entradas    entradas inválidas
    integracion línea de comandos y flujo completo
    escala      instancias grandes (rutas completas, cientos de vueltas)
    unitario    propiedades de un componente (tráfico, datos, restricciones)

Ejemplos:  python -m pytest -m aleatorio      python -m pytest -m "not escala"
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

_BY_NAME = ["basico", "limite", "adverso", "aleatorio", "referencia", "equivalencia", "escala"]
_ALL = {"basico", "limite", "adverso", "aleatorio", "referencia", "entradas", "integracion",
        "escala"}
_BY_FILE = {"test_entradas.py": "entradas", "test_cli.py": "integracion",
            "test_experimentos.py": "integracion",
            "test_aleatorias.py": "aleatorio", "test_escala.py": "escala"}


def pytest_collection_modifyitems(items):
    for item in items:
        name = item.originalname or item.name
        for tag in _BY_NAME:
            if f"test_{tag}" in name:
                item.add_marker(getattr(pytest.mark, "referencia" if tag == "equivalencia" else tag))
        tag = _BY_FILE.get(Path(str(item.fspath)).name)
        if tag:
            item.add_marker(getattr(pytest.mark, tag))
        if not any(m.name in _ALL for m in item.iter_markers()):
            item.add_marker(pytest.mark.unitario)
