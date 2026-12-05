#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
«Lámpara viva»: el libro y el cómic para leer en la web.

    py tools/lampara_viva.py          -> regenera el libro por capítulos y el visor del cómic

Cómo funciona:
  · El texto sale directamente del EPUB que se descarga
    (lampara-viva/lampara-viva.epub). Si se corrige el libro, basta con
    sustituir ese archivo y volver a ejecutar el script.
  · Escribe en lampara-viva/:
        libro.html                 índice del libro
        prologo.html, capitulo-01.html … capitulo-15.html, epilogo.html,
        nota-historica.html        un capítulo por página
        comic.html                 visor del cómic (páginas en lampara-viva/comic/)
  · Todas llevan el mismo menú, pie y etiquetas que el resto del sitio (los
    toma de sincronizar.py), y sincronizar.py llama a este script al terminar.
  · Los estilos propios están en lampara-viva/lampara-viva.css y el visor en
    lampara-viva/visor-comic.js.

Páginas del cómic: son las imágenes del PDF convertidas a WebP
(lampara-viva/comic/pagina-01.webp …). Si cambia el PDF, hay que rehacerlas.
"""

import html as htmlmod
import json
import re
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sincronizar as sinc  # noqa: E402
from voz_del_pastor import subir_un_nivel  # noqa: E402

RAIZ = sinc.RAIZ
CARPETA = RAIZ / "lampara-viva"
EPUB = CARPETA / "lampara-viva.epub"
PDF = "lampara-viva-comic.pdf"
HUB = "lampara-viva.html"
COMIC_DIR = CARPETA / "comic"

TITULO = "Lámpara viva"
SUBTITULO = "La vida de santa Lucía"
SUB_MIN = "la vida de santa Lucía"
AUTOR = "Mateo Vigil"

# Nombre del archivo del EPUB -> nombre de la página web
NOMBRES = {"prologo": "prologo", "epilogo": "epilogo", "nota_historica": "nota-historica"}


def esc(texto):
    return htmlmod.escape(texto, quote=True)


def texto_plano(fragmento):
    t = re.sub(r"<br\s*/?>", " · ", fragmento)
    return htmlmod.unescape(re.sub(r"<[^>]+>", "", t)).strip()


# ─────────────────────────────────────────────────────────────
#  Lectura del EPUB
# ─────────────────────────────────────────────────────────────

def leer_epub():
    """Devuelve (capítulos, créditos). Cada capítulo: dict con nombre, titulo,
    lugar, parte, parrafos (HTML ya limpio)."""
    with zipfile.ZipFile(EPUB) as z:
        opf_ruta = re.search(r'full-path="([^"]+)"', z.read("META-INF/container.xml").decode()).group(1)
        base = opf_ruta.rsplit("/", 1)[0] + "/" if "/" in opf_ruta else ""
        opf = z.read(opf_ruta).decode("utf-8")
        rutas = dict(re.findall(r'<item id="([^"]+)" href="([^"]+)"', opf))
        orden = re.findall(r'<itemref idref="([^"]+)"', opf)

        capitulos, creditos, parte = [], [], None
        for idref in orden:
            ruta = rutas.get(idref, "")
            if not ruta.endswith(".xhtml") or idref in ("cover", "titlepage", "nav"):
                continue
            cuerpo = z.read(base + ruta).decode("utf-8")
            cuerpo = cuerpo[cuerpo.index("<body"):]

            if idref == "copyright":
                creditos = [texto_plano(p) for p in re.findall(r"<p[^>]*>(.*?)</p>", cuerpo, re.DOTALL)]
                continue

            m = re.search(r'<h1 class="part-title">(.*?)</h1>\s*<p class="part-subtitle">(.*?)</p>', cuerpo, re.DOTALL)
            if m:
                parte = (texto_plano(m.group(1)).capitalize(), texto_plano(m.group(2)))
                continue

            titulo = re.search(r'<h2 class="chapter-title">(.*?)</h2>', cuerpo, re.DOTALL).group(1)
            lugar = re.search(r'<p class="chapter-meta">(.*?)</p>', cuerpo, re.DOTALL)

            parrafos = []
            for clase, contenido in re.findall(r'<p(?: class="([^"]*)")?>(.*?)</p>', cuerpo, re.DOTALL):
                contenido = re.sub(r"<br\s*/>", "<br>", contenido.strip())
                if clase == "chapter-meta":
                    continue
                if clase == "scene-break":
                    parrafos.append('<p class="lv-escena" aria-hidden="true">* * *</p>')
                elif clase == "signature":
                    parrafos.append('<p class="lv-firma">{}</p>'.format(contenido))
                else:
                    parrafos.append("<p>{}</p>".format(contenido))

            m = re.match(r"cap(\d+)$", idref)
            nombre = "capitulo-{:02d}".format(int(m.group(1))) if m else NOMBRES.get(idref, idref)
            if idref in ("epilogo", "nota_historica"):
                parte_cap = ("Final", "")
            elif m:
                parte_cap = parte
            else:
                parte_cap = None
            capitulos.append({
                "nombre": nombre,
                "titulo": texto_plano(titulo).replace(" · ", ": "),
                "lugar": texto_plano(lugar.group(1)) if lugar else "",
                "parte": parte_cap,
                "parrafos": parrafos,
            })
    return capitulos, creditos


# ─────────────────────────────────────────────────────────────
#  Piezas comunes
# ─────────────────────────────────────────────────────────────

def cabeza(cfg, pagina, meta):
    head = sinc.construir_head(cfg, "lampara-viva/" + pagina, meta, False)
    head = subir_un_nivel(head).replace(
        '<script>window.__vSitio', "<script>window.__raiz='../';</script>\n    <script>window.__vSitio", 1)
    return head + '\n    <link rel="stylesheet" href="lampara-viva.css?v={}">'.format(cfg.get("version", 1))


def migas(*pasos):
    """pasos: (texto, enlace) … el último sin enlace."""
    filas = ['        <li><a href="../index.html">Inicio</a></li>',
             '        <li><a href="../nosotros.html">Nosotros</a></li>',
             '        <li><a href="../{}">{}</a></li>'.format(HUB, TITULO)]
    for texto, enlace in pasos:
        if enlace:
            filas.append('        <li><a href="{}">{}</a></li>'.format(enlace, esc(texto)))
        else:
            filas.append('        <li><span aria-current="page">{}</span></li>'.format(esc(texto)))
    return ('<nav class="migas" aria-label="Ruta de navegación">\n    <ol>\n'
            + "\n".join(filas) + "\n    </ol>\n</nav>")


def documento(cfg, nav_tpl, pie_tpl, pagina, meta, cuerpo, script=""):
    nav = subir_un_nivel(sinc.construir_nav(nav_tpl, HUB))
    pie = subir_un_nivel(sinc.construir_footer(pie_tpl, cfg))
    return """<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <!-- Generado por tools/lampara_viva.py — no editar a mano -->
    {head}
