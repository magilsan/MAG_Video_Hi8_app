"""Tests del manual (hi8_manual.py): pestaña Ayuda y página HTML."""
import re

import hi8_manual as manual


def test_enlaces_del_indice_funcionan_en_la_pagina_html():
    texto = manual.manual_text()
    html = manual.to_html(texto)
    ids = set(re.findall(r'id="([^"]+)"', html))
    enlaces = re.findall(r"\]\(#([^)]+)\)", texto)
    assert enlaces, "el manual debería tener índice"
    assert [e for e in enlaces if e not in ids] == []


def test_pagina_html_completa():
    html = manual.to_html(manual.manual_text())
    assert html.startswith("<!doctype html>")
    assert "<title>📼 MAG-Restauración Hi8 · Manual de uso</title>" in html
    assert "<table>" in html                     # las tablas se convierten


def test_secciones_para_la_pestaña_ayuda():
    intro, secciones = manual.sections()
    titulos = [t for t, _ in secciones]
    assert intro.startswith("# ")
    assert "Índice" not in titulos               # el índice no sirve dentro de la app
    assert all(re.match(r"\d+\. ", t) for t in titulos)
    assert not any("](#" in cuerpo for _, cuerpo in secciones)   # enlaces internos -> negrita


def test_slug_como_github():
    assert manual.slug("3. Primeros pasos: tu primera cinta") == "3-primeros-pasos-tu-primera-cinta"
    assert manual.slug("1. Instalación") == "1-instalación"
