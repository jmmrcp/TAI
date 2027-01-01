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
    # Variante de Joe 2026-12-24: «difícil» mantiene el intervalo tal cual.
    for intervalo in (1, 3, 5, 10, 30, 90, 365):
        r = app.calcular_srs(2.5, intervalo, "dificil")
        assert r["intervalo"] == max(intervalo, 1), (intervalo, r)
    assert app.calcular_srs(2.5, 30, "dificil")["intervalo"] == 30


def test_srs_ease_interviene_y_tope():
    # Variante de Joe 2026-12-24: sin tope de intervalo.
    bajo = app.calcular_srs(1.3, 30, "bien")["intervalo"]
    alto = app.calcular_srs(3.0, 30, "bien")["intervalo"]
    assert alto > bajo
    assert app.calcular_srs(3.0, 540, "facil")["intervalo"] > 730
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


def test_barajar_opciones_mapeo():
    # Joe 2026-12-24: las opciones cambian de orden en cada presentación y la
    # corrección mapea la posición mostrada al índice original sin error.
    import itertools
    import random as _random
    rng = _random.Random(20261224)
    for _ in range(2000):
        perm = app.barajar_opciones(4, rng=rng)
        assert sorted(perm) == [0, 1, 2, 3]
        assert perm != [0, 1, 2, 3]  # nunca el orden original
    # Con orden anterior, el nuevo difiere de él y del original.
    for anterior in itertools.permutations(range(4)):
        for _ in range(20):
            perm = app.barajar_opciones(4, anterior=list(anterior), rng=rng)
            assert perm != list(anterior) and perm != [0, 1, 2, 3]
    # Mapeo: en cualquier permutación, pulsar la posición de la correcta
    # registra el índice original correcto; cualquier otra, uno incorrecto.
    for perm in itertools.permutations(range(4)):
        for correcta in range(4):
            for pos, original in enumerate(perm):
                assert (original == correcta) == (pos == perm.index(correcta))
    assert app.barajar_opciones(1) == [0]
    assert app.barajar_opciones(2, rng=rng) == [1, 0]


def test_orden_opciones_estable_y_nuevo_al_avanzar():
    item = {"item_key": "test:t1:pX", "opciones": ["a", "b", "c", "d"], "correcta": 2}
    app.st.session_state.clear()
    app.st.session_state["index"] = 0
    p1 = app.orden_opciones(item)
    assert app.orden_opciones(item) == p1  # reruns: mismo orden
    assert app.orden_opciones(item) == p1
    # Nueva presentación (otro índice o sesión nueva): orden distinto.
    app.st.session_state.pop("orden_opciones_actual")
    app.st.session_state["index"] = 5
    p2 = app.orden_opciones(item)
    assert p2 != p1 and p2 != [0, 1, 2, 3]
    app.st.session_state.clear()
    app.st.session_state["index"] = 0
    # Sin memoria de la sesión del navegador puede salir cualquiera no original.
    assert app.orden_opciones(item) != [0, 1, 2, 3]
    app.st.session_state.clear()


def test_reescribir_letras_opcion():
    perm = [2, 0, 3, 1]  # A original -> B mostrada, B -> D, C -> A, D -> C
    txt = "La opción A es falsa; la correcta es la C. B) tampoco: la D es correcta no, es la opción D."
    out = app.reescribir_letras_opcion(txt, perm)
    assert "opción B es falsa" in out, out
    assert "la correcta es la A" in out, out
    assert out.startswith("La opción B") and " D) tampoco" in out, out
    assert "opción C" in out, out
    # Sin citas de opción, intacto (artículos y siglas no se tocan).
    assert app.reescribir_letras_opcion("El art. 49 y la Ley A no cambian.", perm) == \
        "El art. 49 y la Ley A no cambian."
    assert app.reescribir_letras_opcion("", perm) == ""
    assert app.reescribir_letras_opcion("opción A", [0, 1, 2, 3]) == "opción A"


if __name__ == "__main__":
    for nombre, fn in sorted(globals().items()):
        if nombre.startswith("test_"):
            fn(); print("OK", nombre)
    print("Todas las pruebas pasan.")