</head>
<body>
{nav}

<main id="contenido">
{cuerpo}
</main>

{pie}
{script}
</body>
</html>
""".format(head=cabeza(cfg, pagina, meta), nav=nav, cuerpo=cuerpo, pie=pie, script=script)


# ─────────────────────────────────────────────────────────────
#  Libro
# ─────────────────────────────────────────────────────────────

SCRIPT_CAPITULO = """<script>
/* Recuerda el capítulo para «Continuar donde lo dejaste» */
(function () {
    try {
        localStorage.setItem('lv-libro', JSON.stringify({ p: %s, t: %s }));
        var leidos = JSON.parse(localStorage.getItem('lv-libro-leidos') || '[]');
        if (leidos.indexOf(%s) < 0) { leidos.push(%s); localStorage.setItem('lv-libro-leidos', JSON.stringify(leidos)); }
    } catch (e) { /* modo privado */ }
})();
</script>"""

SCRIPT_INDICE = """<script>
(function () {
    try {
        var ultimo = JSON.parse(localStorage.getItem('lv-libro') || 'null');
        var leidos = JSON.parse(localStorage.getItem('lv-libro-leidos') || '[]');
        if (ultimo && ultimo.p) {
            var caja = document.getElementById('lv-continuar');
            caja.querySelector('a').href = ultimo.p;
            caja.querySelector('strong').textContent = ultimo.t;
            caja.hidden = false;
        }
        document.querySelectorAll('.lv-indice a').forEach(function (a) {
            if (leidos.indexOf(a.getAttribute('href')) >= 0) a.classList.add('lv-leido');
        });
    } catch (e) { /* modo privado */ }
})();
</script>"""


def pagina_capitulo(cfg, nav_tpl, pie_tpl, cap, anterior, siguiente):
    archivo = cap["nombre"] + ".html"
    if cap["parte"] and cap["parte"][0] != "Final":
        antetitulo = "{} · {}".format(*cap["parte"])
    else:
        antetitulo = TITULO
    meta = {
        "titulo": "{} | {} | Parroquia Santa Lucía".format(cap["titulo"], TITULO),
        "desc": "«{}», de «{}. {}», novela de {}. Léela gratis en la web de la Parroquia Santa Lucía.".format(
            cap["titulo"], TITULO, SUBTITULO, AUTOR),
        "imagen": "lampara-viva/lampara-viva-og.webp",
    }

    vecinas = []
    if anterior:
        vecinas.append('<a class="voz-vecina voz-vecina-ant" href="{}.html"><small>← Anterior</small>{}</a>'
                       .format(anterior["nombre"], esc(anterior["titulo"])))
    else:
        vecinas.append('<a class="voz-vecina voz-vecina-ant" href="libro.html"><small>← Volver</small>Índice del libro</a>')
    if siguiente:
        vecinas.append('<a class="voz-vecina voz-vecina-sig" href="{}.html"><small>Siguiente →</small>{}</a>'
                       .format(siguiente["nombre"], esc(siguiente["titulo"])))
    else:
        vecinas.append('<a class="voz-vecina voz-vecina-sig" href="comic.html"><small>Fin del libro →</small>Leer el cómic</a>')

    lugar = '\n            <p class="voz-resumen">{}</p>'.format(esc(cap["lugar"])) if cap["lugar"] else ""
    cuerpo = """{migas}

    <article class="voz-articulo">
        <header class="voz-cabecera">
            <p class="voz-fecha">{ante}</p>
            <h1>{titulo}</h1>{lugar}
        </header>

        <div class="voz-cuerpo">
            {parrafos}
        </div>

        <nav class="voz-vecinas" aria-label="Otros capítulos">
            {vecinas}
        </nav>
        <p class="voz-volver"><a href="libro.html">Índice del libro</a> · <a href="../{hub}">Descargar el libro</a></p>
    </article>""".format(migas=migas(("Libro", "libro.html"), (cap["titulo"], None)),
                         ante=esc(antetitulo), titulo=esc(cap["titulo"]), lugar=lugar,
                         parrafos="\n            ".join(cap["parrafos"]),
                         vecinas="\n            ".join(vecinas), hub=HUB)
    j = json.dumps(archivo)
    script = SCRIPT_CAPITULO % (j, json.dumps(cap["titulo"], ensure_ascii=False), j, j)
    return archivo, documento(cfg, nav_tpl, pie_tpl, archivo, meta, cuerpo, script)


def pagina_indice(cfg, nav_tpl, pie_tpl, capitulos, creditos):
    grupos, actual = [], None
    for cap in capitulos:
        clave = cap["parte"] or ("Para empezar", "")
        if clave != actual:
            grupos.append((clave, []))
            actual = clave
        grupos[-1][1].append(cap)

    bloques = []
    for (nombre, sub), caps in grupos:
        titulo = esc(nombre) + (" <small>· {}</small>".format(esc(sub)) if sub else "")
        filas = "\n".join(
            '            <li><a href="{}.html">{}{}</a></li>'.format(
                c["nombre"], esc(c["titulo"]),
                " <small>{}</small>".format(esc(c["lugar"])) if c["lugar"] else "")
            for c in caps)
        bloques.append("        <h2>{}</h2>\n        <ol>\n{}\n        </ol>".format(titulo, filas))

    # Los créditos del EPUB, menos la primera línea (es el título)
    lineas_creditos = "\n".join("            <p>{}</p>".format(esc(c)) for c in creditos[1:] if c)

    cuerpo = """{migas}

    <article class="voz-articulo">
        <header class="voz-cabecera">
            <p class="voz-fecha">Novela · {autor}</p>
            <h1>{titulo}</h1>
            <p class="voz-resumen">{sub}</p>
        </header>

        <div class="lv-continuar" id="lv-continuar" hidden>
            <p>Te quedaste en <strong></strong></p>
            <a class="lv-leer" href="prologo.html">Continuar leyendo &rarr;</a>
        </div>

        <div class="lv-indice">
{bloques}
        </div>

        <p class="voz-volver"><a class="lv-leer" href="prologo.html">Empezar por el prólogo &rarr;</a></p>

        <div class="lv-creditos">
{creditos}
            <p><a href="../{hub}">Descargar el libro para Kindle</a></p>
        </div>
    </article>""".format(migas=migas(("Libro", None)), autor=esc(AUTOR), titulo=esc(TITULO),
                         sub=esc(SUBTITULO), bloques="\n".join(bloques), creditos=lineas_creditos, hub=HUB)
    meta = {
        "titulo": "Leer «{}» online | Parroquia Santa Lucía".format(TITULO),
        "desc": "Lee gratis en la web «{}», {}: una novela de {} en {} capítulos que sigue las antiguas actas de su martirio.".format(
            TITULO, SUB_MIN, AUTOR, sum(1 for c in capitulos if c["nombre"].startswith("capitulo"))),
        "imagen": "lampara-viva/lampara-viva-og.webp",
    }
    return "libro.html", documento(cfg, nav_tpl, pie_tpl, "libro.html", meta, cuerpo, SCRIPT_INDICE)


# ─────────────────────────────────────────────────────────────
#  Cómic
# ─────────────────────────────────────────────────────────────

def pagina_comic(cfg, nav_tpl, pie_tpl):
    paginas = sorted(COMIC_DIR.glob("pagina-*.webp"))
    total = len(paginas)
    v = cfg.get("version", 1)
    cuerpo = """{migas}

