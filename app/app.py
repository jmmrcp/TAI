#!/usr/bin/env python3
"""
TAI Oposición (Streamlit): repaso espaciado, prácticas y simulacros sobre oposicion.db.

Arranque:
    streamlit run app/app.py

Requiere Streamlit reciente (popover con `key`, `st.container(key=...)`).
Base de datos: Turso (st.secrets["turso"] o TURSO_DATABASE_URL/TURSO_AUTH_TOKEN) o, si no hay,
SQLite local en oposicion.db (o la ruta de OPOSICION_DB).
"""
import html
import json
import os
import random
import re
import sqlite3
import time
import unicodedata
from datetime import date, datetime, timedelta
from pathlib import Path

import streamlit as st

# ============================================================
# CONFIGURACIÓN
# ============================================================

# Resuelve la ruta basándose en la ubicación del propio script
BASE_DIR = Path(__file__).resolve().parent
if BASE_DIR.name == "app":
    BASE_DIR = BASE_DIR.parent  # Sube un nivel si el script está en la subcarpeta /app
DB_PATH = Path(os.environ.get("OPOSICION_DB", BASE_DIR / "oposicion.db"))

# Constantes SRS (variante SM-2; revisión técnica 2026-12-23, variante de Joe 2026-12-24)
# El intervalo crece con el ease del ítem, no con un factor fijo: «bien» multiplica
# por el ease y «fácil» por el ease con bonificación. «Difícil» mantiene el intervalo
# (ni alarga ni acorta). Sin tope de intervalo: por encima del último escalón humano
# el intervalo sigue creciendo con el ease. Los dominados reaparecen al vencer.
INTERVALOS_HUMANOS = [1, 2, 3, 5, 7, 10, 14, 21, 30, 45, 60, 90, 120, 180, 270, 365, 540, 730]
DELTA_EASE = {"otra_vez": -0.20, "dificil": -0.15, "bien": 0.00, "facil": +0.15}
BONUS_FACIL = 1.3
EASE_MIN = 1.3
EASE_MAX = 3.0

PAGINAS = ["Hoy", "Practicar", "Temario", "Puntos débiles", "Progreso"]
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]

st.set_page_config(
    page_title="TAI Oposición",
    page_icon="✏️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ============================================================
# TEMA (CLARO / OSCURO)
#   claro  = papel de cuaderno con subrayador amarillo
#   oscuro = pizarra verde con tiza y el mismo subrayador
# ============================================================

PALETAS = {
    "claro": {
        "bg": "#F1F3EF", "surface": "#FFFFFF", "surface2": "#E6EAE5",
        "text": "#14201B", "muted": "#58675F", "border": "#CDD5CF",
        "mark": "#FFD43B", "mark_soft": "#FFF0AD", "on_mark": "#14201B",
        "ok": "#1E8E4E", "ok_bg": "#DDF3E6", "ok_text": "#146B3A",
        "bad": "#C93A2E", "bad_bg": "#FBE3E0", "bad_text": "#A12A20",
        "warn": "#B26A00", "warn_bg": "#FFEACB", "warn_text": "#7A4D00",
        "margen": "#CDD5CF",
        "scheme": "light",
    },
    "oscuro": {
        "bg": "#14211C", "surface": "#1C2D26", "surface2": "#263A31",
        "text": "#EBF1ED", "muted": "#9FB3A9", "border": "#34493F",
        "mark": "#FFD43B", "mark_soft": "#4A4519", "on_mark": "#14201B",
        "ok": "#62D48D", "ok_bg": "#1A3A28", "ok_text": "#7FE0A3",
        "bad": "#FF8F80", "bad_bg": "#432220", "bad_text": "#FF9F92",
        "warn": "#FFC45C", "warn_bg": "#43361A", "warn_text": "#FFC45C",
        "margen": "#34493F",
        "scheme": "dark",
    },
}

CSS_BASE = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,500..900&family=Atkinson+Hyperlegible:ital,wght@0,400;0,700;1,400&display=swap');

:root { --display: "Archivo", "Arial Narrow", system-ui, sans-serif;
        --cuerpo: "Atkinson Hyperlegible", "Segoe UI", system-ui, -apple-system, sans-serif; }

/* ---------- Base ---------- */
html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
    background: var(--bg) !important; color: var(--text); color-scheme: var(--scheme);
}
.stApp, .stApp p, .stApp label, .stApp li, .stApp button, .stApp input, .stApp textarea, .stApp td, .stApp th {
    font-family: var(--cuerpo);
}
[data-testid="stHeader"], [data-testid="stDecoration"], [data-testid="stAppDeployButton"],
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], footer { display: none !important; }
[data-testid="stElementContainer"]:has(> [data-testid="stMarkdown"] style),
[data-testid="stElementContainer"]:has(> [data-testid="stHtml"] style) { display: none; }
.block-container { padding-top: 1.1rem; padding-bottom: 5rem; max-width: 1120px; }
.stApp p, .stApp li, .stMarkdown { color: var(--text); }
[data-testid="stCaptionContainer"], .stApp small { color: var(--muted) !important; }
hr { border-color: var(--border) !important; opacity: 1 !important; }
.stApp h1, .stApp h2, .stApp h3, .stApp h4 { font-family: var(--display); color: var(--text) !important;
    font-stretch: 112%; font-variation-settings: "wdth" 112; letter-spacing: -.01em; }
h3 { font-size: 1.25rem !important; font-weight: 800 !important; margin: 1.6rem 0 .5rem 0 !important; padding: 0 !important; }
:focus-visible { outline: 3px solid var(--mark) !important; outline-offset: 2px; }
@media (prefers-reduced-motion: reduce) { * { transition: none !important; animation: none !important; } }

/* ---------- Barra superior ---------- */
.st-key-topbar { border-bottom: 2px solid var(--text); padding-bottom: .55rem; margin-bottom: 1.8rem; }
.marca { font-family: var(--display); font-weight: 900; font-stretch: 125%; font-variation-settings: "wdth" 125;
    font-size: 1.35rem; line-height: 1; letter-spacing: -.01em; white-space: nowrap; }
.marca b { background: var(--mark); color: var(--on_mark); padding: .12em .32em .1em; border-radius: 3px; margin-right: .3em; }
.marca span { font-weight: 600; font-stretch: 100%; font-variation-settings: "wdth" 100; }
.sesion-titulo { font-weight: 700; color: var(--muted); }

/* radios sin círculo: navegación, segmentos y menú */
[class*="st-key-nav"] label[data-testid="stRadioOption"] > div > div:first-child,
[class*="st-key-pill_"] label[data-testid="stRadioOption"] > div > div:first-child,
[class*="st-key-tipo"] label[data-testid="stRadioOption"] > div > div:first-child,
[class*="st-key-nav"] [data-baseweb="radio"] > div:first-child,
[class*="st-key-pill_"] [data-baseweb="radio"] > div:first-child,
[class*="st-key-tipo"] [data-baseweb="radio"] > div:first-child { display: none; }

[class*="st-key-nav"] div[role="radiogroup"] { gap: .1rem; flex-wrap: wrap; }
[class*="st-key-nav"] label { padding: .35rem .8rem; border-radius: 4px; cursor: pointer; }
[class*="st-key-nav"] label p { font-weight: 700; font-size: 1rem; color: var(--muted) !important; }
[class*="st-key-nav"] label:hover p { color: var(--text) !important; }
[class*="st-key-nav"] label:has(input:checked) { background: linear-gradient(transparent 58%, var(--mark) 58%, var(--mark) 92%, transparent 92%); }
[class*="st-key-nav"] label:has(input:checked) p { color: var(--text) !important; }

/* segmentos (tamaño, procedencia, dificultad, orden) */
[class*="st-key-pill_"] div[role="radiogroup"] { gap: 0; flex-wrap: wrap; }
[class*="st-key-pill_"] label { padding: .4rem 1rem; border: 1.5px solid var(--text); margin-left: -1.5px; cursor: pointer;
    background: var(--surface); }
[class*="st-key-pill_"] label:first-of-type { border-radius: 6px 0 0 6px; margin-left: 0; }
[class*="st-key-pill_"] label:last-of-type { border-radius: 0 6px 6px 0; }
[class*="st-key-pill_"] label:hover { background: var(--mark_soft); }
[class*="st-key-pill_"] label:has(input:checked) { background: var(--mark); }
[class*="st-key-pill_"] label p { font-weight: 700; color: var(--text) !important; }
[class*="st-key-pill_"] label:has(input:checked) p { color: var(--on_mark) !important; }

/* menú de tipos de práctica */
[class*="st-key-tipo"] div[role="radiogroup"] { gap: 0; width: 100%; flex-direction: column; align-items: stretch; }
[class*="st-key-tipo"] label[data-testid="stRadioOption"] { display: flex; width: 100%; box-sizing: border-box; padding: .72rem 1rem; cursor: pointer;
    border-left: 5px solid transparent; border-bottom: 1px solid var(--border); border-radius: 0; }
[class*="st-key-tipo"] label p { font-weight: 700; font-size: 1.02rem; }
[class*="st-key-tipo"] label[data-testid="stRadioOption"]:hover { background: var(--surface2); }
[class*="st-key-tipo"] label[data-testid="stRadioOption"]:has(input:checked) { background: var(--surface); border-left-color: var(--mark); }

/* ---------- Titulares y paneles ---------- */
.titular { font-family: var(--display); font-weight: 800; font-stretch: 118%; font-variation-settings: "wdth" 118;
    font-size: clamp(1.9rem, 4.6vw, 3.1rem); line-height: 1.04; letter-spacing: -.02em; margin: 0 0 .5rem 0; text-wrap: balance; }
.titular.menor { font-size: clamp(1.6rem, 3.4vw, 2.3rem); }
.fecha { color: var(--muted); font-weight: 700; margin: 0 0 .5rem 0; }
.fecha::first-letter { text-transform: uppercase; }
.lead { color: var(--muted); font-size: 1.08rem; margin: 0 0 1.4rem 0; max-width: 46ch; }

[class*="st-key-panel_"] { background: var(--surface); border: 1px solid var(--border); border-radius: 8px;
    padding: 1.3rem 1.4rem; margin-bottom: 1.1rem; }
[class*="st-key-panel_"] > div { gap: .7rem; }
.sub { font-family: var(--display); font-weight: 800; font-stretch: 112%; font-variation-settings: "wdth" 112;
    font-size: 1.05rem; margin: 0 0 .1rem 0; }
.nota { color: var(--muted); font-size: .92rem; }

.cifras { display: flex; flex-wrap: wrap; margin: .4rem 0 1.4rem 0; }
.cifras > div { padding: 0 1.6rem 0 0; margin-right: 1.6rem; border-right: 1.5px solid var(--border); }
.cifras > div:last-child { border-right: 0; }
.cifras b { display: block; font-family: var(--display); font-size: 1.9rem; font-weight: 800; line-height: 1.1;
    font-stretch: 112%; font-variation-settings: "wdth" 112; font-variant-numeric: tabular-nums; }
.cifras span { color: var(--muted); font-size: .9rem; }

.tag { display: inline-block; font-size: .82rem; font-weight: 700; padding: .12rem .55rem; border: 1.5px solid var(--border);
    border-radius: 4px; color: var(--muted); margin: 0 .35rem .45rem 0; }
.tag.fuerte { background: var(--mark); border-color: var(--mark); color: var(--on_mark); }
.tag.aviso { background: var(--warn_bg); border-color: var(--warn_bg); color: var(--warn); }
.chips { display: flex; flex-wrap: wrap; gap: .3rem .9rem; margin: .3rem 0 .6rem 0; color: var(--muted); font-size: .9rem; }
.chips .aviso { color: var(--warn); font-weight: 700; }

/* ---------- Hoja de examen ---------- */
.hoja { position: relative; background: var(--surface); border: 1.5px solid var(--text); border-radius: 10px;
    padding: 1.5rem 1.7rem 1.5rem 3.2rem; margin-bottom: 1rem;
    background-image: linear-gradient(90deg, transparent 2.2rem, var(--margen) 2.2rem, var(--margen) calc(2.2rem + 2px), transparent calc(2.2rem + 2px));
    box-shadow: 4px 4px 0 var(--text); }
.hoja .q { font-size: 1.28rem; font-weight: 700; line-height: 1.5; }
.hoja .hint { color: var(--muted); margin-top: .5rem; }
.hoja .back { font-size: 1.12rem; line-height: 1.6; }
.hoja .divider { height: 0; border-top: 2px dashed var(--border); margin: 1.1rem 0; }
.hoja .ref { color: var(--muted); font-size: .9rem; margin-top: .6rem; }
.blank { display: inline-block; min-width: 2.2rem; text-align: center; font-weight: 800; color: var(--on_mark);
    background: var(--mark); border-radius: 3px; padding: 0 .5rem; margin: 0 .15rem; }
.fill { display: inline-block; font-weight: 700; padding: 0 .45rem; border-radius: 3px; margin: 0 .1rem; }
.fill.ok { background: var(--ok_bg); color: var(--ok_text); }
.fill.bad { background: var(--bad_bg); color: var(--bad_text); }
.fill s { opacity: .7; font-weight: 400; margin-right: .3rem; }

/* texto del supuesto */
.enunciado { background: var(--mark_soft); border-radius: 8px; padding: 1rem 1.2rem; line-height: 1.6; max-height: 70vh; overflow: auto; }
.enunciado-t { font-family: var(--display); font-weight: 800; margin: 0 0 .4rem 0; }

/* ---------- Opciones ---------- */
.opt { display: flex; gap: .85rem; align-items: flex-start; padding: .75rem 1rem; margin-bottom: .5rem;
    border: 1.5px solid var(--border); border-radius: 8px; background: var(--surface); line-height: 1.45; }
.opt .letter { flex: 0 0 auto; width: 2.1rem; height: 1.5rem; border-radius: 999px; border: 1.5px solid var(--muted);
    display: flex; align-items: center; justify-content: center; font-weight: 800; font-size: .88rem; color: var(--muted); margin-top: .05rem; }
.opt.ok { border-color: var(--ok); background: var(--ok_bg); }
.opt.ok .letter { background: var(--ok); border-color: var(--ok); color: var(--bg); }
.opt.bad { border-color: var(--bad); background: var(--bad_bg); }
.opt.bad .letter { background: var(--bad); border-color: var(--bad); color: var(--bg); }
.opt .note { margin-left: auto; font-size: .85rem; font-weight: 700; white-space: nowrap; }
.opt.ok .note { color: var(--ok_text); }
.opt.bad .note { color: var(--bad_text); }
.opt.dim { opacity: .55; }
.veredicto { font-family: var(--display); font-weight: 800; font-size: 1.2rem; margin: 1rem 0 .6rem 0; }
.veredicto small { font-family: var(--cuerpo); font-weight: 400; margin-left: .6rem; }
.veredicto.ok { color: var(--ok_text); }
.veredicto.bad { color: var(--bad_text); }
/* cartel de corrección: ventana superpuesta centrada en pantalla, aunque
   tape la pregunta; se elimina a los 2 segundos (Joe, 2026-12-30) */
.cartel { position: fixed; top: 50%; left: 50%;
    transform: translate(-50%, -50%);
    z-index: 9999; pointer-events: none; text-align: center;
    font-family: var(--display); font-weight: 800; font-size: 2rem;
    padding: 1.4rem 3.6rem; border-radius: 14px; border: 3px solid;
    box-shadow: 6px 6px 0 rgba(0,0,0,.16);
    animation: cartel-salir 2s ease forwards !important; }
/* tonos pastel propios del cartel (Joe, 2026-12-30): fondo claro y texto
   oscuro, legibles igual en claro y en oscuro */
