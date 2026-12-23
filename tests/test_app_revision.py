"""Pruebas de la revisión técnica 2026-12-23 (sin Streamlit real ni BD de producción).

Ejecutar: python3 -m pytest tests/ -q   (o python3 tests/test_app_revision.py)
"""
import importlib.util
import os
import sqlite3
import sys
import tempfile
import types
from pathlib import Path

# --- Stub mínimo de streamlit antes de importar la app ---
st = types.ModuleType("streamlit")
st.set_page_config = lambda **kw: None
st.cache_resource = lambda f: f
st.session_state = {}
st.secrets = {}
sys.modules["streamlit"] = st

# BD local inexistente a propósito: importar no debe crearla.
_tmp = tempfile.mkdtemp()
os.environ["OPOSICION_DB"] = str(Path(_tmp) / "no-existe.db")
for var in ("TURSO_DATABASE_URL", "TURSO_AUTH_TOKEN"):
    os.environ.pop(var, None)

spec = importlib.util.spec_from_file_location(
    "app_tai", Path(__file__).resolve().parent.parent / "app" / "app.py")
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)


def test_arranque_sin_bd_local_no_crea_vacia():
    app.DB_PATH = Path(_tmp) / "no-existe.db"
    os.environ["OPOSICION_DB"] = str(app.DB_PATH)
    try:
        app.get_conn()
        raise AssertionError("debió fallar sin BD local ni Turso")
    except FileNotFoundError:
        pass
    assert not Path(os.environ["OPOSICION_DB"]).exists()


def test_srs_dificil_no_alarga():
    for intervalo in (1, 3, 5, 10, 30, 90, 365):
        r = app.calcular_srs(2.5, intervalo, "dificil")
        assert r["intervalo"] <= max(intervalo, 1), (intervalo, r)
    assert app.calcular_srs(2.5, 30, "dificil")["intervalo"] == 21


def test_srs_ease_interviene_y_tope():
    bajo = app.calcular_srs(1.3, 30, "bien")["intervalo"]
    alto = app.calcular_srs(3.0, 30, "bien")["intervalo"]
    assert alto > bajo
    assert app.calcular_srs(3.0, 540, "facil")["intervalo"] == 730
    assert app.calcular_srs(2.5, 0, "otra_vez")["intervalo"] == 1
    assert app.calcular_srs(2.5, 0, "bien")["intervalo"] == 3


def _bd_prueba():
    ruta = Path(_tmp) / "prueba.db"
    if ruta.exists():
        ruta.unlink()
    c = sqlite3.connect(ruta)
    c.executescript("""
        CREATE TABLE srs_items (item_key TEXT PRIMARY KEY, ease REAL, intervalo_dias INTEGER,
            estado TEXT, due TEXT, ultima_respuesta TEXT,
            veces_fallada INTEGER DEFAULT 0, veces_acertada INTEGER DEFAULT 0);
        CREATE TABLE srs_historial (item_key TEXT, fecha TEXT, respuesta TEXT, intervalo INTEGER);
        INSERT INTO srs_items VALUES ('test:t1:p1', 2.5, 10, 'en-progreso', '2026-12-23', NULL, 0, 0);
        INSERT INTO srs_items VALUES ('sup:p1', 2.5, 10, 'en-progreso', '2026-12-23', NULL, 0, 0);
    """)
    c.commit(); c.close()
    os.environ["OPOSICION_DB"] = str(ruta)
    app.DB_PATH = ruta
    return ruta


def test_actualizar_srs_atomico_sqlite():
    _bd_prueba()
    r = app.actualizar_srs("test:t1:p1", "bien", espejos=["sup:p1"])
    assert r["intervalo"] == 30  # 10 × ease 2,5 = 25 → escalón 30
    conn = app.get_conn()
    filas = conn.execute("SELECT item_key, intervalo_dias FROM srs_items ORDER BY item_key").fetchall()
    assert [f[1] for f in filas] == [30, 30]
    assert conn.execute("SELECT COUNT(*) FROM srs_historial").fetchone()[0] == 1
    # Lote con una sentencia mala: no entra ninguna.
    try:
        app.ejecutar_lote(conn, [
            ("UPDATE srs_items SET intervalo_dias = 99 WHERE item_key = 'test:t1:p1'", ()),
            ("INSERT INTO tabla_que_no_existe VALUES (1)", ()),
        ])
        raise AssertionError("debió fallar")
    except sqlite3.Error:
        pass
    assert conn.execute(
        "SELECT intervalo_dias FROM srs_items WHERE item_key='test:t1:p1'").fetchone()[0] == 30


def test_cloze_validacion():
    assert app.validar_cloze({"texto": "La {{RAM}} y la {{ROM}}", "respuestas": ["RAM", "ROM"]})[0]
    assert not app.validar_cloze({"texto": "La {{RAM}} y la {{ROM}}", "respuestas": ["RAM"]})[0]
    assert not app.validar_cloze({"texto": "Sin huecos", "respuestas": []})[0]
    assert not app.validar_cloze({"texto": "", "respuestas": ["x"]})[0]
    assert not app.validar_respuesta_cloze("", ["RAM"])
    assert app.validar_respuesta_cloze("ram", ["RAM"])


def test_resolver_sup_conserva_clave():
    fila = {"pregunta_id": "p1", "tema_id": "t1", "concepto_id": None, "enunciado": "¿?",
            "opciones": '["A","B"]', "correcta": 0, "explicacion": "", "referencia": "",
            "dificultad": None, "verificado": 1, "origen": "examen"}
    it = app._item_test(fila, {}, item_key="sup:p1", espejos=["test:t1:p1"])
    assert it["item_key"] == "sup:p1" and it["espejos"] == ["test:t1:p1"]


if __name__ == "__main__":
    for nombre, fn in sorted(globals().items()):
        if nombre.startswith("test_"):
            fn(); print("OK", nombre)
    print("Todas las pruebas pasan.")