<header class="lv-cabecera">
    <p class="voz-fecha">Cómic · {total} páginas</p>
    <h1>{titulo}</h1>
    <p>{sub}, en viñetas.</p>
</header>

<section class="lv-visor" aria-label="Visor del cómic">
    <div class="lv-escenario" id="lv-escenario" data-paginas="{total}" data-prefijo="comic/pagina-">
        <div class="lv-hoja">
            <img src="comic/pagina-01.webp" alt="Página 1 de {total} del cómic {titulo}" width="1087" height="1447" fetchpriority="high">
        </div>
        <button type="button" class="lv-flecha lv-flecha-ant" data-lv="anterior" aria-label="Página anterior">&lsaquo;</button>
        <button type="button" class="lv-flecha lv-flecha-sig" data-lv="siguiente" aria-label="Página siguiente">&rsaquo;</button>
    </div>

    <div class="lv-barra">
        <button type="button" class="lv-boton" data-lv="anterior" aria-label="Página anterior">&larr;<span class="lv-texto-largo"> Anterior</span></button>
        <span class="lv-contador" aria-live="polite">1 / {total}</span>
        <button type="button" class="lv-boton" data-lv="siguiente" aria-label="Página siguiente"><span class="lv-texto-largo">Siguiente </span>&rarr;</button>
        <button type="button" class="lv-boton" data-lv="menos" aria-label="Reducir">&minus;</button>
        <button type="button" class="lv-boton" data-lv="mas" aria-label="Ampliar">+</button>
        <button type="button" class="lv-boton" data-lv="pantalla" aria-pressed="false">&#x26F6;<span class="lv-texto-largo"> Pantalla completa</span></button>
    </div>
    <p class="lv-ayuda">Para leer los bocadillos: pellizca con dos dedos o toca dos veces la viñeta. En el ordenador, doble clic o los botones + y &minus;.</p>