.cartel.ok { background: #DDF2E4; border-color: #A9D9BC; color: #2F6B47; }
.cartel.bad { background: #FBE3E1; border-color: #F0BCB8; color: #8C3B35; }
.cartel.blank { background: #FBF0D9; border-color: #EBD29A; color: #7A5A00; }
@keyframes cartel-salir { 0%, 75% { opacity: 1; } 100% { opacity: 0; visibility: hidden; } }
.expl { border-left: 4px solid var(--mark); padding: .3rem 0 .3rem 1rem; line-height: 1.6; margin: 0 0 1rem 0; }
.expl .ref { color: var(--muted); font-size: .9rem; margin-top: .4rem; }
.repaso { border-left: 4px solid var(--warn, #d4a017); padding: .3rem 0 .3rem 1rem; line-height: 1.5; margin: 0 0 1rem 0; background: color-mix(in srgb, var(--warn, #d4a017) 8%, transparent); border-radius: 0 6px 6px 0; }
.repaso .titulo { font-weight: 700; color: var(--warn_text, #7a5a00); margin-bottom: .2rem; }
.repaso .concepto { font-style: italic; color: var(--muted); font-size: .92rem; margin-top: .3rem; }
.atajos { color: var(--muted); font-size: .85rem; margin-top: 1rem; }
.atajos kbd { background: var(--surface); border: 1.5px solid var(--border); border-bottom-width: 3px; border-radius: 4px;
    padding: 0 .4rem; font-family: var(--cuerpo); font-size: .82rem; }

/* ---------- Sesión: tira de marcas ---------- */
.tira { display: flex; gap: 2px; align-items: center; overflow: hidden; }
.tira i { flex: 1 1 0; height: 12px; min-width: 0; border-radius: 2px; background: var(--surface); border: 1px solid var(--border); }
.tira i.resp { background: var(--mark); border-color: var(--mark); }
.tira i.blanco { background: var(--surface2); }
.tira i.ok { background: var(--ok); }
.tira i.bad { background: var(--bad); }
.tira i.ahora { background: var(--mark); box-shadow: 0 0 0 2px var(--text); }
.cuenta { font-variant-numeric: tabular-nums; color: var(--muted); font-weight: 700; white-space: nowrap; }
.cuenta b { color: var(--text); }

/* ---------- Barras y mapa ---------- */
.sbar { display: flex; height: 12px; border-radius: 3px; overflow: hidden; background: var(--surface2); gap: 2px; }
.sbar span { display: block; height: 100%; }
.sbar.fina { height: 6px; }
.legend { display: flex; flex-wrap: wrap; gap: .3rem 1.2rem; margin-top: .7rem; font-size: .9rem; color: var(--muted); }
.legend i { display: inline-block; width: .8rem; height: .8rem; border-radius: 2px; margin-right: .4rem; vertical-align: -1px; }
.mapa { display: grid; grid-template-columns: repeat(7, 1fr); gap: 5px; }
.mapa i { aspect-ratio: 1; border-radius: 4px; display: flex; align-items: center; justify-content: center;
    font-style: normal; font-size: .78rem; font-weight: 700; color: var(--muted); }
.mapa i.hoy { outline: 2px solid var(--text); outline-offset: 1px; }
.mapa i.n { color: var(--on_mark); }

/* ---------- Listas (bloques, temas, fallos) ---------- */
.fila-bloque { display: grid; grid-template-columns: minmax(10rem, 17rem) 1fr 5rem; gap: 1rem; align-items: center;
    padding: .65rem 0; border-bottom: 1px solid var(--border); }
.fila-bloque .t { font-weight: 700; }
.fila-bloque .m { color: var(--muted); font-size: .88rem; }
.fila-bloque .p { text-align: right; font-weight: 800; font-family: var(--display); font-variant-numeric: tabular-nums; }
@media (max-width: 640px) { .fila-bloque { grid-template-columns: 1fr 3.5rem; } .fila-bloque .barra { grid-column: 1 / -1; order: 3; } }
.bloque { display: flex; align-items: baseline; gap: .8rem; margin: 2rem 0 .2rem 0; }
.bloque .n { font-family: var(--display); font-weight: 900; font-size: 1.6rem; background: var(--mark); color: var(--on_mark);
    padding: 0 .5rem; border-radius: 3px; }
.bloque .t { font-family: var(--display); font-weight: 800; font-stretch: 112%; font-variation-settings: "wdth" 112; font-size: 1.2rem; }
.tema { padding: .7rem 0 .8rem 0; border-bottom: 1px solid var(--border); }
.tema.vacio { opacity: .6; }
.tema .t { font-weight: 700; line-height: 1.35; }
.tema .t b { font-family: var(--display); font-weight: 900; margin-right: .5rem; }
.tema .m { color: var(--muted); font-size: .9rem; margin: .15rem 0 .45rem 0; }
.peso { height: 4px; background: var(--surface2); border-radius: 2px; margin: .1rem 0 .5rem 0; max-width: 14rem; }
.peso > div { height: 100%; background: var(--text); border-radius: 2px; }
.fallo { padding: .7rem 0; border-bottom: 1px solid var(--border); }
/* Tarjeta de fallo (Puntos débiles): fondo mezclado sobre la superficie del
   tema, para que en oscuro no quede texto claro sobre fondo claro
   (Joe, 2027-01-01: «El tema oscuro no está bien»). */
.tarjeta-fallo { border-left: 5px solid var(--borde-fallo, var(--border));
    background: color-mix(in srgb, var(--borde-fallo, var(--border)) 14%, var(--surface));
    color: var(--text); padding: 14px 16px; border-radius: 0 8px 8px 0; margin-bottom: 14px; }
.tarjeta-fallo p, .tarjeta-fallo div { color: var(--text); }
.tarjeta-fallo .meta { font-size: .85rem; color: var(--muted); }
.tarjeta-fallo .pregunta { margin: 10px 0 4px 0; line-height: 1.55; }
.tarjeta-fallo .pregunta b { font-family: var(--display); }
.expl-opciones { list-style: none; margin: 8px 0 0 0; padding: 0; }
.expl-opciones li { color: var(--text); display: flex; gap: .7rem; align-items: flex-start;
    padding: .45rem .6rem; border-radius: 6px; line-height: 1.55; }
.expl-opciones li + li { margin-top: 2px; }
.expl-opciones .letra { flex: 0 0 auto; width: 1.7rem; height: 1.7rem; margin-top: .05rem;
    border: 1.5px solid var(--muted); border-radius: 999px; display: flex; align-items: center;
    justify-content: center; font-weight: 800; font-size: .85rem; color: var(--muted); }
.expl-opciones li.correcta { background: var(--ok_bg); }
.expl-opciones li.correcta .letra { background: var(--ok); border-color: var(--ok); color: var(--bg); }
.expl-opciones li.correcta span { color: var(--text); }
.trampa { color: var(--text); margin-top: 10px; padding: .55rem .8rem; border-left: 4px solid var(--mark);
    background: color-mix(in srgb, var(--mark) 14%, var(--surface)); border-radius: 0 6px 6px 0; line-height: 1.55; }
.fallo .t { font-weight: 700; }
.fallo .m { color: var(--muted); font-size: .9rem; margin-top: .2rem; }
.fallo .m b { color: var(--ok_text); }
.grande { font-family: var(--display); font-weight: 900; font-stretch: 125%; font-variation-settings: "wdth" 125;
    font-size: clamp(4rem, 12vw, 7rem); line-height: .95; letter-spacing: -.03em; }
.grande small { font-size: 1.6rem; }

/* ---------- Tablas (cuadros) ---------- */
.tabla-wrap { overflow-x: auto; }
table.tabla { width: 100%; border-collapse: collapse; font-size: .96rem; }
table.tabla th { text-align: left; font-weight: 800; padding: .55rem .8rem; border-bottom: 2px solid var(--text); white-space: nowrap; }
table.tabla td { padding: .55rem .8rem; border-bottom: 1px solid var(--border); vertical-align: top; }
table.tabla tr:nth-child(even) td { background: color-mix(in srgb, var(--surface2) 45%, transparent); }
table.tabla td.f { color: var(--muted); font-size: .84rem; white-space: nowrap; }

/* ---------- Botones ---------- */
.stButton > button, [data-testid="stFormSubmitButton"] > button, [data-testid="stPopover"] > button {
    border-radius: 6px; border: 1.5px solid var(--text); background: var(--surface); color: var(--text);
    padding: .55rem 1.1rem; font-weight: 700; transition: background .12s; box-shadow: none; min-height: 2.6rem; }
.stButton > button:hover, [data-testid="stFormSubmitButton"] > button:hover, [data-testid="stPopover"] > button:hover {
    background: var(--mark_soft); border-color: var(--text); color: var(--text); }
.stButton > button p, [data-testid="stFormSubmitButton"] > button p, [data-testid="stPopover"] > button p { color: inherit !important; font-weight: 700; }
.stButton > button[kind="primary"], [data-testid="stFormSubmitButton"] > button[kind="primaryFormSubmit"] {
    background: var(--mark); color: var(--on_mark); border-color: var(--text); box-shadow: 0 3px 0 var(--text); }
.stButton > button[kind="primary"]:hover, [data-testid="stFormSubmitButton"] > button[kind="primaryFormSubmit"]:hover {
    background: var(--mark); filter: brightness(1.05); }
.stButton > button[kind="primary"]:active { transform: translateY(3px); box-shadow: none; }
.stButton > button:disabled { opacity: .45; }
/* Botón de continuar grande y fijo abajo (opción botón, sin depender de Intro) */
[class*="st-key-sig"] { position: sticky; bottom: .8rem; z-index: 50; }
[class*="st-key-sig"] > button { min-height: 4.2rem; font-size: 1.25rem; border-width: 2.5px;
    box-shadow: 0 6px 18px rgba(0,0,0,.28); }
[class*="st-key-sig"] > button p { font-size: 1.25rem; }
[class*="st-key-opt_"] button { justify-content: flex-start; text-align: left; padding: .75rem 1rem; border-color: var(--border);
    border-width: 1.5px; min-height: 3rem; }
[class*="st-key-opt_"] button:hover { border-color: var(--text); }
[class*="st-key-opt_"] button > div, [class*="st-key-opt_"] button span { justify-content: flex-start !important; width: 100%; text-align: left; }
[class*="st-key-opt_"] button [data-testid="stMarkdownContainer"], [class*="st-key-opt_"] button p {
    display: block !important; white-space: normal !important; overflow: visible !important; text-overflow: clip !important;
    -webkit-line-clamp: unset !important; -webkit-box-orient: initial !important; width: 100%; }
[class*="st-key-opt_"] button p { text-align: left; font-weight: 400; font-size: 1.03rem; line-height: 1.45;
    padding-left: 3.1rem; text-indent: -3.1rem; }
[class*="st-key-opt_"] button p::first-letter { font-weight: 800; font-size: .9rem; border: 1.5px solid var(--muted); border-radius: 999px;
    padding: .05rem .7rem; margin-right: .5rem; color: var(--muted); }
[class*="st-key-opt_"] button:hover p::first-letter { background: var(--mark); border-color: var(--text); color: var(--on_mark); }
[class*="elegida"] button { border-color: var(--text) !important; background: var(--mark_soft) !important; box-shadow: inset 0 0 0 1.5px var(--mark); }
[class*="elegida"] button p::first-letter { background: var(--mark); border-color: var(--text); color: var(--on_mark); }
.reloj-sim { border: 1.5px solid var(--text); border-radius: 8px; background: var(--surface);
    text-align: center; font-size: 1.2rem; font-weight: 800; font-variant-numeric: tabular-nums;
    height: 2.7rem; margin: 0; padding: 0; display: flex; align-items: center; justify-content: center;
    box-sizing: border-box; width: 100%; }
/* Salir sin terminar: mismo ancho y altura que el reloj, en rojo (Joe, 2026-12-27) */
[class*="st-key-sim_fin"] button { background: var(--ok_bg) !important; border: 2px solid var(--ok) !important;
    color: var(--ok_text) !important; font-weight: 800; }
[class*="st-key-sim_salir"] button { height: 2.7rem; min-height: 2.7rem; margin: 0; padding: 0; width: 100%; box-sizing: border-box; }
[class*="st-key-sim_salir"] button:hover { border-color: var(--bad) !important;
    color: var(--bad_text) !important; background: var(--bad_bg) !important; }
[class*="st-key-salir"] button { border-color: transparent; background: transparent; color: var(--muted); text-decoration: underline; }
[class*="st-key-go_"] button, [class*="st-key-sig_"] button, [class*="st-key-sigc_"] button, [class*="st-key-rev_"] button { min-height: 3.1rem; font-size: 1.05rem; }

/* ---------- Inputs ---------- */
.stTextInput input, [data-baseweb="select"] > div, [data-baseweb="input"], [data-baseweb="base-input"] {
    background: var(--surface) !important; color: var(--text) !important; border-color: var(--text) !important; border-radius: 6px !important; }
.stTextInput input { border: 1.5px solid var(--text) !important; }
[data-baseweb="select"] svg { fill: var(--text); }
[data-baseweb="popover"] *, ul[role="listbox"] { background: var(--surface) !important; color: var(--text) !important; }
[data-testid="stPopoverBody"], [data-testid="stPopoverBody"] > div { background: var(--surface) !important; color: var(--text) !important; }
[data-testid="stPopoverBody"] { border: 1.5px solid var(--text); border-radius: 8px; }
[data-testid="stPopoverBody"] label, [data-testid="stPopoverBody"] p, [data-testid="stPopoverBody"] [data-testid="stWidgetLabel"] * { color: var(--text) !important; }
[data-testid="stPopoverBody"] [data-testid="stCaptionContainer"] * { color: var(--muted) !important; }
/* Botón Ajustes: fondo y texto del tema, también en oscuro */
div[data-testid="stPopover"] > div > button, button[data-testid="stPopoverButton"],
.st-key-ajustes button { background: var(--surface) !important; background-color: var(--surface) !important;
    color: var(--text) !important; border: 1.5px solid var(--text) !important; }
div[data-testid="stPopover"] > div > button:hover, button[data-testid="stPopoverButton"]:hover,
.st-key-ajustes button:hover { background: var(--mark_soft) !important; background-color: var(--mark_soft) !important;
    color: var(--text) !important; }
div[data-testid="stPopover"] button svg, button[data-testid="stPopoverButton"] svg,
.st-key-ajustes button svg { fill: var(--text) !important; color: var(--text) !important; }
div[data-testid="stPopover"] button p, button[data-testid="stPopoverButton"] p,
.st-key-ajustes button p { color: var(--text) !important; }
[data-testid="stNumberInput"] input { color: var(--text) !important; background: var(--surface2) !important; }
::placeholder { color: var(--muted) !important; opacity: 1 !important; }
li[role="option"]:hover, li[aria-selected="true"] { background: var(--mark_soft) !important; }
[data-testid="stSlider"] { filter: hue-rotate(48deg) saturate(1.4); }
[data-testid="stSlider"] [data-testid="stSliderThumbValue"] { color: var(--text) !important; font-weight: 800; }
[data-testid="stForm"] { border: none !important; padding: 0 !important; background: transparent !important; }
[data-testid="stCheckbox"] label p { color: var(--text) !important; }
/* Interruptores (Ajustes): pista y botón con colores del tema; sin esto, la
   regla [data-baseweb="popover"] * les pone el fondo de superficie y en
   oscuro solo se veía un punto blanco sin pista (Joe, 2027-01-01). */
[data-testid="stCheckbox"] label > div:first-of-type {
    background: var(--surface2) !important; border: 1.5px solid var(--muted) !important; }
[data-testid="stCheckbox"] label > div:first-of-type > div {
    background: var(--text) !important; }
[data-testid="stCheckbox"] label:has(input:checked) > div:first-of-type {
    background: var(--mark) !important; border-color: var(--mark) !important; }
[data-testid="stCheckbox"] label:has(input:checked) > div:first-of-type > div {
    background: var(--on_mark) !important; }
[data-testid="stCheckbox"] label > div:first-of-type svg { fill: var(--on_mark) !important; }
[data-testid="stWidgetLabel"] p { font-weight: 700; color: var(--text) !important; }

/* ---------- Pestañas / expanders / alertas ---------- */
[data-baseweb="tab-list"] { gap: .3rem; border-bottom: 2px solid var(--text); }
[data-baseweb="tab"], [data-testid="stTab"] { background: transparent !important; }
[data-baseweb="tab"] p, [data-testid="stTab"] p { color: var(--muted) !important; font-weight: 800; font-size: 1rem; }
[data-baseweb="tab"][aria-selected="true"] p, [data-testid="stTab"][aria-selected="true"] p { color: var(--text) !important; }
[data-baseweb="tab-highlight"], .react-aria-SelectionIndicator { background: var(--mark) !important; height: 5px !important; }
[data-baseweb="tab-border"] { background: transparent !important; }
[data-testid="stExpander"] { background: var(--surface); border: 1px solid var(--border) !important; border-radius: 8px; box-shadow: none; }
[data-testid="stExpander"] summary, [data-testid="stExpander"] summary * { color: var(--text) !important; font-weight: 700; }
[data-testid="stAlert"] { border-radius: 8px; border: 1.5px solid var(--text); background: var(--mark_soft) !important; }
[data-testid="stAlert"] > div { background: transparent !important; }
[data-testid="stAlert"] * { color: var(--text) !important; }
</style>
"""

JS_ATAJOS = """
<script>
(function () {
  try {
    // El componente va en un iframe: los botones viven en el documento padre.
    // Si el sandbox impide acceder a él, se escucha en el propio documento
    // (sin efecto útil, pero sin romper) en vez de fallar en silencio total.
    var w = window, d = document;
    try { if (window.parent && window.parent.document) { w = window.parent; d = w.document; } } catch (err) {}
    if (w.__taiKeys) d.removeEventListener('keydown', w.__taiKeys, true);
    var h = function (e) {
      var ae = d.activeElement;
      var t = (ae && ae.tagName || '').toLowerCase();
      if (e.ctrlKey || e.metaKey || e.altKey || e.repeat) return;
      var enInput = (t === 'input' || t === 'textarea' || t === 'select' || (ae && ae.isContentEditable));
      if (enInput && e.key !== 'Enter') return;
      var btns = Array.prototype.slice.call(d.querySelectorAll('button'));
      var txt = function (b) { return (b.innerText || '').trim(); };
      var k = e.key.toLowerCase(), target = null;
      var opts = btns.filter(function (b) { return /^[A-D]\\s/.test(txt(b)); });
      if (opts.length && /^[a-d1-4]$/.test(k)) {
        var i = isNaN(parseInt(k)) ? k.charCodeAt(0) - 97 : parseInt(k) - 1;
        target = opts[i];
      }
      if (!target && /^[1-4]$/.test(k)) {
        var labels = ['Otra vez', 'Difícil', 'Bien', 'Fácil'];
        target = btns.filter(function (b) { return txt(b).indexOf(labels[parseInt(k) - 1]) >= 0; })[0];
      }
      if (!target && (k === 'enter' || k === ' ')) {
        target = btns.filter(function (b) { var s = txt(b); return s === 'Siguiente' || s.indexOf('Siguiente') === 0 || s.indexOf('Mostrar reverso') >= 0 || s.indexOf('Saltar') >= 0; })[0]
          || d.querySelector('button[kind="primary"]:not([disabled])');
        if (ae && ae.blur) ae.blur();
      }
      if (target && !target.disabled) { e.preventDefault(); target.click(); }
    };
    w.__taiKeys = h;
    d.addEventListener('keydown', h, true);
    var enfocar = function () {
      var b = Array.prototype.slice.call(d.querySelectorAll('button')).filter(function (x) {
        return (x.innerText || '').trim() === 'Siguiente' && !x.disabled; })[0];
      if (b && d.activeElement !== b) b.focus({ preventScroll: true });
    };
    enfocar(); setTimeout(enfocar, 300); setTimeout(enfocar, 900);
  } catch (err) {}
})();
</script>
"""


def inyectar_tema():
    tema = "oscuro" if st.session_state.get("oscuro") else "claro"
    p = PALETAS[tema]
    variables = ":root{" + "".join(f"--{k}:{v};" for k, v in p.items()) + "}"
    st.markdown(CSS_BASE.replace("<style>", "<style>" + variables, 1), unsafe_allow_html=True)


# ============================================================
# HELPERS DE UI
# ============================================================

def esc(texto):
    """Escapa HTML (y el $ de LaTeX) conservando saltos de línea."""
    return html.escape(str(texto if texto is not None else "")).replace("$", "&#36;").replace("\n", "<br>")


def embed_html(codigo, height):
    """Incrusta HTML con JS (st.iframe en Streamlit reciente, components.html en versiones antiguas)."""
    if hasattr(st, "iframe"):
        st.iframe(codigo, height=height)
    else:
        import streamlit.components.v1 as components
        components.html(codigo, height=height)


def panel(key):
    """Contenedor con aspecto de panel (la clave aplica el estilo)."""
    try:
        return st.container(key=f"panel_{key}")
    except TypeError:
        return st.container(border=True)


def num(x, dec=1):
    """Número con coma decimal."""
    return f"{x:.{dec}f}".replace(".", ",")


def barra_estados(dom, prog, porap, nuevo, fina=False):
    total = dom + prog + porap + nuevo
    cls = "sbar fina" if fina else "sbar"
    if total == 0:
        return f'<div class="{cls}"></div>'

    def seg(n, c):
        return f'<span style="width:{n / total * 100:.2f}%;background:var(--{c})"></span>' if n else ""

    return f'<div class="{cls}">{seg(dom, "ok")}{seg(prog, "text")}{seg(porap, "mark")}{seg(nuevo, "border")}</div>'


def leyenda(dom, prog, porap, nuevo):
    def it(c, n, t):
        return f'<span><i style="background:var(--{c})"></i>{n} {t}</span>'

    return ('<div class="legend">' + it("ok", dom, "dominados") + it("text", prog, "en progreso")
            + it("mark", porap, "por aprender") + it("border", nuevo, "sin empezar") + "</div>")


def texto_intervalo(n):
    if n is None:
        return ""
    if n <= 1:
        return "mañana"
    if n < 30:
        return f"en {n} días"
    meses = round(n / 30)
    return f"en ~{meses} mes" + ("es" if meses != 1 else "")


def fecha_larga(d):
    return f"{DIAS[d.weekday()]}, {d.day} de {MESES[d.month - 1]}"


def plural(n, uno, varios):
    return f"{n} {uno if n == 1 else varios}"


# ============================================================
# BASE DE DATOS
# ============================================================

class _Fila(dict):
    """Fila accesible por nombre y por índice, como sqlite3.Row."""
    def __getitem__(self, clave):
        if isinstance(clave, int):
            return list(self.values())[clave]
        return super().__getitem__(clave)

class _Cursor:
    def __init__(self, filas):
        self._filas = filas
    def fetchall(self):
        return self._filas
    def fetchone(self):
        return self._filas[0] if self._filas else None

class _ConexionTurso:
    """Cliente libSQL por HTTP (pipeline) sin dependencias extra.

    URL y token salen de st.secrets["turso"] o de las variables de entorno
    TURSO_DATABASE_URL y TURSO_AUTH_TOKEN. Nunca van en el repositorio.
    """
    def __init__(self, url, token):
        self.url = url.replace("libsql://", "https://").rstrip("/")
        self.token = token

    def _post(self, peticiones, reintentos=0):
        """POST al pipeline libSQL. Los reintentos solo se usan en lecturas y escrituras idempotentes."""
        import urllib.error
        import urllib.request
        cuerpo = json.dumps({"requests": peticiones + [{"type": "close"}]}).encode()
        for intento in range(reintentos + 1):
            req = urllib.request.Request(self.url + "/v2/pipeline", data=cuerpo, method="POST",
                                         headers={"Authorization": "Bearer " + self.token,
                                                  "Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=60) as resp:
                    resultado = json.loads(resp.read())
                break
            except (ConnectionError, TimeoutError, urllib.error.URLError):
                if intento == reintentos:
                    raise
                time.sleep(1.5 * (intento + 1))
        for r in resultado["results"]:
            if r["type"] == "error":
                raise RuntimeError(r["error"]["message"])
        return resultado["results"]

    def _pipeline(self, sentencias):
        filas = []
        for r in self._post([{"type": "execute", "stmt": s} for s in sentencias], reintentos=3):
            if r["type"] == "ok" and r["response"]["type"] == "execute":
                res = r["response"]["result"]
                cols = [c["name"] for c in res["cols"]]
                filas = [_Fila(zip(cols, [self._valor(c) for c in fila])) for fila in res["rows"]]
        return filas

    @staticmethod
    def _valor(celda):
        """El pipeline libSQL devuelve enteros como texto; se convierten a
        tipos Python como haría sqlite3 (sin esto, la aritmética de
        stats_globales() revienta con TypeError)."""
        tipo = celda.get("type")
        if tipo == "null":
            return None
        if tipo == "integer":
            return int(celda["value"])
        if tipo == "float":
            return float(celda["value"])
        return celda.get("value")

    @staticmethod
    def _arg(v):
        if v is None: return {"type": "null"}
        if isinstance(v, bool): return {"type": "integer", "value": str(int(v))}
        if isinstance(v, int): return {"type": "integer", "value": str(v)}
        if isinstance(v, float): return {"type": "float", "value": v}
        return {"type": "text", "value": str(v)}

    def execute(self, sql, params=()):
        stmt = {"sql": sql, "args": [self._arg(v) for v in params]}
        return _Cursor(self._pipeline([stmt]))

    def ejecutar_lote(self, sentencias):
        """Ejecuta [(sql, params), ...] como batch atómico libSQL: o entran
        todas o no entra ninguna (revisión 2026-12-23). Es la transacción que
        el pipeline sentencia a sentencia no garantizaba."""
        pasos = [{"condition": None,
                  "stmt": {"sql": sql, "args": [self._arg(v) for v in params]}}
                 for sql, params in sentencias]
        # Sin reintentos: si la respuesta se pierde, el batch pudo aplicarse;
        # reintentar duplicaría el historial. El error sube y se comprueba el estado.
        for r in self._post([{"type": "batch", "batch": {"steps": pasos}}]):
            if r["type"] == "ok" and r["response"]["type"] == "batch":
                errores = [e for e in r["response"]["result"]["step_errors"] if e]
                if errores:
                    raise RuntimeError(errores[0]["message"])

    def executescript(self, script):
        sentencias = [(s.strip(), ()) for s in script.split(";") if s.strip()]
        self.ejecutar_lote(sentencias)

    def commit(self):
        pass  # cada execute confirma; los lotes van por ejecutar_lote (atómico)


def ejecutar_lote(conn, sentencias):
    """Aplica [(sql, params), ...] atómicamente en Turso (batch) o en SQLite
    local (transacción explícita con rollback ante error)."""
    if hasattr(conn, "ejecutar_lote"):  # Turso (también si la conexión cacheada es de otra versión)
        conn.ejecutar_lote(sentencias)
        return
    try:
        conn.execute("BEGIN IMMEDIATE")
        for sql, params in sentencias:
            conn.execute(sql, params)
        conn.commit()
    except Exception:
        conn.rollback()
        raise

@st.cache_resource
def get_conn():
    url = token = None
    try:
        url = st.secrets["turso"]["url"]
        token = st.secrets["turso"]["token"]
    except Exception:
        url = os.environ.get("TURSO_DATABASE_URL")
        token = os.environ.get("TURSO_AUTH_TOKEN")
    if url and token:
        return _ConexionTurso(url, token)
    if not DB_PATH.exists():
        # Sin Turso y sin BD local no hay nada que abrir; y nunca se crea una
        # BD vacía en silencio por una ruta equivocada (mode=rw).
        raise FileNotFoundError(
            f"No se encuentra la base de datos local en `{DB_PATH}` "
            "y no hay conexión Turso configurada.")
    c = sqlite3.connect(f"{DB_PATH.resolve().as_uri()}?mode=rw", uri=True, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c


def nombre_bd():
    conn = get_conn()
    es_turso = hasattr(conn, "ejecutar_lote")  # Turso, también si la conexión cacheada es de otra versión
    return "Turso (remota)" if es_turso else DB_PATH.name


def consulta(sql, params=()):
    """Filas como _Fila (dict con acceso por índice) tanto en SQLite como en Turso.

    Ojo al redesplegar: get_conn está cacheado (cache_resource) y puede devolver
    una conexión creada por la versión anterior del módulo, cuyas filas son
    dict de otra clase _Fila. isinstance contra la _Fila actual da False y
    tuple(fila) iteraría las claves, no los valores: la fila quedaría
    {'n': 'n', 'dom': 'dom', ...} y la aritmética reventaba (2027-01-01).
    Por eso toda fila dict se copia por items(), venga de la versión que venga.
    """
    filas = get_conn().execute(sql, params).fetchall()
    return [_Fila(f.items()) if isinstance(f, dict)
            else _Fila(zip(f.keys(), tuple(f))) for f in filas]


def _entero(v):
    """Conteo a int tolerando texto, float y nulo; 0 si no es numérico."""
    try:
        return int(v or 0)
    except (TypeError, ValueError):
        try:
            return int(float(v))
        except (TypeError, ValueError):
            return 0

@st.cache_resource
def asegurar_esquema():
    """Garantiza que las tablas/vistas auxiliares existan (idempotente y una sola vez por proceso).
    Permite que la app funcione aunque la BD no haya pasado por `db.py analizar`.
    """
    c = get_conn()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS examen_stats_tema (
        examen_id TEXT NOT NULL REFERENCES examenes(id),
        tema_id TEXT NOT NULL REFERENCES temas(id),
        n_preguntas INTEGER NOT NULL DEFAULT 0,
        pct_examen REAL NOT NULL DEFAULT 0,
        n_conceptos INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (examen_id, tema_id)
    );
    CREATE TABLE IF NOT EXISTS examen_stats_concepto (
        examen_id TEXT NOT NULL REFERENCES examenes(id),
        concepto_id TEXT NOT NULL REFERENCES conceptos(id),
        n_preguntas INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (examen_id, concepto_id)
    );
    CREATE TABLE IF NOT EXISTS pregunta_reuso (
        pregunta_id TEXT PRIMARY KEY REFERENCES preguntas(id),
        n_examenes INTEGER NOT NULL DEFAULT 0,
        examenes_json TEXT,
        primera_aparicion TEXT,
        ultima_aparicion TEXT,
        opciones_identical INTEGER NOT NULL DEFAULT 0,
        hash_exacto TEXT
    );
    CREATE VIEW IF NOT EXISTS v_tendencia_temas AS
        SELECT t.id AS tema_id, t.numero, t.titulo,
               COUNT(DISTINCT est.examen_id) AS n_examenes,
               ROUND(AVG(est.n_preguntas),2) AS media_preg,
               MIN(est.n_preguntas) AS min_preg,
               MAX(est.n_preguntas) AS max_preg
        FROM temas t
        LEFT JOIN examen_stats_tema est ON est.tema_id = t.id
        GROUP BY t.id;
    CREATE VIEW IF NOT EXISTS v_cobertura_fuentes AS
        SELECT f.tema_id,
               COUNT(DISTINCT f.fuente_id) AS n_fuentes,
               COUNT(*) AS n_fragmentos
        FROM fragmentos f
        WHERE f.tema_id IS NOT NULL
        GROUP BY f.tema_id;
    """)
    c.commit()


def en_lote(sql, ids, extra=()):
    """Ejecuta `sql` (con el marcador {ids}) por trozos para no pasarse del límite de variables."""
    ids, filas = list(ids), []
    for i in range(0, len(ids), 500):
        trozo = ids[i:i + 500]
        filas += consulta(sql.replace("{ids}", ",".join("?" * len(trozo))), list(extra) + trozo)
    return filas


def hoy_iso():
    return date.today().isoformat()


def redondear_intervalo(raw):
    if raw < 1:
        return 1
    for v in INTERVALOS_HUMANOS:
        if v >= raw:
            return v
    # Sin tope (variante de Joe 2026-12-24): pasado el último escalón humano
    # se conserva el valor calculado, redondeado al alza a días enteros.
    return int(raw) if raw == int(raw) else int(raw) + 1


def calcular_estado(intervalo, respuesta):
    if respuesta == "otra_vez":
        return "por-aprender"
    if intervalo < 3:
        return "por-aprender"
    if intervalo < 21:
        return "en-progreso"
    return "dominado"


def calcular_srs(ease, intervalo, respuesta):
    """Motor SRS puro y comprobable, separado en sus piezas (revisión 2026-12-23;
    variante de Joe 2026-12-24):
    evaluación → facilidad (ease) → intervalo → dominio (estado) → programación (due).

    - «otra_vez»: vuelve a 1 día.
    - «dificil»: mantiene el intervalo, ni alarga ni acorta (solo baja el ease).
    - «bien»: intervalo × ease. «facil»: intervalo × ease × BONUS_FACIL.
    - Sin tope de intervalo. El ease interviene en el cálculo, como en SM-2.
    """
    nuevo_ease = max(EASE_MIN, min(EASE_MAX, (ease or 2.5) + DELTA_EASE[respuesta]))
    base = intervalo if intervalo and intervalo > 0 else 1
    if respuesta == "otra_vez":
        nuevo_intervalo = 1
    elif respuesta == "dificil":
        # Variante de Joe 2026-12-24: el intervalo se mantiene tal cual.
        nuevo_intervalo = base
    elif respuesta == "bien":
        nuevo_intervalo = redondear_intervalo(base * nuevo_ease)
    else:  # facil
        nuevo_intervalo = redondear_intervalo(base * nuevo_ease * BONUS_FACIL)
    nuevo_intervalo = max(1, nuevo_intervalo)  # sin tope (variante 2026-12-24)
    return {
        "ease": nuevo_ease,
        "intervalo": nuevo_intervalo,
        "estado": calcular_estado(nuevo_intervalo, respuesta),
        "due": (date.today() + timedelta(days=nuevo_intervalo)).isoformat(),
    }


# Sesión 0 por número de tema (hoja S0-R1-R5): el SRS de una pregunta acertada
# no vence antes del siguiente R de su tema (Joe, 2026-12-26).
S0_POR_TEMA = {1: "2026-12-17", 2: "2026-12-28", 3: "2026-12-30", 4: "2027-01-02",
               10: "2026-12-07", 11: "2026-12-23", 13: "2026-12-21",
               19: "2026-12-10", 21: "2026-12-26", 30: "2026-12-14"}
CADENCIA_R = (2, 5, 12, 28, 60)


def siguiente_r(item_key):
    """Fecha del próximo R del tema del ítem, o None si no consta o ya pasó R5."""
    partes = str(item_key).split(":")
    if len(partes) < 3 or not partes[1].startswith("tema-"):
        return None
    try:
        numero = int(partes[1].split("-")[1])
        s0 = date.fromisoformat(S0_POR_TEMA[numero])
    except (ValueError, KeyError, IndexError):
        return None
    hoy = date.today()
    for dias in CADENCIA_R:
        fecha = s0 + timedelta(days=dias)
        if fecha > hoy:
            return fecha
    return None


def actualizar_srs(item_key, respuesta, espejos=()):
    """Actualiza un ítem del SRS. Devuelve dict con el resultado.

    `espejos`: claves de fichas gemelas (p. ej. `sup:<pregunta>` de una pregunta que también
    tiene su ficha `test:`). Reciben el mismo estado, sin duplicar el historial.
    Ítem, espejos e historial se escriben en un solo lote atómico.
    """
    conn = get_conn()
    row = conn.execute(
        "SELECT ease, intervalo_dias FROM srs_items WHERE item_key = ?", (item_key,)
    ).fetchone()
    if not row:
        return None

    calc = calcular_srs(row["ease"], row["intervalo_dias"], respuesta)
    if respuesta in ("bien", "facil"):
        fecha_r = siguiente_r(item_key)
        if fecha_r and fecha_r.isoformat() > calc["due"]:
            calc["due"] = fecha_r.isoformat()
            calc["intervalo"] = (fecha_r - date.today()).days
            calc["estado"] = calcular_estado(calc["intervalo"], respuesta)
    sentencias = [("""
        UPDATE srs_items SET
            ease = ?, intervalo_dias = ?, estado = ?, due = ?,
            ultima_respuesta = ?,
            veces_fallada = veces_fallada + ?,
            veces_acertada = veces_acertada + ?
        WHERE item_key = ?
    """, (
        calc["ease"], calc["intervalo"], calc["estado"], calc["due"],
        respuesta,
        1 if respuesta in ("otra_vez", "dificil") else 0,
        1 if respuesta in ("bien", "facil") else 0,
        clave,
    )) for clave in (item_key, *espejos)]
    sentencias.append(("""
        INSERT INTO srs_historial (item_key, fecha, respuesta, intervalo)
        VALUES (?, ?, ?, ?)
    """, (item_key, hoy_iso(), respuesta, calc["intervalo"])))
    ejecutar_lote(conn, sentencias)
    return {"intervalo": calc["intervalo"], "estado": calc["estado"]}


# ============================================================
# AJUSTES Y FILTROS DEL SRS
# ============================================================
#
# Formatos de item_key en srs_items:
#   test:<tema>:<pregunta>   card:<tema>:<flashcard>   cloze:<tema>:<flashcard>
#   cuadro:<tema>:<fila>     sup:<pregunta>  (ficha gemela de una pregunta de supuesto; sin tema)
# Las preguntas de supuesto tienen DOS fichas (test: y sup:). Se trabaja con la test: y la sup:
# se mantiene sincronizada, así que las estadísticas ignoran las sup: para no contar doble.

def solo_verificadas():
    return bool(st.session_state.get("solo_verif", True))


# Joe, 2026-12-31: los ítems nuevos del día son los de los test que tocan
# ese día (test preparado con «repaso dd/mm/aaaa» = hoy), incluidos los
# elementos de repaso vencidos. No hay cupo genérico diario.
# Exámenes oficiales según el selector de Ajustes, apagado por defecto:
# apagado, sin repasos ni prácticas de examen.
EXAMENES_OFICIALES_ACTIVOS = False  # valor por defecto del selector de Ajustes (Joe, 2027-01-01)
ORIGEN_ELABORADA = "('ingesta-inicial', 'tai-test')"


def examenes_activos():
    """Selector «Exámenes oficiales» de Ajustes; por defecto, desactivado."""
    return bool(st.session_state.get("examenes_oficiales", EXAMENES_OFICIALES_ACTIVOS))


def filtro_origen(procedencia=None):
    """Condición SQL sobre preguntas.origen. Con los exámenes oficiales desactivados solo hay
    elaboradas; activados, `procedencia` ('examen' | 'elaborada' | None = todas) filtra de verdad."""
    if procedencia == "examen" and not examenes_activos():
        return " AND 1 = 0"
    if procedencia == "examen":
        return f" AND (pv.origen IS NULL OR pv.origen NOT IN {ORIGEN_ELABORADA})"
    if procedencia == "elaborada" or not examenes_activos():
        return f" AND pv.origen IN {ORIGEN_ELABORADA}"
    return ""


def tests_que_tocan_hoy():
    """Tests preparados cuyo repaso toca hoy, por la fecha de su nombre."""
    hoy = date.today().strftime("%d/%m/%Y")
    return [r["id"] for r in consulta(
        "SELECT id, nombre FROM tests_practica WHERE COALESCE(scope, '') <> 'simulacro'")
        if r["nombre"] and r["nombre"].rstrip().endswith(hoy)]


def contar_nuevos_hoy():
    """Cuántos nuevos se sirven hoy (misma regla que claves_nuevos_hoy, sin traer las filas)."""
    total = 0
    for test_id in tests_que_tocan_hoy():
        total += min(40, _entero(consulta(f"""
            SELECT COUNT(*) {SRS_FROM}
            JOIN test_practica_preguntas tp ON tp.pregunta_id = pv.id AND tp.test_id = ?
            WHERE s.estado = 'sin-empezar' {srs_filtro()}""", (test_id,))[0][0]))
    for tema_id in temas_cloze_obligatorio():
        total += _entero(consulta(
            "SELECT COUNT(*) FROM srs_items WHERE tipo = 'cloze' "
            "AND estado = 'sin-empezar' AND tema_id = ?", (tema_id,))[0][0])
    return total


def claves_nuevos_hoy():
    """Sin-empezar de los test que tocan hoy, hasta 40 servidas por test."""
    claves = []
    for test_id in tests_que_tocan_hoy():
        claves += [r[0] for r in consulta(f"""
            SELECT s.item_key {SRS_FROM}
            JOIN test_practica_preguntas tp ON tp.pregunta_id = pv.id AND tp.test_id = ?
            WHERE s.estado = 'sin-empezar' {srs_filtro()}
            ORDER BY RANDOM() LIMIT 40""", (test_id,))]
    for tema_id in temas_cloze_obligatorio():
        claves += [r[0] for r in consulta(
            "SELECT item_key FROM srs_items WHERE tipo = 'cloze' "
            "AND estado = 'sin-empezar' AND tema_id = ? ORDER BY RANDOM()",
            (tema_id,))]
    return claves


PID_SQL = ("CASE s.tipo WHEN 'test' THEN substr(s.item_key, 7 + length(s.tema_id)) "
           "WHEN 'sup' THEN substr(s.item_key, 5) END")
SRS_FROM = f"FROM srs_items s LEFT JOIN preguntas pv ON pv.id = {PID_SQL}"


def temas_cloze_obligatorio():
    """Temas cuyo R4 o R5 ya toca (fecha en el nombre del test preparado):
    desde R4 el cloze es obligatorio en el repaso (Joe, 2027-01-01)."""
    hoy = date.today()
    temas = []
    for r in consulta("SELECT nombre, scope FROM tests_practica "
                      "WHERE COALESCE(scope, '') <> 'simulacro'"):
        m = re.search(r"· R([45]) · repaso (\d{2})/(\d{2})/(\d{4})\s*$", r["nombre"] or "")
        if m and r["scope"]:
            fecha = date(int(m.group(4)), int(m.group(3)), int(m.group(2)))
            if fecha <= hoy:
                temas.append(r["scope"])
    return temas


def srs_filtro():
    # Repaso R: preguntas elaboradas de temas activos. Flashcards quedan
    # para prácticas; el cloze entra obligatorio desde R4. Exámenes
    # oficiales fuera con el selector de Ajustes apagado (por defecto).
    f = (" AND s.tema_id IN (SELECT id FROM temas WHERE activo = 1)"
         " AND ((s.tipo = 'test'" + filtro_origen() + ")")
    temas = temas_cloze_obligatorio()
    if temas:
        lista = ",".join("'" + t.replace("'", "''") + "'" for t in temas)
        f += f" OR (s.tipo = 'cloze' AND s.tema_id IN ({lista}))"
    f += ")"
    if solo_verificadas():
        f += " AND (s.tipo = 'cloze' OR pv.verificado = 1)"
    return f


def srs_filtrado():
    """Subconsulta con los ítems del SRS que cuentan (sin gemelas y respetando 'solo verificadas')."""
    return f"(SELECT s.* {SRS_FROM} WHERE 1 = 1 {srs_filtro()})"


def nuevos_introducidos_hoy():
    """Ítems cuya primera respuesta de la historia es de hoy."""
    return _entero(consulta("""SELECT COUNT(*) FROM (SELECT item_key FROM srs_historial
                       GROUP BY item_key HAVING MIN(fecha) = ?)""", (hoy_iso(),))[0][0])


# ============================================================
# CONSULTAS DE ESTADÍSTICAS
# ============================================================

def stats_globales():
    hoy = hoy_iso()
    s = dict(consulta(f"""
        SELECT COUNT(*) AS n,
               COALESCE(SUM(s.estado = 'dominado'), 0) AS dom,
               COALESCE(SUM(s.estado = 'en-progreso'), 0) AS prog,
               COALESCE(SUM(s.estado = 'por-aprender'), 0) AS porap,
               COALESCE(SUM(s.estado = 'sin-empezar'), 0) AS nuevo,
               COALESCE(SUM(s.estado IN ('por-aprender', 'en-progreso', 'dominado') AND s.due <= ?), 0) AS repasos,
               COALESCE(SUM(s.veces_acertada), 0) AS ac,
               COALESCE(SUM(s.veces_fallada), 0) AS fa
        {SRS_FROM} WHERE 1 = 1 {srs_filtro()}
    """, (hoy,))[0])
    # Turso puede devolver conteos como texto o nulos según la expresión:
    # se fuerzan a int en la frontera para que la aritmética no reviente.
    for k in ("n", "dom", "prog", "porap", "nuevo", "repasos", "ac", "fa"):
        s[k] = _entero(s.get(k))
    s["hechas_hoy"] = _entero(consulta("SELECT COUNT(*) FROM srs_historial WHERE fecha = ?", (hoy,))[0][0])
    s["nuevos_hechos"] = _entero(nuevos_introducidos_hoy())
    s["nuevos_hoy"] = _entero(contar_nuevos_hoy())
    s["hoy"] = s["repasos"] + s["nuevos_hoy"]
    # Precisión desde el historial de respuestas, no de los contadores
    # acumulados por ítem (que cuentan «difícil» como fallo y mezclan espejos).
    # «Difícil» no suma ni como acierto ni como fallo.
    h = consulta("""SELECT COALESCE(SUM(respuesta IN ('bien', 'facil')), 0) AS ok,
                           COALESCE(SUM(respuesta = 'otra_vez'), 0) AS ko
                    FROM srs_historial""")[0]
    ok, ko = _entero(h["ok"]), _entero(h["ko"])
    resp = ok + ko
    s["precision"] = (ok / resp * 100) if resp else None
    s["racha"] = racha()
    return s


def racha():
    fechas = {r[0] for r in consulta("SELECT DISTINCT fecha FROM srs_historial")}
    d = date.today()
    if d.isoformat() not in fechas:
        d -= timedelta(days=1)
    n = 0
    while d.isoformat() in fechas:
        n += 1
        d -= timedelta(days=1)
    return n


def actividad(dias=14):
    cuentas = {r[0]: _entero(r[1]) for r in consulta(
        "SELECT fecha, COUNT(*) FROM srs_historial GROUP BY fecha")}
    hoy = date.today()
    return [((hoy - timedelta(days=i)), cuentas.get((hoy - timedelta(days=i)).isoformat(), 0))
            for i in range(dias - 1, -1, -1)]


def listar_bloques_temas():
    bloques = [dict(b) for b in consulta("SELECT * FROM bloques ORDER BY numero")]
    temas = consulta(f"""
        SELECT t.id, t.numero, t.titulo, t.bloque_id, t.estado_ingesta,
               COUNT(s.item_key) AS n_items,
               COALESCE(SUM(s.estado = 'dominado'), 0) AS n_dom,
               COALESCE(SUM(s.estado = 'en-progreso'), 0) AS n_prog,
               COALESCE(SUM(s.estado = 'por-aprender'), 0) AS n_porap,
               COALESCE(SUM(s.estado = 'sin-empezar'), 0) AS n_nuevo,
               COALESCE(SUM(s.estado IN ('por-aprender', 'en-progreso', 'dominado') AND s.due <= ?), 0) AS n_hoy
        FROM temas t LEFT JOIN {srs_filtrado()} s ON s.tema_id = t.id
        GROUP BY t.id ORDER BY t.numero
    """, (hoy_iso(),))
    preg = {r["tema_id"]: r for r in consulta(
        "SELECT tema_id, COUNT(*) AS total, COALESCE(SUM(verificado = 0), 0) AS sin_verif "
        "FROM preguntas GROUP BY tema_id")}
    try:
        examen = {r["tema_id"]: r for r in consulta(
            "SELECT tema_id, n_examenes, media_preg, max_preg FROM v_tendencia_temas")}
    except Exception:
        examen = {}
    try:
        fuentes = {r["tema_id"]: r for r in consulta(
            "SELECT tema_id, n_fuentes, n_fragmentos FROM v_cobertura_fuentes")}
    except Exception:
        fuentes = {}
    por_bloque = {}
    for t in temas:
        d = dict(t)
        p, e, f = preg.get(d["id"]), examen.get(d["id"]), fuentes.get(d["id"])
        d["n_preg"] = p["total"] if p else 0
        d["sin_verif"] = p["sin_verif"] if p else 0
        d["n_examenes"] = (e["n_examenes"] or 0) if e else 0
        d["media_preg"] = e["media_preg"] if e else None
        d["n_fuentes"] = f["n_fuentes"] if f else 0
        por_bloque.setdefault(d["bloque_id"], []).append(d)
    for b in bloques:
        b["temas"] = por_bloque.get(b["id"], [])
    return bloques


def romano(n):
    return {1: "I", 2: "II", 3: "III", 4: "IV", 5: "V", 6: "VI"}.get(n, str(n))


def etiqueta_examen(anio, modelo):
    return f"{anio}" + (f" · modelo {modelo}" if modelo and modelo != "Único" else "")


# ============================================================
# CARGA DE ÍTEMS
# ============================================================

def _parse_json(valor, default):
    if not valor:
        return default
    try:
        return json.loads(valor)
    except (json.JSONDecodeError, TypeError):
        return default


SQL_PREG = """
    SELECT p.id AS pregunta_id, p.tema_id, p.concepto_id, p.enunciado, p.opciones, p.correcta,
           p.explicacion, p.referencia, p.dificultad, p.verificado, p.origen
    FROM preguntas p
"""

SQL_CUADRO = """
    SELECT cf.id AS fila_id, cf.valores, cf.fuente, cu.titulo, cu.tema_id,
           cu.columna_clave, cu.columna_respuesta, cu.columna_contexto
    FROM cuadro_filas cf JOIN cuadros cu ON cu.id = cf.cuadro_id
"""


def _meta_preguntas(pids):
    """Procedencia de cada pregunta: veces que ha salido en examen, examen, supuesto."""
    pids = list(set(pids))
    meta = {p: {} for p in pids}
    for r in en_lote("SELECT pregunta_id, n_examenes FROM pregunta_reuso WHERE pregunta_id IN ({ids})", pids):
        meta[r["pregunta_id"]]["reuso"] = r["n_examenes"]
    for r in en_lote("""SELECT ep.pregunta_id, ep.seccion, ep.numero, e.anio, e.modelo
                        FROM examen_preguntas ep JOIN examenes e ON e.id = ep.examen_id
                        WHERE ep.pregunta_id IN ({ids})""", pids):
        meta[r["pregunta_id"]]["examen"] = {
            "label": etiqueta_examen(r["anio"], r["modelo"]), "seccion": r["seccion"], "numero": r["numero"]}
    for r in en_lote("""SELECT sp.pregunta_id, sp.es_reserva, sp.numero_en_supuesto, s.id, s.titulo,
                               s.contexto_texto, e.anio, e.modelo
                        FROM supuesto_preguntas sp
                        JOIN supuestos s ON s.id = sp.supuesto_id
                        LEFT JOIN examenes e ON e.id = s.examen_id
                        WHERE sp.pregunta_id IN ({ids})""", pids):
        meta[r["pregunta_id"]]["supuesto"] = {
            "id": r["id"], "titulo": r["titulo"], "texto": r["contexto_texto"] or "",
            "examen": etiqueta_examen(r["anio"], r["modelo"]) if r["anio"] else "",
            "numero": r["numero_en_supuesto"], "reserva": bool(r["es_reserva"])}
    return meta


def _item_test(f, meta, item_key=None, espejos=None):
    pid = f["pregunta_id"]
    m = meta.get(pid, {})
    return {
        "tipo": "test",
        "pregunta_id": pid,
        # La clave de origen se conserva: una ficha `sup:` no se convierte en
        # `test:` al resolverla (revisión 2026-12-23); su espejo es la gemela.
        "item_key": item_key or f"test:{f['tema_id']}:{pid}",
        "espejos": espejos if espejos is not None else ([f"sup:{pid}"] if m.get("supuesto") else []),
        "tema_id": f["tema_id"],
        "concepto_id": f["concepto_id"],
        "enunciado": f["enunciado"],
        "opciones": _parse_json(f["opciones"], []),
        "correcta": f["correcta"],
        "explicacion": f["explicacion"],
        "referencia": f["referencia"],
        "dificultad": f["dificultad"],
        "verificado": bool(f["verificado"]),
        "reuso": m.get("reuso"),
        "examen": m.get("examen"),
        "supuesto": m.get("supuesto"),
    }


def _items_tests(filas):
    meta = _meta_preguntas([f["pregunta_id"] for f in filas])
    return [_item_test(f, meta) for f in filas]


def _item_flash(f, item_key):
    if f["modo"] == "cloze":
        return {"tipo": "cloze", "item_key": item_key, "tema_id": f["tema_id"],
                "texto": f["texto"], "respuestas": _parse_json(f["respuestas"], [])}
    return {"tipo": "card", "item_key": item_key, "tema_id": f["tema_id"],
            "anverso": f["anverso"], "reverso": f["reverso"]}


def _item_cuadro(f):
    v = _parse_json(f["valores"], {})
    ctx = f["columna_contexto"]
    return {
        "tipo": "cuadro", "item_key": f"cuadro:{f['tema_id']}:{f['fila_id']}", "tema_id": f["tema_id"],
        "titulo": f["titulo"],
        "clave_nombre": f["columna_clave"], "clave": v.get(f["columna_clave"], ""),
        "ctx_nombre": ctx, "ctx": v.get(ctx, "") if ctx else "",
        "resp_nombre": f["columna_respuesta"], "respuesta": v.get(f["columna_respuesta"], ""),
        "fuente": f["fuente"],
    }


def resolver_items(keys):
    """Convierte claves de srs_items en ítems listos para mostrar (respeta el orden; omite huérfanos)."""
    parsed = []  # (clave, tipo, id)
    for k in keys:
        tipo, _, resto = k.partition(":")
        if tipo == "sup" and resto:
            parsed.append((k, tipo, resto))
        elif tipo in ("test", "card", "cloze", "cuadro"):
            id_ = k.split(":", 2)[2] if k.count(":") >= 2 else None
            if id_:
                parsed.append((k, tipo, id_))
    ids = lambda *tipos: [i for _, t, i in parsed if t in tipos]
    pregs = {r["pregunta_id"]: r for r in en_lote(SQL_PREG + " WHERE p.id IN ({ids})", ids("test", "sup"))}
    meta = _meta_preguntas(pregs)
    fcs = {r["id"]: r for r in en_lote(
        "SELECT id, modo, anverso, reverso, texto, respuestas, tema_id FROM flashcards WHERE id IN ({ids})",
        ids("card", "cloze"))}
    cfs = {r["fila_id"]: r for r in en_lote(SQL_CUADRO + " WHERE cf.id IN ({ids})", ids("cuadro"))}
    items = []
    for k, tipo, id_ in parsed:
        if tipo in ("test", "sup"):
            r = pregs.get(id_)
            if not r:
                continue
            espejos = [f"test:{r['tema_id']}:{id_}"] if tipo == "sup" else None
            items.append(_item_test(r, meta, item_key=k, espejos=espejos))
        elif tipo == "cuadro" and id_ in cfs:
            items.append(_item_cuadro(cfs[id_]))
        elif tipo in ("card", "cloze") and id_ in fcs:
            items.append(_item_flash(fcs[id_], k))
    return items


def cargar_items_srs_hoy(limite=30):
    """Repasos vencidos más los ítems nuevos de los test que tocan hoy."""
    claves = [r[0] for r in consulta(f"""
        SELECT s.item_key {SRS_FROM}
        WHERE s.estado IN ('por-aprender', 'en-progreso', 'dominado') AND s.due <= ? {srs_filtro()}
        ORDER BY s.due, RANDOM() LIMIT ?""", (hoy_iso(), limite))]
    hueco = limite - len(claves)
    if hueco > 0:
        claves += [c for c in claves_nuevos_hoy() if c not in claves][:hueco]
    items = resolver_items(claves)
    random.shuffle(items)
    return items


SQL_DEBILES = "(s.veces_fallada > 0 OR s.ultima_respuesta IN ('otra_vez', 'dificil'))"


def contar_debiles(ambito=("todo", None)):
    sc, pr = scope_sql("s.tema_id", ambito)
    return consulta(f"SELECT COUNT(*) {SRS_FROM} WHERE {SQL_DEBILES} {srs_filtro()} {sc}", pr)[0][0]


def cargar_items_debiles(limite=30, ambito=("todo", None)):
    sc, pr = scope_sql("s.tema_id", ambito)
    claves = [r[0] for r in consulta(f"""
        SELECT s.item_key {SRS_FROM} WHERE {SQL_DEBILES} {srs_filtro()} {sc}
        ORDER BY s.veces_fallada DESC, RANDOM() LIMIT ?""", pr + [limite])]
    return resolver_items(claves)


def scope_sql(col, ambito):
    """Filtro SQL por ámbito: ('todo', None) | ('bloque', id) | ('tema', id)."""
    tipo, valor = ambito
    if tipo == "bloque":
        return f" AND {col} IN (SELECT id FROM temas WHERE bloque_id = ?)", [valor]
    if tipo == "tema":
        return f" AND {col} = ?", [valor]
    return "", []


def filtro_preguntas(ambito, dificultad=None, procedencia=None):
    """procedencia: None (todas) | 'examen' (de convocatorias reales) | 'elaborada' (generadas del temario)."""
    sql, pr = scope_sql("p.tema_id", ambito)
    if solo_verificadas():
        sql += " AND p.verificado = 1"
    if dificultad:
        sql += " AND p.dificultad = ?"
        pr.append(dificultad)
    # Exámenes oficiales según el selector de Ajustes, apagado por defecto.
    sql += filtro_origen(procedencia).replace("pv.origen", "p.origen")
    return sql, pr


def cargar_tests(ambito, dificultad, limite, procedencia=None):
    sql, pr = filtro_preguntas(ambito, dificultad, procedencia)
    filas = consulta(SQL_PREG + f" WHERE 1 = 1 {sql} ORDER BY RANDOM() LIMIT ?", pr + [limite])
    return _items_tests(filas)


def cargar_flashcards(ambito, limite, modo=None):
    sc, pr = scope_sql("f.tema_id", ambito)
    extra = ""
    if modo:
        extra = " AND f.modo = ?"
        pr.append(modo)
    filas = consulta(f"""
        SELECT f.id, f.modo, f.anverso, f.reverso, f.texto, f.respuestas, f.tema_id
        FROM flashcards f WHERE 1 = 1 {sc} {extra} ORDER BY RANDOM() LIMIT ?
    """, pr + [limite])
    return [_item_flash(f, f"{'cloze' if f['modo'] == 'cloze' else 'card'}:{f['tema_id']}:{f['id']}")
            for f in filas]


def cargar_cuadros(ambito, limite, cuadro_id=None):
    sc, pr = scope_sql("cu.tema_id", ambito)
    extra = ""
    if cuadro_id:
        extra = " AND cu.id = ?"
        pr.append(cuadro_id)
    filas = consulta(SQL_CUADRO + f" WHERE 1 = 1 {sc} {extra} ORDER BY RANDOM() LIMIT ?", pr + [limite])
    return [_item_cuadro(f) for f in filas]


def cargar_test_preparado(test_id, n=40):
    # Definición 2026-12-30 (contrato §11): cada administración sirve 40
    # preguntas priorizando no vistas; el resto del banco queda en reserva,
    # sin ver, para repasos y segundas vueltas. No se hace entero.
    filas = consulta("""
        SELECT p.id AS pregunta_id, p.tema_id, p.concepto_id, p.enunciado, p.opciones, p.correcta,
               p.explicacion, p.referencia, p.dificultad, p.verificado, p.origen,
               COALESCE(i.estado, 'sin-empezar') AS srs_estado
        FROM preguntas p
        JOIN test_practica_preguntas tp ON tp.pregunta_id = p.id
        LEFT JOIN srs_items i ON i.item_key = 'test:' || p.tema_id || ':' || p.id
        WHERE tp.test_id = ? ORDER BY tp.numero
    """, (test_id,))
    no_vistas = [f for f in filas if f["srs_estado"] == "sin-empezar"]
    vistas = [f for f in filas if f["srs_estado"] != "sin-empezar"]
    random.shuffle(no_vistas)
    random.shuffle(vistas)
    elegidas = (no_vistas + vistas)[:n]
    items = _items_tests(elegidas)
    # Joe, 2026-12-27: se barajan, se contestan en ese orden y los
    # resultados vuelven por el id de cada pregunta (item_key).
    random.shuffle(items)
    return items


def contar_disponibles(tipo, ambito, dificultad, procedencia=None):
    sql, pr = filtro_preguntas(ambito, dificultad, procedencia)
    tests = consulta(f"SELECT COUNT(*) FROM preguntas p WHERE 1 = 1 {sql}", pr)[0][0]
    sc, pr = scope_sql("f.tema_id", ambito)
    flash = consulta(f"SELECT COUNT(*) FROM flashcards f WHERE 1 = 1 {sc}", pr)[0][0]
    cloze = consulta(f"SELECT COUNT(*) FROM flashcards f WHERE f.modo = 'cloze' {sc}", pr)[0][0]
    sc, pr = scope_sql("cu.tema_id", ambito)
    cuad = consulta("SELECT COUNT(*) FROM cuadro_filas cf JOIN cuadros cu ON cu.id = cf.cuadro_id "
                    f"WHERE 1 = 1 {sc}", pr)[0][0]
    return {"test": tests, "flash": flash, "cloze": cloze, "cuadros": cuad, "mixto": tests + flash + cuad}.get(tipo, 0)


# ---------- Exámenes oficiales y supuestos ----------

def listar_examenes():
    return [dict(r) for r in consulta("""
        SELECT e.id, e.anio, e.modelo, e.convocatoria,
               (SELECT COUNT(*) FROM examen_preguntas ep WHERE ep.examen_id = e.id AND ep.seccion = 'teorica') AS n_teo,
               (SELECT COUNT(*) FROM examen_preguntas ep WHERE ep.examen_id = e.id AND ep.seccion = 'reserva') AS n_res
        FROM examenes e ORDER BY e.anio DESC, e.modelo""")]


def listar_supuestos(examen_id=None):
    sql = """SELECT s.id, s.examen_id, s.numero, s.titulo, s.bloque_id, e.anio, e.modelo,
                    (SELECT COUNT(*) FROM supuesto_preguntas sp WHERE sp.supuesto_id = s.id AND sp.es_reserva = 0) AS n,
                    (SELECT COUNT(*) FROM supuesto_preguntas sp WHERE sp.supuesto_id = s.id AND sp.es_reserva = 1) AS n_res
             FROM supuestos s LEFT JOIN examenes e ON e.id = s.examen_id"""
    pr = []
    if examen_id:
        sql += " WHERE s.examen_id = ?"
        pr.append(examen_id)
    return [dict(r) for r in consulta(sql + " ORDER BY e.anio DESC, e.modelo, s.numero", pr)]


def cargar_examen_seccion(examen_id, seccion):
    filas = consulta(SQL_PREG + """
        JOIN examen_preguntas ep ON ep.pregunta_id = p.id
        WHERE ep.examen_id = ? AND ep.seccion = ? ORDER BY ep.numero""", (examen_id, seccion))
    return _items_tests(filas)


def cargar_supuesto(supuesto_id, incluir_reserva=False):
    filas = consulta(SQL_PREG + f"""
        JOIN supuesto_preguntas sp ON sp.pregunta_id = p.id
        WHERE sp.supuesto_id = ? {'' if incluir_reserva else 'AND sp.es_reserva = 0'}
        ORDER BY sp.es_reserva, sp.numero_en_supuesto""", (supuesto_id,))
    return _items_tests(filas)


def cargar_examen_completo(examen_id):
    items = cargar_examen_seccion(examen_id, "teorica")
    for s in listar_supuestos(examen_id):
        items += cargar_supuesto(s["id"])
    return items


# ============================================================
# VALIDACIÓN Y CLOZE
# ============================================================

def normalizar(texto):
    if not texto:
        return ""
    texto = unicodedata.normalize("NFKD", texto)
    texto = texto.encode("ascii", "ignore").decode("ascii")
    texto = texto.lower()
    texto = re.sub(r"[^a-z0-9\s]", " ", texto)
    return re.sub(r"\s+", " ", texto).strip()


def validar_respuesta_cloze(entrada, respuestas_correctas):
    entrada_norm = normalizar(entrada)
    if not entrada_norm:
        return False
    return any(normalizar(c) == entrada_norm for c in respuestas_correctas if normalizar(c))


# Admite {{c1::texto}}, {c1::texto} y {{texto}}
CLOZE_RE = re.compile(r"\{\{c\d+::(.+?)\}\}|\{c\d+::(.+?)\}|\{\{(.+?)\}\}")


def partes_cloze(texto):
    """Devuelve [("t", texto) | ("b", respuesta)] preservando el orden."""
    partes, pos = [], 0
    for m in CLOZE_RE.finditer(texto or ""):
        if m.start() > pos:
            partes.append(("t", texto[pos:m.start()]))
        partes.append(("b", next(g for g in m.groups() if g is not None)))
        pos = m.end()
    if pos < len(texto or ""):
        partes.append(("t", texto[pos:]))
    return partes


def respuestas_cloze(item):
    r = [p[1] for p in partes_cloze(item["texto"]) if p[0] == "b"]
    return r or list(item.get("respuestas") or [])


def validar_cloze(item):
    """Correspondencia huecos ↔ respuestas (revisión 2026-12-23).
    Devuelve (ok, motivo). Un cloze inválido no debe romper la sesión ni
    registrar respuesta en el SRS."""
    huecos = [p[1] for p in partes_cloze(item.get("texto")) if p[0] == "b"]
    guardadas = list(item.get("respuestas") or [])
    if huecos and guardadas and len(huecos) != len(guardadas):
        return False, f"{len(huecos)} huecos en el texto y {len(guardadas)} respuestas guardadas"
    respuestas = huecos or guardadas
    if not respuestas:
        return False, "sin huecos ni respuestas"
    if any(not str(r).strip() for r in respuestas):
        return False, "alguna respuesta está vacía"
    if not (item.get("texto") or "").strip():
        return False, "texto vacío"
    return True, ""


# ============================================================
# ESTADO DE SESIÓN
# ============================================================

CLAVES_SESION = ["items", "index", "modo", "aciertos", "fallos", "errores", "titulo_sesion",
                 "respuesta_actual", "mostrar_reverso", "cloze_res", "ultimo_intervalo", "marcas",
                 "orden_opciones_actual",
                 # Simulacro cronometrado (Joe, 2026-12-27)
                 "sim_respuestas", "sim_perms", "sim_deadline", "sim_inicio", "sim_duracion",
                 "sim_registrado", "sim_resultado", "sim_confirmar", "sim_salir_confirmar",
                 "sim_por_tiempo", "sim_aviso"]


def limpiar_sesion():
    for k in CLAVES_SESION:
        st.session_state.pop(k, None)


def iniciar(items, titulo):
    items = [i for i in items if i]
    if not items:
        return False
    limpiar_sesion()
    st.session_state.update({
        "items": items, "index": 0, "aciertos": 0, "fallos": 0, "errores": [],
        "modo": "sesion", "titulo_sesion": titulo, "marcas": [],
    })
    return True


def responder(item, respuesta):
    """Registra la respuesta en el SRS y en los contadores de la sesión."""
    res = actualizar_srs(item["item_key"], respuesta, item.get("espejos", ()))
    if respuesta == "otra_vez":
        st.session_state["fallos"] = st.session_state.get("fallos", 0) + 1
    else:
        st.session_state["aciertos"] = st.session_state.get("aciertos", 0) + 1
    if respuesta in ("otra_vez", "dificil"):
        errores = st.session_state.setdefault("errores", [])
        if not any(e["item_key"] == item["item_key"] for e in errores):
            errores.append(item)
    # La marca va en la posición real del ítem (Joe, 2026-12-27): los saltados
    # en blanco dejan hueco, no desplazan las marcas siguientes al principio.
    marcas = st.session_state.setdefault("marcas", [])
    idx = st.session_state.get("index", len(marcas))
    while len(marcas) <= idx:
        marcas.append("")
    marcas[idx] = "bad" if respuesta == "otra_vez" else "ok"
    st.session_state["ultimo_intervalo"] = res["intervalo"] if res else None
    return res


def _avanzar():
    st.session_state["index"] += 1
    for k in ("respuesta_actual", "mostrar_reverso", "cloze_res", "ultimo_intervalo",
              "orden_opciones_actual"):
        st.session_state.pop(k, None)
    if st.session_state["index"] >= len(st.session_state["items"]):
        st.session_state["modo"] = "resumen"
    st.rerun()


def _salir():
    limpiar_sesion()


def _terminar():
    st.session_state["modo"] = "resumen"


def _ir_a(pagina, **estado):
    """Callback: cambia de página (y fija otros valores de widgets)."""
    limpiar_sesion()
    st.session_state["pagina"] = pagina
    st.session_state.update(estado)


def _nav_cambiada():
    limpiar_sesion()




# ============================================================
# WIDGETS DE ÍTEM
# ============================================================

SIGLAS = {"tls", "ssl", "ip", "tcp", "udp", "http", "https", "dns", "smtp", "imap", "pop3", "url", "api",
          "sql", "cpd", "vpn", "lan", "wan", "dhcp", "ftp", "ssh", "rest", "xml", "html", "css", "ens", "eni"}

ACENTOS = {"descripcion": "descripción", "organo": "órgano", "composicion": "composición",
           "mayoria": "mayoría", "estandar": "estándar", "configuracion": "configuración"}


def nombre_columna(nombre):
    """'puerto_seguro_tls' -> 'Puerto seguro TLS'."""
    palabras = str(nombre).replace("_", " ").split()
    palabras = [p.upper() if p.lower() in SIGLAS else ACENTOS.get(p.lower(), p) for p in palabras]
    texto = " ".join(palabras)
    return texto[:1].upper() + texto[1:]


def reflujo_texto(texto):
    """Une las líneas cortadas por el PDF: un salto solo se mantiene tras un punto/dos puntos
    o antes de un elemento de lista."""
    lineas = [l.strip() for l in str(texto or "").splitlines()]
    salida = []
    for l in lineas:
        if not l:
            salida.append("")
        elif (salida and salida[-1] and not re.search(r"[.:;?!]$", salida[-1])
              and not re.match(r"^([-•+*]|\d+[.)])\s?", l)):
            salida[-1] += " " + l
        else:
            salida.append(l)
    return "\n".join(salida)


def md_escape(texto):
    """Escapa Markdown para etiquetas de botón (LaTeX con $, cursivas con _ y *, HTML, :emoji:)."""
    return re.sub(r"([\\`*_\[\]$~<>:])", r"\\\1", str(texto))


def tags_pregunta(item):
    tags = [("Test", "")]
    if item.get("dificultad"):
        tags.append((f"Dificultad {item['dificultad']}", ""))
    ex, sup = item.get("examen"), item.get("supuesto")
    if ex:
        parte = "teórica" if ex["seccion"] == "teorica" else "reserva"
        tags.append((f"Examen {ex['label']}, {parte} {ex['numero']}", ""))
    if sup:
        pos = "reserva" if sup["reserva"] else f"pregunta {sup['numero']}"
        tags.append((f"{sup['titulo']} {sup['examen']}, {pos}".replace("  ", " "), ""))
    if (item.get("reuso") or 0) > 1:
        tags.append((f"Repetida en {item['reuso']} exámenes", ""))
    if not item.get("verificado", True):
        tags.append(("Sin verificar", "aviso"))
    return "".join(f'<span class="tag {c}">{esc(t)}</span>' for t, c in tags)


def barajar_opciones(n, anterior=None, rng=None):
    """Permutación de presentación de las opciones (Joe, 2026-12-24): cada vez que
    una pregunta se presenta, sus opciones salen en un orden aleatorio distinto
    del original —y distinto del de su presentación anterior si hay margen— para
    no recordar la posición de la correcta. Devuelve los índices originales en
    el orden en que se muestran; la corrección sigue comparando índices
    originales, así que el mapeo no puede fallar."""
    if n <= 1:
        return list(range(n))
    rng = rng or random
    identidad = list(range(n))
    for _ in range(50):
        perm = identidad[:]
        rng.shuffle(perm)
        if perm != identidad and perm != anterior:
            return perm
    # n=2 solo admite el orden invertido; si «anterior» era ese, se repite.
    perm = identidad[1:] + identidad[:1]
    return perm


def orden_opciones(item):
    """Orden de presentación estable mientras se responde esta pregunta: se fija
    en el estado de sesión al presentarla y no se rebaraja en cada rerun de
    Streamlit. Al avanzar o empezar otra sesión se genera uno nuevo, distinto
    del último que tuvo esta misma pregunta en esta sesión del navegador."""
    n = len(item["opciones"])
    clave = f"{st.session_state.get('index', 0)}:{item['item_key']}"
    actual = st.session_state.get("orden_opciones_actual")
    if actual and actual.get("clave") == clave and len(actual.get("perm", [])) == n:
        return actual["perm"]
    ultimos = st.session_state.setdefault("ultimo_orden_opciones", {})
    perm = barajar_opciones(n, anterior=ultimos.get(item["item_key"]))
    ultimos[item["item_key"]] = perm
    st.session_state["orden_opciones_actual"] = {"clave": clave, "perm": perm}
    return perm


def reescribir_letras_opcion(texto, perm):
    """Reescribe en la explicación las letras que citan opciones («opción A»,
    «la B)», «A) ...») para que correspondan al orden mostrado, no al original.
    Solo toca citas inequívocas de opción; el resto del texto queda intacto."""
    if not texto or perm == list(range(len(perm))):
        return texto
    # índice original -> letra mostrada
    letra = {orig: chr(65 + pos) for pos, orig in enumerate(perm)}
    # Las letras van siempre en mayúscula y sin letra pegada delante: «respuesta a la…» o
    # «Esta es correcta» no son citas de opción. Solo las palabras clave ignoran mayúsculas.
    sin_letra = r"(?<![A-Za-zÁÉÍÓÚÜÑáéíóúüñ])"
    patron = re.compile(
        r"(?P<pre>\b(?i:opci[óo]n|opciones|respuesta|alternativa|distractora?s?)\s+)"
        rf"(?P<l1>[A-D])\b"
        rf"|{sin_letra}(?P<l2>[A-D])(?=\))"
        r"|(?P<pre3>\b(?i:la)\s+)(?P<l3>[A-D])(?=\s+es\s+(?:la\s+)?correcta\b)"
        rf"|{sin_letra}(?P<l4>[A-D])(?=\s+es\s+(?:la\s+)?correcta\b)"
        r"|(?P<pre5>\b(?i:correcta\s+es\s+la)\s+)(?P<l5>[A-D])\b")

    def sub(m):
        for nombre in ("l1", "l2", "l3", "l4", "l5"):
            if m.group(nombre):
                orig = ord(m.group(nombre)) - 65
                if orig not in letra:
                    return m.group(0)
                pre = m.group("pre") or m.group("pre3") or m.group("pre5") or ""
                return pre + letra[orig]
        return m.group(0)

    return patron.sub(sub, str(texto))


def cartel_correccion():
    """Cartel «Correcto»/«Incorrecto» en ventana superpuesta centrada en
    pantalla, aunque tape la pregunta, y eliminado a los 2 segundos
    (Joe, 2026-12-30). Se guarda en sesión al responder, se pinta una
    sola vez en la pantalla siguiente y desaparece solo por CSS, sin
    bloquear clics (pointer-events: none)."""
    tipo = st.session_state.pop("cartel_correccion", None)
    if tipo in ("ok", "bad", "blank"):
        texto = {"ok": "Correcto", "bad": "Incorrecto", "blank": "En blanco"}[tipo]
        st.markdown(f'<div class="cartel {tipo}" role="status">{texto}</div>',
                    unsafe_allow_html=True)


def refuerzo_temario(item):
    """Qué repasar del temario tras un fallo: tema y concepto de la pregunta."""
    try:
        t = consulta("SELECT numero, titulo FROM temas WHERE id = ?", (item.get("tema_id"),))
    except Exception:
        return
    if not t:
        return
    c = None
    if item.get("concepto_id"):
        try:
            c = (consulta("SELECT nombre, resumen FROM conceptos WHERE id = ?", (item["concepto_id"],)) or [None])[0]
        except Exception:
            pass
    tema_txt = "Tema {}: {}".format(t[0]["numero"], t[0]["titulo"])
    cuerpo = f'<div class="titulo">Repasa en el temario: {esc(tema_txt)}</div>'
    if c:
        cuerpo += f'<div class="concepto">Concepto: {esc(c["nombre"])}</div>'
        resumen = (c["resumen"] or "").strip()
        if resumen:
            cuerpo += (f'<div style="margin-top:.3rem;font-size:.9rem;">{esc(resumen[:260])}'
                       f'{"…" if len(resumen) > 260 else ""}</div>')
    st.markdown(f'<div class="repaso">{cuerpo}</div>', unsafe_allow_html=True)


def render_pregunta_test(item):
    st.markdown(
        f'<div class="hoja"><div>{tags_pregunta(item)}</div>'
        f'<div class="q">{esc(item["enunciado"])}</div></div>',
        unsafe_allow_html=True,
    )

    opciones, correcta = item["opciones"], item["correcta"]
    elegida = st.session_state.get("respuesta_actual")
    ya = elegida is not None
    perm = orden_opciones(item)

    for pos, i in enumerate(perm):
        letra = chr(65 + pos)
        if ya:
            clase, nota = (("opt ok", "Correcta") if i == correcta else
                           ("opt bad", "Tu respuesta") if i == elegida else ("opt dim", ""))
            nota_html = f'<span class="note">{nota}</span>' if nota else ""
            st.markdown(
                f'<div class="{clase}"><span class="letter">{letra}</span>'
                f'<span>{esc(opciones[i])}</span>{nota_html}</div>', unsafe_allow_html=True)
        elif st.button(f"{letra} {md_escape(opciones[i])}", key=f"opt_{item['item_key']}_{pos}",
                       use_container_width=True):
            # Joe, 2026-12-28: pulsar A-D selecciona y avanza solo. Con el ajuste «Parar al fallar»
            # (desactivado por defecto) un fallo se queda en pantalla con su explicación.
            responder(item, "bien" if i == correcta else "otra_vez")
            if i != correcta and st.session_state.get("parar_al_fallar"):
                st.session_state["respuesta_actual"] = i
                st.rerun()
            st.session_state["cartel_correccion"] = "ok" if i == correcta else "bad"
            _avanzar()

    if not ya:
        # Pasar sin responder: el blanco se registra como «otra_vez» (Joe, 2026-12-30).
        if st.button("Siguiente", type="primary", use_container_width=True,
                     key=f"sigskip_{item['item_key']}"):
            responder(item, "otra_vez")
            st.session_state["cartel_correccion"] = "blank"
            _avanzar()
        return

    # Solo se llega aquí tras un fallo con «Parar al fallar». La referencia interna no se muestra
    # nunca (Joe, 2026-12-27): es trazabilidad, no material de estudio.
    prox = texto_intervalo(st.session_state.get("ultimo_intervalo"))
    sub = f"<small>La verás de nuevo {prox}.</small>" if prox else ""
    st.markdown(f'<div class="veredicto bad">Incorrecto{sub}</div>', unsafe_allow_html=True)
    if st.button("Siguiente", type="primary", use_container_width=True, key=f"sig_{item['item_key']}"):
        _avanzar()
    if item.get("explicacion"):
        st.markdown(f'<div class="expl">{esc(reescribir_letras_opcion(item["explicacion"], perm))}</div>',
                    unsafe_allow_html=True)
    refuerzo_temario(item)


def _frente_dorso(item):
    """HTML de la cara y del reverso de una flashcard o cuadro."""
    if item["tipo"] == "cuadro":
        pista = nombre_columna(item["resp_nombre"])
        ctx = (f'{esc(nombre_columna(item["ctx_nombre"]))}: <b>{esc(item["ctx"])}</b>. '
               if item.get("ctx") else "")
        frente = (f'<div class="q">{esc(item["clave"])}</div>'
                  f'<div class="hint">{ctx}¿{esc(pista)}?</div>')
        ref = f'<div class="ref">{esc(item["fuente"])}</div>' if item.get("fuente") else ""
        dorso = f'<div class="back"><b>{esc(item["respuesta"])}</b></div>{ref}'
        etiqueta = f"Cuadro: {item['titulo']}"
    else:
        frente = f'<div class="q">{esc(item["anverso"])}</div>'
        dorso = f'<div class="back">{esc(item["reverso"])}</div>'
        etiqueta = "Flashcard"
    return etiqueta, frente, dorso


def render_card(item):
    etiqueta, frente, dorso = _frente_dorso(item)
    visible = "mostrar_reverso" in st.session_state
    st.markdown(
        f'<div class="hoja"><div><span class="tag">{esc(etiqueta)}</span></div>{frente}'
        + (f'<div class="divider"></div>{dorso}' if visible else "") + "</div>",
        unsafe_allow_html=True,
    )

    if not visible:
        if st.button("Mostrar reverso", type="primary", use_container_width=True,
                     key=f"rev_{item['item_key']}"):
            st.session_state["mostrar_reverso"] = True
            st.rerun()
    else:
        st.caption("¿Cómo lo has recordado?")
        cols = st.columns(4)
        opciones = [("Otra vez", "otra_vez"), ("Difícil", "dificil"), ("Bien", "bien"), ("Fácil", "facil")]
        for col, (etiqueta_b, clave) in zip(cols, opciones):
            with col:
                if st.button(etiqueta_b, key=f"rate_{clave}_{item['item_key']}",
                             type="primary" if clave == "bien" else "secondary",
                             use_container_width=True):
                    responder(item, clave)
                    _avanzar()


def hoja_cloze(html_q):
    st.markdown(f'<div class="hoja"><div><span class="tag">Rellenar huecos</span></div>'
                f'<div class="q">{html_q}</div></div>', unsafe_allow_html=True)


def render_cloze(item):
    ok_cloze, motivo = validar_cloze(item)
    if not ok_cloze:
        st.warning(f"Este ejercicio de huecos está mal formado ({motivo}) y se salta "
                   "sin registrar respuesta.")
        if st.button("Saltar ítem", type="primary", use_container_width=True,
                     key=f"saltac_{item['item_key']}"):
            _avanzar()
        return
    partes = partes_cloze(item["texto"])
    respuestas = respuestas_cloze(item)
    res = st.session_state.get("cloze_res")
    if res is not None and len(res.get("oks", [])) != len(respuestas):
        res = None
        st.session_state.pop("cloze_res", None)

    if res is None:
        n_huecos, html_q = 0, ""
        for tipo, valor in partes:
            if tipo == "t":
                html_q += esc(valor)
            else:
                n_huecos += 1
                html_q += '<span class="blank">____</span>'
        if not n_huecos:
            html_q = esc(item["texto"])
        hoja_cloze(html_q)

        with st.form(f"form_{item['item_key']}", clear_on_submit=False):
            entradas = []
            for i in range(len(respuestas)):
                etiqueta = "Tu respuesta" if len(respuestas) == 1 else f"Hueco {i + 1}"
                entradas.append(st.text_input(etiqueta, key=f"cz_{item['item_key']}_{i}",
                                              placeholder="Escribe lo que falta"))
            if st.form_submit_button("Comprobar", type="primary", use_container_width=True):
                oks = [validar_respuesta_cloze(e, [r]) for e, r in zip(entradas, respuestas)]
                st.session_state["cloze_res"] = {"entradas": entradas, "oks": oks, "ok": all(oks)}
                st.rerun()
        return

    # Resultado: el texto con los huecos rellenos
    html_q, i = "", 0
    for tipo, valor in partes:
        if tipo == "t":
            html_q += esc(valor)
        else:
            ok = res["oks"][i]
            if ok:
                html_q += f'<span class="fill ok">{esc(valor)}</span>'
            else:
                usado = res["entradas"][i] or "—"
                html_q += f'<span class="fill bad"><s>{esc(usado)}</s>{esc(valor)}</span>'
            i += 1
    if i == 0:
        html_q = esc(item["texto"]) + "<br>" + "".join(
            f'<span class="fill {"ok" if ok else "bad"}">{esc(r)}</span> ' for ok, r in zip(res["oks"], respuestas))
    hoja_cloze(html_q)

    if res["ok"]:
        st.markdown('<div class="veredicto ok">Correcto</div>', unsafe_allow_html=True)
        if st.button("Siguiente", type="primary", use_container_width=True, key=f"sigc_{item['item_key']}"):
            responder(item, "bien")
            _avanzar()
    else:
        st.markdown('<div class="veredicto bad">Revisa los huecos marcados'
                    '<small>¿Era correcta la tuya? Puedes validarla.</small></div>', unsafe_allow_html=True)
        c1, c2 = st.columns([3, 2])
        with c1:
            if st.button("Siguiente", type="primary", use_container_width=True, key=f"sigc_{item['item_key']}"):
                responder(item, "otra_vez")
                _avanzar()
        with c2:
            if st.button("Era correcta", use_container_width=True, key=f"valc_{item['item_key']}"):
                responder(item, "bien")
                _avanzar()


# ============================================================
# PANTALLAS: SESIÓN Y RESUMEN
# ============================================================

def tira_marcas(index, total, marcas):
    """Una marca por ítem: verde acierto, rojo fallo, amarillo el actual."""
    celdas = []
    for i in range(total):
        if i < len(marcas) and marcas[i]:
            clase = marcas[i]
        elif i == index:
            clase = "ahora"
        else:
            clase = ""
        celdas.append(f'<i class="{clase}"></i>')
    return f'<div class="tira">{"".join(celdas)}</div>'


def pantalla_sesion():
    cartel_correccion()
    items = st.session_state["items"]
    index = st.session_state["index"]
    total = len(items)
    if index >= total:
        st.session_state["modo"] = "resumen"
        st.rerun()
    item = items[index]
    marcas = st.session_state.get("marcas", [])

    c1, c2, c3 = st.columns([7, 2.2, 1.2], vertical_alignment="center")
    with c1:
        st.markdown(tira_marcas(index, total, marcas), unsafe_allow_html=True)
    with c2:
        st.markdown(f'<div class="cuenta"><b>{index + 1}</b> de {total}, '
                    f'{st.session_state.get("aciertos", 0)} bien, {st.session_state.get("fallos", 0)} mal</div>',
                    unsafe_allow_html=True)
    with c3:
        st.button("Salir", key="salir_sesion", on_click=_terminar, use_container_width=True)
    st.write("")

    tipo = item["tipo"]
    sup = item.get("supuesto") if tipo == "test" else None

    def cuerpo():
        if tipo == "test":
            render_pregunta_test(item)
        elif tipo in ("card", "cuadro"):
            render_card(item)
        elif tipo == "cloze":
            render_cloze(item)

    if sup and sup["texto"]:
        izq, der = st.columns([5, 6], gap="large")
        with izq:
            st.markdown(f'<div class="enunciado-t">{esc(sup["titulo"])}: enunciado</div>'
                        f'<div class="enunciado">{esc(reflujo_texto(sup["texto"]))}</div>', unsafe_allow_html=True)
        with der:
            cuerpo()
    else:
        _, centro, _ = st.columns([1, 3.2, 1])
        with centro:
            cuerpo()

    st.markdown('<div class="atajos" style="text-align:center"><kbd>A</kbd> a <kbd>D</kbd> o <kbd>1</kbd> a <kbd>4</kbd> '
                'responden y avanzan solos.</div>', unsafe_allow_html=True)
    embed_html(JS_ATAJOS, 1)


def resumen_item(item):
    """(pregunta, respuesta) en texto plano para repasar los fallos."""
    t = item["tipo"]
    if t == "test":
        op = item["opciones"]
        return item["enunciado"], op[item["correcta"]] if item["correcta"] < len(op) else ""
    if t == "card":
        return item["anverso"], item["reverso"]
    if t == "cuadro":
        ctx = f" ({item['ctx_nombre']}: {item['ctx']})" if item.get("ctx") else ""
        return f"{item['titulo']}: {item['clave']}{ctx}", item["respuesta"]
    if t == "cloze":
        q = "".join(v if k == "t" else "____" for k, v in partes_cloze(item["texto"])) or item["texto"]
        return q, ", ".join(respuestas_cloze(item))
    return "", ""


def cabecera(titulo, sub=""):
    st.markdown(f'<h1 class="titular menor">{esc(titulo)}</h1>'
                + (f'<p class="lead">{esc(sub)}</p>' if sub else ""), unsafe_allow_html=True)


def pantalla_resumen():
    cartel_correccion()
    ss = st.session_state
    total = len(ss.get("items", []))
    aciertos, fallos = ss.get("aciertos", 0), ss.get("fallos", 0)
    respondidos = aciertos + fallos
    pct = round(aciertos / respondidos * 100) if respondidos else 0
    errores = ss.get("errores", [])
    marcas = ss.get("marcas", [])

    izq, der = st.columns([2, 3], gap="large")
    with izq:
        st.markdown(f'<p class="fecha">{esc(ss.get("titulo_sesion", ""))}</p>'
                    f'<div class="grande">{pct if respondidos else "—"}<small>{"%" if respondidos else ""}</small></div>'
                    f'<p class="lead" style="margin-top:.6rem">'
                    f'{"Sesión completada" if respondidos >= total else "Sesión terminada"}: '
                    f'{aciertos} de {respondidos} bien. Tus respuestas ya están en el repaso espaciado.</p>',
                    unsafe_allow_html=True)
        if marcas:
            st.markdown(tira_marcas(-1, total, marcas), unsafe_allow_html=True)
            st.write("")
        st.button("Volver al inicio", use_container_width=True, key="volver_inicio", on_click=_salir)

    with der:
        if errores:
            st.markdown(f'<h3 style="margin-top:0 !important">Para repasar ({len(errores)})</h3>', unsafe_allow_html=True)
            for e in errores:
                q, a = resumen_item(e)
                expl = e.get("explicacion") if e["tipo"] == "test" else None
                st.markdown(f'<div class="fallo"><div class="t">{esc(q)}</div>'
                            f'<div class="m"><b>{esc(a)}</b>'
                            + (_formatear_explicacion(reescribir_letras_opcion(expl, list(range(len(e["opciones"]))))) if expl else "")
                            + '</div></div>', unsafe_allow_html=True)
            st.write("")
            if st.button(f"Repasar estos {len(errores)} ahora", type="primary", use_container_width=True,
                         key="repasar_errores"):
                iniciar(list(errores), "Repaso de fallos")
                st.rerun()
        else:
            st.markdown('<h3 style="margin-top:0 !important">Sin fallos</h3>'
                        '<p class="lead">No has fallado nada en esta sesión.</p>', unsafe_allow_html=True)



# ============================================================
# SIMULACRO CRONOMETRADO (Joe, 2026-12-27)
# Con tiempo y penalización: sin corrección hasta el final,
# error -1/3, blanco no penaliza. Al terminar se registra en
# el SRS (acierto «bien», fallo y blanco «otra_vez»: el blanco
# en examen es una laguna y la telemetría debe verlo).
# ============================================================

def listar_simulacros():
    return consulta("""SELECT t.id, t.nombre, t.fecha_generacion,
                              (SELECT COUNT(*) FROM test_practica_preguntas tp
                               JOIN preguntas p ON p.id = tp.pregunta_id
                               WHERE tp.test_id = t.id) AS n_real
                       FROM tests_practica t WHERE t.scope = 'simulacro'
                       ORDER BY t.fecha_generacion DESC, t.id DESC""")


def iniciar_simulacro(test_id, nombre, minutos, n_preguntas):
    items = cargar_test_preparado(test_id, n_preguntas)
    items = [i for i in items if i and i.get("opciones")]
    if not items:
        return False
    limpiar_sesion()
    ultimos = st.session_state.setdefault("ultimo_orden_opciones", {})
    perms = []
    for it in items:
        perm = barajar_opciones(len(it["opciones"]), anterior=ultimos.get(it["item_key"]))
        ultimos[it["item_key"]] = perm
        perms.append(perm)
    ahora = time.time()
    st.session_state.update({
        "items": items, "index": 0, "modo": "simulacro", "titulo_sesion": nombre,
        "sim_respuestas": {}, "sim_perms": perms,
        "sim_inicio": ahora, "sim_duracion": int(minutos * 60),
        "sim_deadline": ahora + minutos * 60,
        "sim_registrado": False, "sim_confirmar": False,
        "sim_salir_confirmar": False, "sim_por_tiempo": False,
    })
    return True


def _sim_responder(idx, original):
    st.session_state.setdefault("sim_respuestas", {})[idx] = original
    st.session_state["sim_confirmar"] = False


def _sim_blanco(idx):
    st.session_state.setdefault("sim_respuestas", {})[idx] = None
    st.session_state["sim_confirmar"] = False


def _sim_ir(idx):
    st.session_state["index"] = idx
    st.session_state["sim_confirmar"] = False


def _sim_terminar(por_tiempo=False):
    """Corrige y registra una sola vez; pasa a la pantalla de resultado."""
    ss = st.session_state
    if ss.get("sim_registrado"):
        ss["modo"] = "simulacro_resumen"
        return
    items = ss.get("items", [])
    respuestas = ss.get("sim_respuestas", {})
    aciertos = fallos = blancos = 0
    detalle = []
    for idx, it in enumerate(items):
        elegida = respuestas.get(idx)
        if elegida is None:
            blancos += 1
            estado = "blanco"
        elif elegida == it["correcta"]:
            aciertos += 1
            estado = "acierto"
        else:
            fallos += 1
            estado = "fallo"
        detalle.append({"idx": idx, "item": it, "elegida": elegida, "estado": estado,
                        "perm": ss["sim_perms"][idx]})
        # Registro SRS: acierto «bien»; fallo y blanco «otra_vez».
        actualizar_srs(it["item_key"], "bien" if estado == "acierto" else "otra_vez",
                       it.get("espejos", ()))
    # Detalle del intento en la DB (Joe, 2026-12-27): qué se eligió en cada
    # pregunta, para la corrección forense. Sin esto, el dato se pierde.
    try:
        conn = get_conn()
        attempt_id = "sim-" + time.strftime("%Y-%m-%d-%H%M%S")
        sentencias = [("CREATE TABLE IF NOT EXISTS simulacro_intentos ("
                       "attempt_id TEXT NOT NULL, fecha TEXT NOT NULL, "
                       "pregunta_id TEXT NOT NULL, item_key TEXT, estado TEXT NOT NULL, "
                       "elegida TEXT, correcta TEXT, "
                       "PRIMARY KEY (attempt_id, pregunta_id))", ())]
        for d in detalle:
            it, perm = d["item"], d["perm"]
            letra_e = chr(65 + perm.index(d["elegida"])) if d["elegida"] is not None else None
            letra_c = chr(65 + perm.index(it["correcta"]))
            sentencias.append((
                "INSERT OR REPLACE INTO simulacro_intentos VALUES (?,?,?,?,?,?,?)",
                (attempt_id, hoy_iso(), it.get("pregunta_id") or it["item_key"],
                 it["item_key"], d["estado"], letra_e, letra_c)))
        ejecutar_lote(conn, sentencias)
        ss.pop("sim_aviso", None)
    except Exception as exc:
        ss["sim_aviso"] = f"No se pudo guardar el detalle del intento ({exc}). El repaso espaciado sí se actualizó."
    total = len(items)
    neta = aciertos - fallos / 3
    usado = min(ss.get("sim_duracion", 0), max(0, int(time.time() - ss.get("sim_inicio", time.time()))))
    ss["sim_resultado"] = {
        "aciertos": aciertos, "fallos": fallos, "blancos": blancos, "total": total,
        "neta": neta, "sobre50": (neta / total * 50) if total else 0,
        "usado": usado, "detalle": detalle, "por_tiempo": por_tiempo,
    }
    ss["sim_registrado"] = True
    ss["sim_por_tiempo"] = por_tiempo
    ss["modo"] = "simulacro_resumen"


def _fmt_mmss(segundos):
    segundos = max(0, int(segundos))
    return f"{segundos // 60:02d}:{segundos % 60:02d}"


def _js_reloj(deadline_epoch):
    """Cuenta atrás en el navegador; al llegar a 0 pulsa «Terminar simulacro».
    El servidor también comprueba el deadline en cada interacción."""
    return f"""
<script>
(function () {{
  try {{
    var w = window, d = document;
    try {{ if (window.parent && window.parent.document) {{ w = window.parent; d = w.document; }} }} catch (err) {{}}
    var deadline = {int(deadline_epoch * 1000)};
    if (w.__taiSimTimer) clearInterval(w.__taiSimTimer);
    var tick = function () {{
      var el = d.getElementById('tai-sim-reloj');
      var resta = Math.max(0, Math.round((deadline - Date.now()) / 1000));
      if (el) {{
        var m = String(Math.floor(resta / 60)).padStart(2, '0');
        var s = String(resta % 60).padStart(2, '0');
        el.textContent = m + ':' + s;
        el.style.color = resta <= 300 ? 'var(--bad)' : '';
      }}
      if (resta <= 0) {{
        clearInterval(w.__taiSimTimer);
        var btns = Array.prototype.slice.call(d.querySelectorAll('button'));
        var b = btns.filter(function (x) {{
          return (x.innerText || '').trim().indexOf('Terminar simulacro') === 0 && !x.disabled;
        }})[0];
        if (b) b.click();
      }}
    }};
    tick();
    w.__taiSimTimer = setInterval(tick, 500);
  }} catch (err) {{}}
}})();
</script>
"""


def pantalla_simulacro():
    ss = st.session_state
    items = ss.get("items", [])
    if not items:
        limpiar_sesion()
        st.rerun()
    # Cierre por tiempo en servidor, en cada interacción.
    if time.time() >= ss.get("sim_deadline", 0):
        _sim_terminar(por_tiempo=True)
        st.rerun()
    index = min(ss.get("index", 0), len(items) - 1)
    ss["index"] = index
    item = items[index]
    respuestas = ss.setdefault("sim_respuestas", {})
    perm = ss["sim_perms"][index]
    respondidas = sum(1 for v in respuestas.values() if v is not None)
    resta = ss["sim_deadline"] - time.time()

    # Reloj en el centro de la página (Joe, 2026-12-27): tres tercios.
    c1, c2, c3 = st.columns([1, 1, 1], gap="small", vertical_alignment="top")
    with c1:
        st.markdown(f'<div class="cuenta"><b>{index + 1}</b> de {len(items)} · '
                    f'{respondidas} respondidas · {len(items) - respondidas} en blanco</div>',
                    unsafe_allow_html=True)
    with c2:
        st.markdown(f'<div class="reloj-sim">⏱&nbsp;&nbsp;<span id="tai-sim-reloj">{_fmt_mmss(resta)}</span></div>',
                    unsafe_allow_html=True)
    with c3:
        if st.button("Salir", key="sim_salir", use_container_width=True):
            ss["sim_salir_confirmar"] = True
    # Listado arriba como en los demás test (Joe, 2026-12-27): blanco sin
    # contestar, amarillo de la página respondida, gris en blanco explícito,
    # actual con borde negro.
    celdas = []
    for i in range(len(items)):
        if i == index:
            clase = "ahora"
        elif i in respuestas:
            clase = "resp" if respuestas[i] is not None else "blanco"
        else:
            clase = ""
        celdas.append(f'<i class="{clase}"></i>')
    st.markdown(f'<div class="tira">{"".join(celdas)}</div>', unsafe_allow_html=True)
    st.write("")
    if ss.get("sim_salir_confirmar"):
        st.warning("Si sales sin terminar, no se registra nada de este simulacro.")
        ca, cb = st.columns(2)
        with ca:
            if st.button("Salir y no registrar", key="sim_salir_si", use_container_width=True):
                limpiar_sesion()
                st.rerun()
        with cb:
            if st.button("Seguir con el simulacro", key="sim_salir_no", use_container_width=True):
                ss["sim_salir_confirmar"] = False
                st.rerun()

    _, centro, _ = st.columns([1, 3.2, 1])
    with centro:
        st.markdown(f'<div class="hoja"><div>{tags_pregunta(item)}</div>'
                    f'<div class="q">{esc(item["enunciado"])}</div></div>', unsafe_allow_html=True)
        elegida = respuestas.get(index)
        for pos, i in enumerate(perm):
            letra = chr(65 + pos)
            sufijo = "_elegida" if elegida == i else ""
            st.button(f"{letra} {md_escape(item['opciones'][i])}",
                      key=f"opt_sim_{index}_{pos}{sufijo}", use_container_width=True,
                      on_click=_sim_responder, args=(index, i))
        # Botón siempre visible bajo la opción D, como en la sesión SRS.
        cn, cb2, cs = st.columns([1, 3, 1])
        with cn:
            st.button("<", key="sim_ant", use_container_width=True,
                      disabled=index == 0, on_click=_sim_ir, args=(max(0, index - 1),))
        with cb2:
            st.button("En blanco", key="sim_blanco", use_container_width=True,
                      on_click=_sim_blanco, args=(index,))
        with cs:
            st.button(">", type="primary", key="sim_next", use_container_width=True,
                      disabled=index >= len(items) - 1,
                      on_click=_sim_ir, args=(min(len(items) - 1, index + 1),))

    st.write("")
    if ss.get("sim_confirmar"):
        en_blanco = len(items) - respondidas
        st.warning(f"Quedan {en_blanco} en blanco y {_fmt_mmss(resta)} de tiempo. "
                   "Al terminar se corrige con penalización y se registra.")
        ca, cb = st.columns(2)
        with ca:
            if st.button("Terminar simulacro y corregir", type="primary",
                         key="sim_terminar_si", use_container_width=True):
                with st.spinner("Corrigiendo y registrando tus respuestas…"):
                    _sim_terminar()
                st.rerun()
        with cb:
            if st.button("Seguir respondiendo", key="sim_seguir_no", use_container_width=True):
                ss["sim_confirmar"] = False
                st.rerun()
    else:
        # Ancho de la columna de la pregunta y verde para diferenciarlo
        # de Salir (rojo) (Joe, 2026-12-27).
        _, centro_fin, _ = st.columns([1, 3.2, 1])
        with centro_fin:
            if st.button("Terminar simulacro", key="sim_fin", use_container_width=True):
                if respondidas < len(items) or resta > 60:
                    ss["sim_confirmar"] = True
                    st.rerun()
                else:
                    _sim_terminar()
                    st.rerun()

    st.markdown('<div class="atajos" style="text-align:center"><kbd>A</kbd> a <kbd>D</kbd> o '
                '<kbd>1</kbd> a <kbd>4</kbd> responden sin corregir. '
                'La corrección llega al terminar.</div>', unsafe_allow_html=True)
    embed_html(_js_reloj(ss["sim_deadline"]), 1)
    embed_html(JS_ATAJOS, 1)


def pantalla_simulacro_resumen():
    ss = st.session_state
    r = ss.get("sim_resultado") or {}
    if not r:
        limpiar_sesion()
        st.rerun()
    izq, der = st.columns([2, 3], gap="large")
    with izq:
        st.markdown(
            f'<p class="fecha">{esc(ss.get("titulo_sesion", "Simulacro"))}</p>'
            f'<div class="grande">{num(r["neta"])}<small> / {r["total"]}</small></div>'
            f'<p class="lead" style="margin-top:.6rem">'
            f'{"Tiempo agotado. " if r.get("por_tiempo") else ""}'
            f'{r["aciertos"]} aciertos, {r["fallos"]} fallos y {r["blancos"]} en blanco. '
            f'Nota neta con penalización de un tercio: {num(r["neta"])} sobre {r["total"]}, '
            f'equivalente a {num(r["sobre50"])} sobre 50. '
            f'Tiempo usado: {_fmt_mmss(r["usado"])}. '
            f'Fallos y blancos quedan registrados en el repaso espaciado.</p>',
            unsafe_allow_html=True)
        if ss.get("sim_aviso"):
            st.warning(ss["sim_aviso"])
        st.button("Volver al inicio", use_container_width=True,
                  key="sim_volver", on_click=_salir)
    with der:
        mal = [d for d in r["detalle"] if d["estado"] != "acierto"]
        if not mal:
            st.markdown('<h3 style="margin-top:0 !important">Sin fallos ni blancos</h3>',
                        unsafe_allow_html=True)
        else:
            st.markdown(f'<h3 style="margin-top:0 !important">Fallos y blancos ({len(mal)})</h3>',
                        unsafe_allow_html=True)
            for d in mal:
                it, perm = d["item"], d["perm"]
                letra_ok = chr(65 + perm.index(it["correcta"]))
                if d["elegida"] is None:
                    tuya = "En blanco"
                else:
                    letra_tuya = chr(65 + perm.index(d["elegida"]))
                    tuya = f"{letra_tuya}) {it['opciones'][d['elegida']]}"
                expl = reescribir_letras_opcion(it.get("explicacion") or "", perm)
                st.markdown(
                    f'<div class="fallo"><div class="t">{d["idx"] + 1}. {esc(it["enunciado"])}</div>'
                    f'<div class="m">Tu respuesta: {esc(tuya)}<br>'
                    f'<b>Correcta: {letra_ok}) {esc(it["opciones"][it["correcta"]])}</b>'
                    + (_formatear_explicacion(expl) if expl else "")
                    + '</div></div>', unsafe_allow_html=True)


# ============================================================
# PÁGINA: HOY
# ============================================================

def mapa_actividad(datos):
    """Cuadrícula de días: más respuestas, más amarillo."""
    mx = max((n for _, n in datos), default=0) or 1
    hoy = date.today()
    celdas = ""
    for d, n in datos:
        p = round(n / mx * 100)
        fondo = f"color-mix(in srgb, var(--mark) {max(p, 18)}%, var(--surface2))" if n else "var(--surface2)"
        color = "var(--on_mark)" if n and p >= 45 else "var(--muted)"
        celdas += (f'<i class="{"hoy" if d == hoy else ""}" title="{d.day} de {MESES[d.month - 1]}: {n} respuestas" '
                   f'style="background:{fondo};color:{color}">{d.day}</i>')
    return f'<div class="mapa">{celdas}</div>'


def cifras(*pares):
    """Fila de cifras: (valor, etiqueta)."""
    return ('<div class="cifras">' + "".join(f"<div><b>{v}</b><span>{e}</span></div>" for v, e in pares) + "</div>")


def dias_racha(n):
    return "día de racha" if n == 1 else "días de racha"


def paneles_actividad_estado(s, clave=""):
    """Mapa de los últimos 14 días y barra de estado de los ítems."""
    datos = actividad(14)
    with panel("mapa" + clave):
        st.markdown('<div class="sub">Últimos 14 días</div>'
                    f'<div class="nota">{sum(n for _, n in datos)} respuestas</div>', unsafe_allow_html=True)
        st.markdown(mapa_actividad(datos), unsafe_allow_html=True)
    with panel("estado" + clave):
        st.markdown('<div class="sub">Estado de tus ítems</div>', unsafe_allow_html=True)
        st.markdown(barra_estados(s["dom"], s["prog"], s["porap"], s["nuevo"])
                    + leyenda(s["dom"], s["prog"], s["porap"], s["nuevo"]), unsafe_allow_html=True)


def pantalla_hoy():
    s = stats_globales()
    izq, der = st.columns([3, 2], gap="large")

    with izq:
        st.markdown(f'<p class="fecha">{fecha_larga(date.today())}</p>', unsafe_allow_html=True)
        if s["hoy"] > 0:
            if s["repasos"] == 0:
                titular = f"Hoy tocan {plural(s['nuevos_hoy'], 'ítem nuevo', 'ítems nuevos')} del test de hoy."
            elif s["nuevos_hoy"] == 0:
                titular = f"Hoy tocan {plural(s['repasos'], 'repaso', 'repasos')}."
            else:
                titular = (f"Hoy tocan {plural(s['repasos'], 'repaso', 'repasos')} "
                           f"y {plural(s['nuevos_hoy'], 'ítem nuevo', 'ítems nuevos')} del test de hoy.")
            st.markdown(f'<h1 class="titular">{titular}</h1>'
                        '<p class="lead">Ítems nuevos: los del test que toca hoy, más los repasos vencidos.</p>',
                        unsafe_allow_html=True)
            with panel("hoy"):
                st.markdown('<div class="sub">Tamaño de la sesión</div>', unsafe_allow_html=True)
                n = st.radio("Tamaño", [10, 20, 30, 50, "Todo"], index=1, horizontal=True,
                             label_visibility="collapsed", key="pill_n_rep")
                n_real = s["hoy"] if n == "Todo" else min(n, s["hoy"])
                if st.button(f"Empezar repaso de {n_real} ítems", type="primary",
                             use_container_width=True, key="go_repaso"):
                    if iniciar(cargar_items_srs_hoy(limite=n_real), "Repaso de hoy"):
                        st.rerun()
                    else:
                        st.warning("No hay ítems disponibles ahora mismo.")
        else:
            st.markdown('<h1 class="titular">Todo al día.</h1>'
                        '<p class="lead">No quedan repasos pendientes para hoy.</p>', unsafe_allow_html=True)
            with panel("hoy"):
                if s["nuevo"]:
                    st.markdown(f'<div class="nota">Hoy no toca test nuevo. '
                                f'Quedan {s["nuevo"]} ítems sin empezar en reserva.</div>', unsafe_allow_html=True)
                st.button("Practicar algo más", use_container_width=True, key="go_practicar_extra",
                          on_click=_ir_a, args=(PAGINAS[1],))

        dom_pct = round(s["dom"] / s["n"] * 100) if s["n"] else 0
        prec = f"{s['precision']:.0f}%" if s["precision"] is not None else "—"
        st.markdown(cifras((s["racha"], dias_racha(s["racha"])), (s["hechas_hoy"], "hechas hoy"),
                           (f"{dom_pct}%", "dominado"), (prec, "precisión")), unsafe_allow_html=True)

    with der:
        paneles_actividad_estado(s)

    st.markdown("### Por bloque")
    filas = ""
    for b in listar_bloques_temas():
        n = sum(t["n_items"] for t in b["temas"])
        dom = sum(t["n_dom"] for t in b["temas"])
        prog = sum(t["n_prog"] for t in b["temas"])
        porap = sum(t["n_porap"] for t in b["temas"])
        nuevo = sum(t["n_nuevo"] for t in b["temas"])
        pct = f"{round(dom / n * 100)}%" if n else "—"
        filas += (f'<div class="fila-bloque"><div><div class="t">{romano(b["numero"])}. {esc(b["nombre"])}</div>'
                  f'<div class="m">{plural(len(b["temas"]), "tema", "temas")}, {plural(n, "ítem", "ítems")}</div></div>'
                  f'<div class="barra">{barra_estados(dom, prog, porap, nuevo, fina=True)}</div>'
                  f'<div class="p">{pct}</div></div>')
    st.markdown(filas, unsafe_allow_html=True)


# ============================================================
# PÁGINA: PRACTICAR
# ============================================================

TIPOS_PRACTICA = {
    "test": "Test",
    "flash": "Flashcards",
    "cloze": "Cloze",
    "mixto": "Mixto",
    "preparado": "Tests preparados",
    "simulacro": "Simulacros",
    "debiles": "Puntos débiles",
}
def tipos_practica():
    """Tipos de Practicar según el selector de exámenes oficiales de Ajustes."""
    tipos = dict(TIPOS_PRACTICA)
    if examenes_activos():
        tipos.update({"examen": "Exámenes oficiales", "supuesto": "Supuestos prácticos"})
    return tipos
DESC_PRACTICA = {
    "examen": "Convocatorias anteriores, en el orden original.",
    "supuesto": "Cada supuesto con su enunciado al lado.",
    "test": "Preguntas tipo oposición del ámbito que elijas.",
    "flash": "Anverso y reverso, y frases con huecos.",
    "cloze": "Frases con huecos para rellenar.",
    "mixto": "Un poco de todo, en orden aleatorio.",
    "preparado": "Tests ya generados en la base de datos.",
    "simulacro": "Cronometrado, sin corrección hasta el final, error −1/3 y blanco sin penalizar.",
    "debiles": "Lo que has fallado o marcado como difícil.",
}


def opciones_ambito():
    """Lista de (etiqueta, ambito) con contenido disponible."""
    bloques = listar_bloques_temas()
    opciones = [("Todo el temario", ("todo", None))]
    for b in bloques:
        if any(t["n_items"] for t in b["temas"]):
            opciones.append((f"Bloque {romano(b['numero'])}: {b['nombre']}", ("bloque", b["id"])))
    for b in bloques:
        for t in b["temas"]:
            if t["n_items"]:
                opciones.append((f"Tema {t['numero']}: {t['titulo']}", ("tema", t["id"])))
    return opciones


# Nombre corto por número global de tema, para las etiquetas de tests preparados.
NOMBRE_CORTO_TEMA = {
    1: "Constitución", 10: "Informática básica", 11: "Periféricos",
    13: "Sistemas operativos", 19: "Java", 30: "TCP/IP",
}
# Desplazamiento del número global al número dentro del bloque.
DESPLAZAMIENTO_BLOQUE = {1: 0, 2: 9, 3: 14, 4: 23}


def etiqueta_scope(scope, test_id=""):
    """Denominación entendible con bloque y tema: «B2-T2 Periféricos»."""
    if not scope:
        return ""
    if scope.startswith("examen-"):
        e = next((x for x in listar_examenes() if x["id"] == scope), None)
        return f"TAI {etiqueta_examen(e['anio'], e['modelo'])}" if e else scope
    m = re.match(r"tema-(\d+)", scope)
    if not m:
        return scope
    numero = int(m.group(1))
    nombre = NOMBRE_CORTO_TEMA.get(numero)
    if not nombre:
        fila = consulta("SELECT titulo FROM temas WHERE id = ?", (scope,))
        titulo = fila[0]["titulo"] if fila else ""
        nombre = re.split(r"[.:]", titulo)[0].strip() if titulo else f"Tema {numero}"
    mi = re.search(r"b(\d)t(\d+)", test_id or "")
    if mi:
        return f"B{mi.group(1)}-T{mi.group(2)} {nombre}"
    for bloque, despl in DESPLAZAMIENTO_BLOQUE.items():
        siguiente = DESPLAZAMIENTO_BLOQUE.get(bloque + 1, 99)
        if despl < numero <= siguiente:
            return f"B{bloque}-T{numero - despl} {nombre}"
    return nombre


def etiqueta_test_preparado(t):
    """«B2-T2 Periféricos · 60 preguntas · 23/12/2026» (Joe, 2026-12-23)."""
    if t.get("nombre"):
        return t["nombre"]
    ambito = etiqueta_scope(t["scope"], t["id"])
    fecha = str(t["fecha_generacion"])[:10]
    try:
        fecha = datetime.strptime(fecha, "%Y-%m-%d").strftime("%d/%m/%Y")
    except ValueError:
        pass
    partes = [p for p in (ambito, f"{t['n_real']} preguntas", fecha) if p]
    return " · ".join(partes)


def bloque_de(bloque_id):
    return (bloque_id or "").split("-")[-1].upper()


def pantalla_practicar():
    cabecera("Practicar", "Elige qué quieres entrenar y cuánto.")
    izq, der = st.columns([2, 3], gap="large")

    with izq:
        tipos = tipos_practica()
        if st.session_state.get("tipo_practica") not in tipos:
            st.session_state["tipo_practica"] = "test"
        tipo = st.radio("Tipo", list(tipos), format_func=tipos.get,
                        key="tipo_practica", label_visibility="collapsed")

    ambitos = opciones_ambito()
    etiquetas = [a[0] for a in ambitos]
    if st.session_state.get("prac_ambito") not in etiquetas:
        st.session_state["prac_ambito"] = etiquetas[0]

    items_fn, titulo, disponibles, ordenado = None, "", 0, False
    with der, panel("lanzador"):
        st.markdown(f'<div class="sub">{tipos[tipo]}</div><div class="nota">{DESC_PRACTICA[tipo]}</div>',
                    unsafe_allow_html=True)
        ambito, dificultad, procedencia = ("todo", None), None, None
        if tipo == "simulacro":
            simulacros = listar_simulacros()
            if not simulacros:
                st.info("Todavía no hay simulacros preparados.")
                return
            mapa = {}
            for t in simulacros:
                nombre = t["nombre"] or etiqueta_test_preparado(t)
                mapa[f"{nombre} · {t['n_real']} preguntas"] = t
            sel = st.selectbox("Simulacro", list(mapa), key="prac_simulacro")
            elegido = mapa[sel]
            n_preg = elegido["n_real"]
            ritmos = {
                f"Ritmo examen · 1,2 min/pregunta ({round(n_preg * 1.2)} min)": 1.2,
                f"Más holgado · 1,5 min/pregunta ({round(n_preg * 1.5)} min)": 1.5,
                f"Con calma · 2 min/pregunta ({round(n_preg * 2)} min)": 2.0,
                f"Exigente · 1 min/pregunta ({n_preg} min)": 1.0,
            }
            ritmo = st.radio("Tiempo", list(ritmos), key="prac_sim_ritmo")
            minutos = n_preg * ritmos[ritmo]
            st.caption("Siempre con tiempo: al llegar a cero se termina y se corrige solo. "
                       "Puedes cambiar respuestas y dejar en blanco hasta terminar.")
            if st.button("Empezar simulacro", type="primary", use_container_width=True,
                         key="go_simulacro"):
                nombre = elegido["nombre"] or etiqueta_test_preparado(elegido)
                if iniciar_simulacro(elegido["id"], nombre, minutos, n_preg):
                    st.rerun()
                st.warning("Ese simulacro no tiene preguntas cargadas.")
            return
        elif tipo == "preparado":
            tests = consulta("""SELECT t.*, (SELECT COUNT(*) FROM test_practica_preguntas tp
                                              JOIN preguntas p ON p.id = tp.pregunta_id
                                              WHERE tp.test_id = t.id) AS n_real
                                FROM tests_practica t
                                WHERE COALESCE(t.scope, '') <> 'simulacro'
                                ORDER BY t.fecha_generacion DESC, t.id DESC""")
            if not tests:
                st.info("Todavía no hay tests preparados.")
                return
            mapa = {}
            for t in tests:
                mapa[etiqueta_test_preparado(t)] = t["id"]
            sel = st.selectbox("Test", list(mapa))
            test_id = mapa[sel]
            banco = next(t["n_real"] for t in tests if t["id"] == test_id)
            disponibles = min(40, banco)
            items_fn = lambda n: cargar_test_preparado(test_id, n)
            titulo, ordenado = "Test preparado", True
            st.caption(f"Se sirven {disponibles} preguntas priorizando no vistas, barajadas; "
                       f"las {banco - disponibles} restantes del banco quedan en reserva.")
        elif tipo == "examen":
            examenes = listar_examenes()
            mapa = {f"TAI {etiqueta_examen(e['anio'], e['modelo'])}": e for e in examenes}
            ex = mapa[st.selectbox("Convocatoria", list(mapa), key="prac_examen")]
            sups = listar_supuestos(ex["id"])
            partes = {f"Parte teórica, {ex['n_teo']} preguntas": ("teorica", None, ex["n_teo"])}
            if ex["n_res"]:
                partes[f"Reserva teórica, {ex['n_res']} preguntas"] = ("reserva", None, ex["n_res"])
            for sp in sups:
                partes[f"{sp['titulo']} (bloque {bloque_de(sp['bloque_id'])}), {sp['n']} preguntas"] = \
                    ("supuesto", sp["id"], sp["n"])
            partes["Examen completo: teórica y supuestos, sin reserva"] = \
                ("completo", None, ex["n_teo"] + sum(sp["n"] for sp in sups))
            parte, ref, disponibles = partes[st.selectbox("Parte", list(partes), key="prac_parte")]
            titulo = f"TAI {etiqueta_examen(ex['anio'], ex['modelo'])}"
            ordenado = True
            if parte in ("teorica", "reserva"):
                items_fn = lambda n: cargar_examen_seccion(ex["id"], parte)
            elif parte == "supuesto":
                items_fn = lambda n: cargar_supuesto(ref)
            else:
                items_fn = lambda n: cargar_examen_completo(ex["id"])
            st.caption("Las preguntas sin verificar también se incluyen.")
        elif tipo == "supuesto":
            sups = listar_supuestos()
            if not sups:
                st.info("Todavía no hay supuestos.")
                return
            mapa = {f"{sp['titulo']}, {etiqueta_examen(sp['anio'], sp['modelo'])}, bloque "
                    f"{bloque_de(sp['bloque_id'])}": sp for sp in sups}
            sp = mapa[st.selectbox("Supuesto", list(mapa), key="prac_supuesto")]
            reserva = st.toggle("Incluir las preguntas de reserva", key="prac_reserva")
            disponibles = sp["n"] + (sp["n_res"] if reserva else 0)
            items_fn = lambda n: cargar_supuesto(sp["id"], reserva)
            titulo, ordenado = sp["titulo"], True
            st.caption("Las preguntas sin verificar también se incluyen.")
        elif tipo == "debiles":
            etiqueta_a = st.selectbox("Ámbito", etiquetas, key="prac_ambito_debiles")
            ambito = dict(ambitos)[etiqueta_a]
            disponibles = contar_debiles(ambito)
            items_fn = lambda n, ambito=ambito: cargar_items_debiles(n, ambito)
            titulo = "Puntos débiles"
            st.caption("Los más fallados salen primero.")
        else:
            etiqueta_a = st.selectbox("Ámbito", etiquetas, key="prac_ambito")
            ambito = dict(ambitos)[etiqueta_a]
            if tipo in ("test", "mixto"):
                if examenes_activos():
                    st.caption("Procedencia de las preguntas")
                    p = st.radio("Procedencia", ["Todas", "De examen", "Elaboradas"], horizontal=True,
                                 label_visibility="collapsed", key="pill_procedencia")
                    procedencia = {"De examen": "examen", "Elaboradas": "elaborada"}.get(p)
                else:
                    procedencia = "elaborada"
                    st.caption("Exámenes oficiales desactivados en Ajustes.")
                d = st.radio("Dificultad", ["Todas", "Baja", "Media", "Alta"], horizontal=True,
                             label_visibility="collapsed", key="pill_dificultad")
                dificultad = None if d == "Todas" else d.lower()
            disponibles = contar_disponibles(tipo, ambito, dificultad, procedencia)
            titulo = tipos[tipo]

            def items_fn(n, tipo=tipo, ambito=ambito, dificultad=dificultad, procedencia=procedencia):
                if tipo == "test":
                    return cargar_tests(ambito, dificultad, n, procedencia)
                if tipo == "flash":
                    return cargar_flashcards(ambito, n)
                if tipo == "cloze":
                    return cargar_flashcards(ambito, n, modo="cloze")
                mezcla = (cargar_tests(ambito, dificultad, n, procedencia) + cargar_flashcards(ambito, n)
                          + cargar_cuadros(ambito, n))
                random.shuffle(mezcla)
                return mezcla[:n]

        if disponibles == 0:
            st.warning("No hay ítems con esos filtros.")
            return

        if ordenado:
            n = disponibles
            if tipo != "preparado":
                st.caption(f"{disponibles} preguntas, en el orden original.")
        else:
            tope = min(50, disponibles)
            if tope > 5:
                n = st.slider("Número de ítems", 5, tope, min(20, tope), 5)
            else:
                n = tope
            st.caption(f"{disponibles} ítems disponibles."
                       + (" Solo preguntas verificadas (se cambia en Ajustes)."
                          if tipo in ("test", "mixto", "debiles") and solo_verificadas() else ""))

        if st.button(f"Empezar con {n} ítems", type="primary", use_container_width=True, key="go_practica"):
            if iniciar(items_fn(n), titulo):
                st.rerun()
            st.warning("No hay ítems con esos filtros.")


# ============================================================
# PÁGINA: TEMARIO
# ============================================================

def fila_tema(t, bloque=None, mx=1.0):
    """Una fila del temario: progreso, peso en examen, fuentes y estado de verificación."""
    datos = []
    if bloque:
        datos.append(f"Bloque {romano(bloque['numero'])}")
    datos.append("temario completo" if t["estado_ingesta"] == "completo" else "solo preguntas de examen")
    if t["n_fuentes"]:
        datos.append(plural(t["n_fuentes"], "fuente", "fuentes"))
    chips = "".join(f"<span>{esc(d)}</span>" for d in datos)
    if t["sin_verif"]:
        chips += f'<span class="aviso">{t["sin_verif"]} sin verificar</span>'

    peso = ""
    if t["n_examenes"]:
        peso = (f'<div class="peso" title="Peso en examen"><div style="width:{(t["media_preg"] or 0) / mx * 100:.0f}%"></div></div>'
                f'<div class="m" style="margin:0 0 .3rem 0">Unas {num(t["media_preg"])} preguntas por examen, '
                f'en {plural(t["n_examenes"], "convocatoria", "convocatorias")}</div>')

    if t["n_items"] == 0:
        meta, barra = "Sin ítems con los filtros actuales", ""
    else:
        pct = round(t["n_dom"] / t["n_items"] * 100)
        meta = (f'{plural(t["n_items"], "ítem", "ítems")}, {pct}% dominado, '
                f'{plural(t["n_hoy"], "repaso", "repasos")} para hoy, {t["n_nuevo"]} nuevos')
        barra = barra_estados(t["n_dom"], t["n_prog"], t["n_porap"], t["n_nuevo"], fina=True)

    c1, c2 = st.columns([5, 1.4], vertical_alignment="center")
    with c1:
        st.markdown(
            f'<div class="tema {"vacio" if t["n_items"] == 0 else ""}">'
            f'<div class="t"><b>{t["numero"]}</b>{esc(t["titulo"])}</div>'
            f'<div class="m">{esc(meta)}</div>{peso}{barra}'
            f'<div class="chips">{chips}</div></div>', unsafe_allow_html=True)
    with c2:
        if t["n_items"]:
            st.button("Practicar", key=f"prac_{t['id']}", use_container_width=True,
                      on_click=_ir_a, args=(PAGINAS[1],),
                      kwargs={"tipo_practica": "mixto",
                              "prac_ambito": f"Tema {t['numero']}: {t['titulo']}"})


def pantalla_temario():
    cabecera("Temario", "Tu progreso tema a tema.")
    st.caption("Ordenar por")
    orden = st.radio("Orden", ["Temario", "Peso en examen"], horizontal=True,
                     label_visibility="collapsed", key="pill_orden_temario")
    bloques = listar_bloques_temas()
    todos = [(t, b) for b in bloques for t in b["temas"]]
    mx = max((t["media_preg"] or 0 for t, _ in todos), default=1) or 1
    if orden == "Peso en examen":
        st.caption("Media de preguntas por examen en las convocatorias cargadas: dónde se juega más puntuación.")
        for t, b in sorted(todos, key=lambda x: (-(x[0]["media_preg"] or 0), x[0]["numero"])):
            fila_tema(t, b, mx)
        return
    for b in bloques:
        st.markdown(
            f'<div class="bloque"><span class="n">{romano(b["numero"])}</span>'
            f'<span class="t">{esc(b["nombre"])}</span></div>'
            f'<div class="nota" style="margin-bottom:.4rem">{esc(b["descripcion"] or "")}</div>',
            unsafe_allow_html=True)
        for t in b["temas"]:
            fila_tema(t, None, mx)


# ============================================================
# PÁGINA: PUNTOS DÉBILES (fallos y lagunas)
# ============================================================


def _fallos(hoy=False):
    """Fallos (otra_vez) por concepto desde el historial SRS; los de examen
    oficial (origen nulo) solo salen con el selector de Ajustes encendido."""
    cond = "AND h.fecha = date('now', 'localtime')" if hoy else ""
    filas = consulta(f"""
        SELECT i.concepto_id, c.nombre AS concepto, t.numero AS tema_numero,
               t.titulo AS tema_titulo, i.tipo, i.item_key,
               COUNT(*) AS veces, MAX(h.fecha) AS ultima,
               SUM(i.veces_fallada) AS falladas, SUM(i.veces_acertada) AS acertadas,
               MIN(i.due) AS due
        FROM srs_historial h
        JOIN srs_items i ON i.item_key = h.item_key
        LEFT JOIN conceptos c ON c.id = i.concepto_id
        LEFT JOIN temas t ON t.id = i.tema_id
        WHERE h.respuesta = 'otra_vez' {cond}
        GROUP BY i.concepto_id, i.tema_id
        ORDER BY veces DESC, ultima DESC""")
    preguntas = {q["id"]: q for q in consulta(
        "SELECT id, enunciado, explicacion, color, origen FROM preguntas")}
    salida = []
    for f in filas:
        q = preguntas.get(str(f["item_key"]).rsplit(":", 1)[-1]) if f["tipo"] == "test" else None
        if q is not None and not q.get("origen") and not examenes_activos():
            continue  # examen oficial: fuera con el selector de Ajustes apagado
        f = dict(f)
        f["enunciado"] = (q or {}).get("enunciado")
        f["explicacion"] = (q or {}).get("explicacion")
        f["color"] = (q or {}).get("color")
        salida.append(f)
    return salida


def _formatear_explicacion(texto):
    """Explicación de una pregunta con formato: cada opción A-D en su línea
    (la correcta resaltada) y la trampa aparte, en vez de un bloque corrido
    (Joe, 2027-01-01: «Les falta formato»).

    Conservador: solo se parte en opciones si el patrón es limpio (letras sin
    repetir); si la explicación cita opciones en prosa («A) y C) atribuyen…,
    y A) y B) le asignan…») se deja como párrafo, que es como se lee bien.
    """
    texto = (texto or "").strip()
    if texto in ("", "{}", "[]", "None"):
        return ('<p style="margin:8px 0">Sin explicación registrada todavía: '
                'la corrección ampliada llega en el resumen de fallos de la noche.</p>')
    trampa = ""
    m = re.search(r"\bTrampa(?: principal)?\s*:\s*", texto)
    if m:
        trampa = texto[m.end():].strip()
        texto = texto[:m.start()].strip()
        # Formato simulacro: «…caen en la trampa: X. Trampa: X.» repite X;
        # se quita la repetición del cuerpo y queda solo el bloque de trampa.
        if trampa and trampa in texto:
            texto = re.sub(r"\s*Las opciones [^.]*caen en la trampa:\s*" + re.escape(trampa),
                           "", texto).strip()
            if trampa in texto:
                texto = texto.replace(trampa, "").strip(" .")
                if texto:
                    texto += "."
    marcas = list(re.finditer(r"(?:^|(?<=\s))([A-D])\)\s+", texto))
    letras = [marca.group(1) for marca in marcas]
    opciones = []
    intro = ""
    if len(marcas) >= 3 and len(set(letras)) == len(letras):
        candidatas = []
        for i, marca in enumerate(marcas):
            fin = marcas[i + 1].start() if i + 1 < len(marcas) else len(texto)
            candidatas.append((marca.group(1), texto[marca.end():fin].strip()))
        # Opciones agrupadas en prosa («A) y D) describen…, y B) acierta…»):
        # partirlas deja filas «A · y». Esas se quedan como párrafo.
        agrupada = any(marca.start() >= 2 and texto[marca.start() - 2:marca.start()] == "y "
                       for marca in marcas)
        rota = any(not cuerpo or cuerpo == "y" or cuerpo.endswith((", y", " y"))
                   for _, cuerpo in candidatas)
        if not agrupada and not rota:
            intro = texto[:marcas[0].start()].strip()
            opciones = candidatas
    elif len(marcas) == 1 and marcas[0].start() == 0:
        # «B) es correcta: …. La A …. La C …. La D ….»: también es lista.
        resto = texto[marcas[0].end():]
        trozos = re.split(r"(?<=\. )La ([A-D]) ", resto)
        if len(trozos) >= 5:
            opciones.append((letras[0], trozos[0].strip()))
            for i in range(1, len(trozos) - 1, 2):
                opciones.append((trozos[i], trozos[i + 1].strip()))
    partes = []
    if opciones:
        if intro:
            partes.append(f'<p style="margin:8px 0">{esc(intro)}</p>')
        items = ""
        for letra, cuerpo in sorted(opciones):
            clase = " correcta" if re.match(r"es correcta\b", cuerpo, re.IGNORECASE) else ""
            items += (f'<li class="opcion{clase}"><b class="letra">{letra}</b>'
                      f'<span>{esc(cuerpo)}</span></li>')
        partes.append(f'<ul class="expl-opciones">{items}</ul>')
    elif texto:
        partes.append(f'<p style="margin:8px 0">{esc(texto)}</p>')
    if trampa:
        partes.append(f'<div class="trampa"><b>Trampa principal:</b> {esc(trampa)}</div>')
    return "".join(partes)


def _tarjeta_fallo(f, hoy=False):
    color = (f.get("color") or "").lower()
    borde = ("#F9CE3F" if color == "naranja"
             else "#7FB0E0" if color == "azul"
             else "var(--border)")
    nombre = f.get("concepto") or f.get("concepto_id") or "Sin concepto"
    tema = f'Tema {f["tema_numero"]} · {f["tema_titulo"]}' if f.get("tema_numero") else ""
    marca = f'● {color} · ' if color in ("naranja", "azul") else ""
    veces = f'{f["veces"]} {"vez hoy" if hoy and f["veces"] == 1 else "veces hoy" if hoy else "fallos"}'
    cuerpo = ""
    if f.get("enunciado"):
        cuerpo += f'<p class="pregunta"><b>Pregunta:</b> {esc(f["enunciado"])}</p>'
    if f.get("explicacion"):
        cuerpo += _formatear_explicacion(f["explicacion"])
    else:
        cuerpo += ('<p style="margin:8px 0">Sin explicación registrada todavía: '
                   'la corrección ampliada llega en el resumen de fallos de la noche.</p>')
    st.markdown(
        f'<div class="tarjeta-fallo" style="--borde-fallo:{borde}">'
        f'<div style="font-size:.85rem;font-weight:700;text-transform:uppercase">{esc(nombre)} '
        f'<span style="font-weight:400;text-transform:none">{marca}{veces} · '
        f'último fallo {esc(f.get("ultima") or "")} · retesteo {esc(f.get("due") or "")}</span></div>'
        f'<div class="meta">{esc(tema)}</div>{cuerpo}</div>',
        unsafe_allow_html=True)


def pantalla_puntos_debiles():
    cabecera("Puntos débiles", "Tus fallos y lagunas, para el resumen antes de dormir.")
    hoy = _fallos(hoy=True)
    todos = _fallos()
    cifras_hoy = consulta("""SELECT respuesta, COUNT(*) AS n FROM srs_historial
                             WHERE fecha = date('now', 'localtime') GROUP BY respuesta""")
    bien = next((c["n"] for c in cifras_hoy if c["respuesta"] == "bien"), 0)
    otra = next((c["n"] for c in cifras_hoy if c["respuesta"] == "otra_vez"), 0)
    st.markdown(
        f'<div class="cifras"><div><b>{bien}</b><span>bien hoy</span></div>'
        f'<div><b>{otra}</b><span>otra vez hoy</span></div>'
        f'<div><b>{len(todos)}</b><span>conceptos débiles</span></div></div>',
        unsafe_allow_html=True)
    tab_h, tab_t = st.tabs(["Fallos de hoy", "Puntos débiles"])

    with tab_h:
        if not hoy:
            st.info("Hoy no hay fallos todavía. El resumen de la noche llega por correo a las 21:10.")
        for f in hoy:
            _tarjeta_fallo(f, hoy=True)

    with tab_t:
        if not todos:
            st.info("Sin puntos débiles registrados todavía.")
        for f in todos[:60]:
            _tarjeta_fallo(f)
        if len(todos) > 60:
            st.caption(f"Y {len(todos) - 60} conceptos más, ordenados por número de fallos.")


# ============================================================
# PÁGINA: PROGRESO
# ============================================================

def pantalla_progreso():
    s = stats_globales()
    cabecera("Progreso", "Constancia, precisión y puntos débiles.")

    prec = f"{s['precision']:.0f}%" if s["precision"] is not None else "—"
    st.markdown(cifras((s["racha"], dias_racha(s["racha"])), (s["n"], "ítems en total"),
                       (s["dom"], "dominados"), (prec, "precisión")), unsafe_allow_html=True)

    izq, der = st.columns([2, 3], gap="large")
    with izq:
        paneles_actividad_estado(s, "_p")

    with der:
        st.markdown('<h3 style="margin-top:0 !important">Puntos débiles</h3>', unsafe_allow_html=True)
        filas = consulta(f"""
            SELECT s.item_key, s.veces_fallada, s.veces_acertada {SRS_FROM}
            WHERE s.veces_fallada > 0 {srs_filtro()} ORDER BY s.veces_fallada DESC LIMIT 8""")
        conteo = {f["item_key"]: f for f in filas}
        debiles = [(conteo[i["item_key"]], i) for i in resolver_items(list(conteo))]
        if not debiles:
            st.markdown('<p class="lead">Todavía no hay fallos registrados.</p>', unsafe_allow_html=True)
        else:
            for f, i in debiles:
                q, a = resumen_item(i)
                st.markdown(
                    f'<div class="fallo"><div class="t">{esc(q)}</div>'
                    f'<div class="m"><b>{esc(a)}</b>. Fallada {f["veces_fallada"]} '
                    f'{"vez" if f["veces_fallada"] == 1 else "veces"}, acertada {f["veces_acertada"]}.</div></div>',
                    unsafe_allow_html=True)
            st.write("")
            st.button("Practicar mis puntos débiles", type="primary", use_container_width=True,
                      key="go_debiles", on_click=_ir_a, args=(PAGINAS[1],), kwargs={"tipo_practica": "debiles"})


# ============================================================
# BARRA SUPERIOR
# ============================================================

def barra_superior(en_sesion=False):
    with st.container(key="topbar"):
        c1, c2, c3 = st.columns([2.3, 6, 1.5], vertical_alignment="center")
        with c1:
            st.markdown('<div class="marca"><b>TAI</b><span>Oposición</span></div>', unsafe_allow_html=True)
        with c2:
            if en_sesion:
                st.markdown(f'<div class="sesion-titulo">{esc(st.session_state.get("titulo_sesion", ""))}</div>',
                            unsafe_allow_html=True)
            else:
                with st.container(key="nav"):
                    st.radio("Navegación", PAGINAS, key="pagina", horizontal=True,
                             label_visibility="collapsed", on_change=_nav_cambiada)
        with c3:
            with st.popover("Ajustes", use_container_width=True, key="ajustes"):
                st.toggle("Modo oscuro", key="oscuro")
                st.toggle("Solo preguntas verificadas", key="solo_verif",
                          help="Oculta del repaso y de la práctica libre las preguntas sin verificar. "
                               "Los exámenes y supuestos oficiales las incluyen siempre.")
                st.toggle("Parar al fallar", key="parar_al_fallar",
                          help="Tras un fallo se queda en pantalla con la explicación y el tema a repasar. "
                               "Desactivado, la sesión avanza sola y los fallos salen al final con su explicación.")
                st.toggle("Exámenes oficiales", key="examenes_oficiales",
                          help="Desactivado, los exámenes oficiales quedan a cero: sin repasos ni "
                               "prácticas de examen. Activado, aparecen Exámenes oficiales y "
                               "Supuestos prácticos en Practicar y entran en repasos y práctica.")
                st.caption("Ítems nuevos: los del test que toca cada día, más repasos vencidos. "
                           + ("Exámenes oficiales activados." if examenes_activos()
                              else "Exámenes oficiales desactivados."))
                st.caption(f"Versión 0.6. Base de datos: {nombre_bd()}")


# ============================================================
# MAIN
# ============================================================

def tema_inicial():
    """Primer arranque: respeta el tema del navegador si Streamlit lo expone."""
    if "oscuro" in st.session_state:
        return
    oscuro = False
    try:
        oscuro = st.context.theme.type == "dark"
    except Exception:
        pass
    st.session_state["oscuro"] = oscuro


def main():
    # Con Turso configurado no se exige SQLite local; sin Turso, get_conn()
    # exige la BD local y no crea una vacía (revisión 2026-12-23).
    try:
        get_conn()
        asegurar_esquema()
    except Exception as exc:
        st.error(f"Error al inicializar la base de datos: {exc}")
        st.stop()

    ss = st.session_state
    tema_inicial()
    # La navegación no se dibuja durante una sesión; se recuerda aparte para no perder la página.
    if ss.get("pagina") not in PAGINAS:
        ss["pagina"] = ss.get("_pagina", PAGINAS[0])
    ss.setdefault("solo_verif", True)

    modo = ss.get("modo")
    barra_superior(en_sesion=modo in ("sesion", "resumen", "simulacro", "simulacro_resumen"))
    ss["_pagina"] = ss["pagina"]
    inyectar_tema()

    if modo == "sesion":
        pantalla_sesion()
    elif modo == "resumen":
        pantalla_resumen()
    elif modo == "simulacro":
        pantalla_simulacro()
    elif modo == "simulacro_resumen":
        pantalla_simulacro_resumen()
    else:
        {
            PAGINAS[0]: pantalla_hoy,
            PAGINAS[1]: pantalla_practicar,
            PAGINAS[2]: pantalla_temario,
            PAGINAS[3]: pantalla_puntos_debiles,
            PAGINAS[4]: pantalla_progreso,
        }[ss["pagina"]]()


if __name__ == "__main__":
    main()