def test_simulacro_correccion_penalizacion_y_registro():
    # Simulacro (Joe, 2026-12-27): error -1/3, blanco no penaliza en nota
    # pero se registra «otra_vez» para que la telemetría vea la laguna.
    registrados = []
    original = app.actualizar_srs
    app.actualizar_srs = lambda k, r, espejos=(): registrados.append((k, r))
    try:
        items = [{"item_key": f"test:tema-1:p{i}", "correcta": 0,
                  "opciones": ["a", "b", "c", "d"], "espejos": ()} for i in range(4)]
        app.st.session_state.clear()
        app.st.session_state.update({
            "items": items, "index": 0, "modo": "simulacro",
            "sim_respuestas": {0: 0, 1: 1, 2: None},  # acierto, fallo, blanco, sin tocar
            "sim_perms": [[0, 1, 2, 3]] * 4,
            "sim_inicio": app.time.time() - 120, "sim_duracion": 3600,
            "sim_deadline": app.time.time() + 3480, "sim_registrado": False,
        })
        app._sim_terminar()
        r = app.st.session_state["sim_resultado"]
        assert (r["aciertos"], r["fallos"], r["blancos"], r["total"]) == (1, 1, 2, 4)
        assert abs(r["neta"] - (1 - 1 / 3)) < 1e-9
        assert abs(r["sobre50"] - (1 - 1 / 3) / 4 * 50) < 1e-9
        assert [x[1] for x in registrados] == ["bien", "otra_vez", "otra_vez", "otra_vez"]
        assert app.st.session_state["modo"] == "simulacro_resumen"
        # Doble terminar no duplica el registro.
        app._sim_terminar()
        assert len(registrados) == 4
    finally:
        app.actualizar_srs = original
        app.st.session_state.clear()


def test_simulacro_formato_reloj():
    assert app._fmt_mmss(3600) == "60:00"
    assert app._fmt_mmss(61) == "01:01"
    assert app._fmt_mmss(-5) == "00:00"
    assert "simulacro" in app.TIPOS_PRACTICA


def test_stats_globales_conteos_como_texto_o_nulo():
    # Regresión 2027-01-01: Turso devolvió conteos como texto/nulo y
    # stats_globales reventó con TypeError en repasos + nuevos_hoy.
    original_consulta = app.consulta
    original_contar = app.contar_nuevos_hoy
    def consulta_falsa(sql, params=()):
        if "COUNT(*) AS n" in sql:
            return [app._Fila(n="10", dom="1", prog="2", porap="3", nuevo="4",
                              repasos="2", ac="5", fa=None)]
        if "MIN(fecha)" in sql:
            return [["3"]]
        if "SUM(respuesta" in sql:
            return [app._Fila(ok="8", ko="2")]
        if "DISTINCT fecha" in sql:
            return []
        return [["7"]]
    app.consulta = consulta_falsa
    app.contar_nuevos_hoy = lambda: "3"
    try:
        s = app.stats_globales()
        assert s["repasos"] == 2 and s["nuevos_hoy"] == 3 and s["hoy"] == 5
        assert s["fa"] == 0 and s["precision"] == 80.0
    finally:
        app.consulta = original_consulta
        app.contar_nuevos_hoy = original_contar


def test_consulta_fila_de_version_anterior():
    # Regresión 2027-01-01: tras redesplegar, get_conn cacheado devuelve filas
    # _Fila de la versión anterior; consulta debe copiarlas por items(), no
    # iterarlas (tuple(dict) da las claves y la fila quedaba {'n': 'n'}).
    class FilaVieja(dict):
        def __getitem__(self, clave):
            if isinstance(clave, int):
                return list(self.values())[clave]
            return super().__getitem__(clave)
    class CursorFalso:
        def fetchall(self):
            return [FilaVieja(n=724, repasos=0)]
    class ConnFalsa:
        def execute(self, sql, params=()):
            return CursorFalso()
    original = app.get_conn
    app.get_conn = lambda: ConnFalsa()
    try:
        filas = app.consulta("SELECT ...")
        assert filas[0]["n"] == 724 and filas[0][0] == 724
        assert filas[0]["repasos"] == 0
    finally:
        app.get_conn = original