</section>

<noscript>
    <p class="entradilla entradilla-centrada" style="margin-top: 2rem;">Para hojear el cómic en la web hace falta JavaScript. Puedes <a href="{pdf}" download>descargarlo en PDF</a>.</p>
</noscript>

<section class="contenedor lv-tras-visor">
    <p class="entradilla entradilla-centrada">¿Prefieres tenerlo en tu móvil o imprimirlo? Descarga el PDF, o lee la historia completa en la novela.</p>
    <div class="lv-acciones">
        <a class="lv-leer" href="libro.html">Leer el libro &rarr;</a>
        <a class="btn-secundario" href="{pdf}" download="Lampara-viva-comic.pdf">Descargar el cómic (PDF) &darr;</a>
    </div>
</section>""".format(migas=migas(("Cómic", None)), total=total, titulo=esc(TITULO), sub=esc(SUBTITULO), pdf=PDF)
    meta = {
        "titulo": "Leer el cómic «{}» online | Parroquia Santa Lucía".format(TITULO),
        "desc": "Hojea gratis en la web el cómic «{}», {}, en {} páginas a todo color. Con zoom para leer cada viñeta.".format(
            TITULO, SUB_MIN, total),
        "imagen": "lampara-viva/lampara-viva-og.webp",
    }
    script = '<script src="visor-comic.js?v={}" defer></script>'.format(v)
    return "comic.html", documento(cfg, nav_tpl, pie_tpl, "comic.html", meta, cuerpo, script)


# ─────────────────────────────────────────────────────────────
#  Generación
# ─────────────────────────────────────────────────────────────

def generar(cfg=None, paginas=None, nav_tpl=None, pie_tpl=None):
    cfg = cfg or sinc.cargar_json(sinc.TOOLS / "config.json")
    nav_tpl = nav_tpl or (sinc.PARTIALS / "nav.html").read_text(encoding="utf-8").strip()
    pie_tpl = pie_tpl or (sinc.PARTIALS / "footer.html").read_text(encoding="utf-8").strip()
    if not EPUB.exists():
        return 0, 0

    capitulos, creditos = leer_epub()
    salidas = [pagina_indice(cfg, nav_tpl, pie_tpl, capitulos, creditos)]
    for i, cap in enumerate(capitulos):
        anterior = capitulos[i - 1] if i > 0 else None
        siguiente = capitulos[i + 1] if i + 1 < len(capitulos) else None
        salidas.append(pagina_capitulo(cfg, nav_tpl, pie_tpl, cap, anterior, siguiente))
    if COMIC_DIR.exists():
        salidas.append(pagina_comic(cfg, nav_tpl, pie_tpl))

    escritas = 0
    for archivo, contenido in salidas:
        ruta = CARPETA / archivo
        if not ruta.exists() or ruta.read_text(encoding="utf-8") != contenido:
            ruta.write_text(contenido, encoding="utf-8", newline="\n")
            escritas += 1

    # sitemap: sincronizar.py lo regenera sin estas páginas; se añaden aquí
    sitemap = RAIZ / "sitemap.xml"
    if sitemap.exists():
        dominio = cfg["sitio"]["dominio"]
        xml = sitemap.read_text(encoding="utf-8")
        xml = re.sub(r"   <url>\n      <loc>[^<]*/lampara-viva/[^<]*</loc>.*?</url>\n", "", xml, flags=re.DOTALL)
        filas = "".join(
            "   <url>\n      <loc>{}/lampara-viva/{}</loc>\n      <priority>0.5</priority>\n   </url>\n"
            .format(dominio, archivo) for archivo, _ in salidas)
        xml = xml.replace("</urlset>", filas + "</urlset>")
        sitemap.write_text(xml, encoding="utf-8", newline="\n")

    return len(salidas), escritas


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    total, escritas = generar()
    print("Lámpara viva: {} páginas · {} reescritas".format(total, escritas))