def test_selector_examenes_oficiales():
    # Selector de Ajustes (Joe, 2027-01-01): apagado por defecto.
    app.st.session_state.clear()
    assert app.examenes_activos() is False
    assert "examen" not in app.tipos_practica()
    assert "supuesto" not in app.tipos_practica()
    assert app.filtro_origen("examen") == " AND 1 = 0"
    assert "pv.origen IN" in app.filtro_origen()
    app.st.session_state["examenes_oficiales"] = True
    assert app.examenes_activos() is True
    assert app.tipos_practica()["examen"] == "Exámenes oficiales"
    assert app.tipos_practica()["supuesto"] == "Supuestos prácticos"
    assert "NOT IN" in app.filtro_origen("examen")
    assert app.filtro_origen() == ""
    app.st.session_state.clear()


def test_formatear_explicacion_tarjeta_fallo():
    # Joe, 2027-01-01: «Les falta formato». Opciones en su línea, correcta
    # resaltada y trampa aparte, ordenadas A-D aunque la correcta vaya primero.
    html = app._formatear_explicacion(
        "B) es correcta: se acuerda por el Consejo de Ministros. "
        "A) invierte quién acuerda y quién propone. "
        "C) sustituye el Real Decreto por una ley ordinaria. "
        "D) sustituye el Consejo de Ministros por el Consejo de Estado. "
        "Trampa principal: Acordar no es proponer.")
    assert html.count('<li class="opcion') == 4
    assert '<li class="opcion correcta"><b class="letra">B</b>' in html
    assert html.index('letra">A') < html.index('letra">B') < html.index('letra">D')
    assert '<div class="trampa"><b>Trampa principal:</b> Acordar no es proponer.</div>' in html
    assert app._formatear_explicacion("Sin opciones, solo texto.") == \
        '<p style="margin:8px 0">Sin opciones, solo texto.</p>'
    assert "&lt;script&gt;" in app._formatear_explicacion("A) <script> B) vale")


def test_formatear_explicacion_prosa_y_simulacro():
    # Joe, 2027-01-01: «No todo se ve bien». Opciones citadas en prosa no se
    # parten (salían filas «A · y» duplicadas) y la trampa del formato
    # simulacro no se repite dos veces.
    html = app._formatear_explicacion(
        "D) reúne los tres rasgos. A) y C) atribuyen el estándar a WHATWG, "
        "y A) y B) le asignan una representación visual que no tiene. "
        "Trampa principal: Atribuir representación visual a la semántica.")
    assert "expl-opciones" not in html
    assert '<div class="trampa">' in html
    html = app._formatear_explicacion(
        "La A es correcta: /27 deja 5 bits. Las opciones B, C y D caen en "
        "la trampa: bloques de 32. Trampa: bloques de 32.")
    assert html.count("bloques de 32") == 1
    assert '<div class="trampa"><b>Trampa principal:</b> bloques de 32.</div>' in html
    html = app._formatear_explicacion(
        "B) es correcta: son secretas. La A les atribuye lo reservado. "
        "La C otra cosa. La D elimina el secreto.")
    assert html.count('<li class="opcion') == 4
    assert '<li class="opcion correcta"><b class="letra">B</b>' in html
    assert "{}" not in app._formatear_explicacion("{}")


def test_formatear_explicacion_opciones_agrupadas():
    # Joe, 2027-01-01: «NO todas». «A) y D) describen…, y B) acierta…» es
    # prosa agrupada: párrafo, no filas «A · y».
    html = app._formatear_explicacion(
        "C) une parte de un elemento con selector::pseudoelemento. "
        "A) y D) describen pseudo-clases de estado, y B) acierta el "
        "concepto pero usa un solo dos puntos. "
        "Trampa principal: Confundir :: parte con : estado.")
    assert "expl-opciones" not in html
    assert "A) y D) describen pseudo-clases de estado" in html
    assert '<div class="trampa">' in html
