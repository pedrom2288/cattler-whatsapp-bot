"""
sources/cattler/obtener_datos.py — navegación resiliente de los informes de Cattler.

Cada paso es una cascada de selectores. Si ninguno funciona, vuelca un
diagnóstico en downloads/ con la lista real de botones y de data-testid de la
página, para que el próximo run fallado diga qué cambió en vez de repetir
"Timeout 15000ms exceeded".

Sobre el datepicker: el selector viejo construía
    data-testid="undefined.day_AAAA-MM-DD"
Ese "undefined" es un bug de Cattler (una plantilla de JS interpolando una
variable vacía), no un nombre. Acá se busca por SUFIJO,
    [data-testid$="day_2026-08-21"]
que sigue andando con "undefined.", con "datepicker." o con lo que venga.
"""

from __future__ import annotations

import datetime as _dt
import json
import re
from pathlib import Path


def now() -> str:
    return _dt.datetime.now().strftime("%H:%M:%S")


# ------------------------------------------------------------------ utilidad ---

def _primero_visible(page, candidatos, timeout=3_000):
    """
    Primer locator visible de la lista. (None, None) si ninguno aparece.
    Si no es el primero de la lista, avisa en el log: es la señal temprana de
    que Cattler cambió algo en la pantalla aunque el bot haya seguido andando.
    """
    for i, (desc, loc) in enumerate(candidatos):
        try:
            loc.first.wait_for(state="visible", timeout=timeout)
            if i > 0:
                print("[AVISO] Cattler: se usó la alternativa '%s' (la principal no apareció). "
                      "Puede que hayan cambiado la pantalla." % desc)
            return desc, loc.first
        except Exception:
            continue
    return None, None


def clickeable(loc):
    """
    Cattler (React Native Web) pone el texto en un <div> y el onClick en un
    contenedor de arriba con tabindex. Devuelve ese contenedor si existe; si
    no, el mismo elemento.
    """
    try:
        anc = loc.locator("xpath=ancestor-or-self::*[@tabindex or @role='button' or self::button or self::a][1]")
        if anc.count() > 0:
            return anc.first
    except Exception:
        pass
    return loc


# Textos posibles de los botones. Se buscan sin importar mayúsculas, acentos
# de más o de menos, ni si el botón es <button>, <a> o un <div>.
RE_CSV = re.compile(r"^\s*((desc(argar|\.)?|bajar|exportar|export(ar)?|download)\s*(a|en|como|to|as)?\s*)?\.?\s*csv\s*$", re.I)
RE_CSV_LAXO = re.compile(r"csv", re.I)
RE_OBTENER = re.compile(r"^\s*(obtener|generar|consultar|buscar|ver|get|generate|run)(\s+(los\s+)?(datos|reporte|informe|data|report))?\s*$", re.I)


def diagnostico(page, etiqueta, carpeta="downloads"):
    """
    Screenshot + HTML + todos los botones con su texto + todos los data-testid.
    Va a downloads/ para que lo levante el step 'Upload error screenshots'.
    """
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    base = carpeta / ("diag_%s_%s" % (etiqueta, _dt.datetime.now().strftime("%Y%m%d_%H%M%S")))

    datos = {"url": None, "titulo": None, "botones": [], "testids": [], "error": None}
    try:
        datos["url"] = page.url
        datos["titulo"] = page.title()
        page.screenshot(path=str(base) + ".png", full_page=True)
        Path(str(base) + ".html").write_text(page.content(), encoding="utf-8")
        datos["botones"] = page.eval_on_selector_all(
            "button, [role=button], input[type=submit], a",
            """els => els.slice(0,150).map(e => ({
                 txt: (e.innerText || e.value || '').trim().slice(0,60),
                 tag: e.tagName.toLowerCase(),
                 rol: e.getAttribute('role'),
                 testid: e.getAttribute('data-testid'),
                 vis: !!(e.offsetWidth || e.offsetHeight)
               })).filter(o => o.txt)""")
        datos["testids"] = page.eval_on_selector_all(
            "[data-testid]",
            "els => Array.from(new Set(els.map(e => e.getAttribute('data-testid')))).slice(0,400)")
    except Exception as e:  # el diagnóstico nunca puede tapar el error original
        datos["error"] = repr(e)

    Path(str(base) + ".json").write_text(
        json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[%s] Diagnóstico en %s.json" % (now(), base))
    return str(base)


# --------------------------------------------------------------------- pasos ---

def abrir_informe(page, titulo: str, ancla: str | None = None):
    """
    Click en la tarjeta del informe dentro de la pantalla INFORMES.

    'ancla' es un texto único de esa tarjeta, normalmente su descripción.
    Hace falta porque hay títulos que aparecen dentro de la descripción de
    OTRAS tarjetas: "Inventario" está también en "Reporte de inventario
    individual..." y en "Reportes de inventario de hacienda...". Sin ancla,
    .first clickea la tarjeta equivocada y el bot baja el informe que no es,
    sin dar error.
    """
    cands = []
    if ancla:
        cands.append(("ancla", page.get_by_text(ancla, exact=False)))
    cands += [
        ("título exacto", page.get_by_text(titulo, exact=True)),
        ("título MAYÚS", page.get_by_text(titulo.upper(), exact=True)),
        ("heading", page.get_by_role("heading", name=titulo)),
        ("título laxo", page.get_by_text(titulo, exact=False)),
    ]
    desc, loc = _primero_visible(page, cands, timeout=5_000)
    if loc is None:
        ruta = diagnostico(page, "cattler_tarjeta")
        raise RuntimeError("No encontré la tarjeta %r en INFORMES. Ver %s.json"
                           % (titulo, ruta))
    loc.click()
    page.wait_for_load_state("networkidle")
    return desc


def _click_dia(page, d):
    """Click en un día por SUFIJO del testid. Ignora el prefijo 'undefined.'."""
    iso = d.isoformat()
    for sel in ('[data-testid$="day_%s"]' % iso,
                '[data-testid*="day_%s"]' % iso,
                '[aria-label*="%s"]' % iso):
        loc = page.locator(sel).first
        try:
            loc.wait_for(state="visible", timeout=1_500)
            loc.click()
            page.wait_for_timeout(250)
            return True
        except Exception:
            continue
    return False


def _mes_visible(page):
    """AAAA-MM del calendario segun el primer day_ que se ve. None si no hay."""
    try:
        ids = page.eval_on_selector_all(
            '[data-testid*="day_"]',
            "els => els.map(e => e.getAttribute('data-testid'))")
        for tid in ids:
            i = tid.find("day_")
            if i >= 0:
                return tid[i + 4:i + 11]   # 'AAAA-MM'
    except Exception:
        pass
    return None


def elegir_fecha(page, fecha=None, obligatorio=True, carpeta_diag="downloads"):
    """
    Abre el datepicker, navega hasta el mes correcto con las flechas si hace
    falta, clickea el día y CIERRA el picker (Escape) para que no tape el
    botón Obtener Datos.

    El día de hoy suele no tener datos cargados todavía, así que si no está
    o si preferís cerrar sobre seguro, se cae a ayer.
    """
    fecha = fecha or _dt.date.today()
    usados = {"fecha": fecha.isoformat()}

    # 1 · abrir el datepicker
    cands = [
        ("testid date", page.locator('[data-testid$="date"], [data-testid*="datepicker" i]')),
        ("input fecha", page.locator('input[type="text"], input[type="date"]')),
        ("label FECHA", page.get_by_text("FECHA", exact=True)),
    ]
    usados["datepicker"], loc = _primero_visible(page, cands)
    if loc is not None:
        try:
            loc.click()
            page.wait_for_timeout(400)
        except Exception:
            pass

    # 2 · elegir objetivo. Para reportes diarios, hoy casi nunca tiene datos:
    #     probamos hoy y, si no, ayer.
    objetivos = [fecha, fecha - _dt.timedelta(days=1)]

    def _navegar_y_click(obj):
        # hasta 14 saltos de mes en cualquier dirección
        for _ in range(14):
            if _click_dia(page, obj):
                return True
            mv = _mes_visible(page)
            if not mv:
                return False
            objymd = obj.strftime("%Y-%m")
            if mv == objymd:
                return _click_dia(page, obj)   # está el mes pero no el día
            flecha = "rightArrow" if objymd > mv else "leftArrow"
            nav = page.locator('[data-testid$="header.%s"], [data-testid*="%s"]'
                               % (flecha, flecha)).first
            try:
                nav.click(); page.wait_for_timeout(300)
            except Exception:
                # sin flechas identificables: probamos el aria-label estándar
                alt = "Next" if flecha == "rightArrow" else "Previous"
                try:
                    page.get_by_role("button", name=alt, exact=False).first.click()
                    page.wait_for_timeout(300)
                except Exception:
                    return False
        return False

    ok = False
    for obj in objetivos:
        if _navegar_y_click(obj):
            usados["fecha"] = obj.isoformat()
            usados["dia"] = "sufijo+nav"
            ok = True
            if obj != fecha:
                print("[%s] ! %s sin datos, usé %s" % (now(), fecha, obj))
            break

    if not ok:
        ruta = diagnostico(page, "cattler_dia", carpeta_diag)
        if obligatorio:
            raise RuntimeError(
                "No pude seleccionar la fecha en el datepicker. En %s.json, "
                "mirá 'botones': están los day_ con su testid real." % ruta)
        print("[%s] ! sin datepicker acá, sigo. Ver %s.json" % (now(), ruta))
        return usados

    # 3 · CERRAR el datepicker. Si queda abierto, tapa Obtener Datos y el
    #     click se va a timeout aunque el botón esté visible.
    for _ in range(2):
        page.keyboard.press("Escape")
        page.wait_for_timeout(200)
    # por si Escape no alcanza, un click en un lugar neutro del encabezado
    try:
        page.get_by_text("INFORMES", exact=False).first.click(timeout=1_000)
    except Exception:
        pass
    page.wait_for_timeout(300)
    return usados


def click_obtener_datos(page, carpeta_diag="downloads"):
    """El botón verde OBTENER DATOS, arriba a la derecha."""
    cands = [
        ("role button", page.get_by_role("button", name="Obtener Datos")),
        ("role laxo", page.get_by_role("button", name="Obtener", exact=False)),
        ("has-text", page.locator('button:has-text("btener")')),
        ("texto suelto", page.get_by_text("OBTENER DATOS", exact=False)),
        ("testid", page.locator('[data-testid*="obtener" i], [data-testid*="fetch" i]')),
        ("texto flexible", page.get_by_text(RE_OBTENER)),
    ]
    desc, loc = _primero_visible(page, cands, timeout=4_000)
    if loc is None:
        ruta = diagnostico(page, "cattler_obtener", carpeta_diag)
        raise RuntimeError(
            "No encontré OBTENER DATOS. En %s.json, mirá 'botones': están todos "
            "con su texto, su tag y su testid." % ruta)

    # OBTENER DATOS a veces queda tapado por un overlay invisible (el contenedor
    # del datepicker que no llega a cerrarse): Playwright ve el boton pero el
    # click "real" lo intercepta otro div y reintenta 60 veces hasta el timeout.
    # Primero un click normal y corto; si lo tapan, force=True dispara el
    # onClick del elemento sin exigir que reciba el puntero.
    loc = clickeable(loc)
    try:
        loc.click(timeout=4_000)
    except Exception:
        print("[%s] OBTENER DATOS tapado por un overlay, click forzado" % now())
        loc.click(force=True)
    return desc


def esperar_resultado(page, timeout=90_000, carpeta_diag="downloads"):
    """
    El informe se genera asincrónico. Termina cuando aparece DESCARGAR CSV (desde dic-2026: DESC. CSV).
    Antes de eso la pantalla dice 'Reporte no generado'.
    """
    cands = [
        # dic-2026: Cattler acortó el botón a "DESC. CSV" y es un div, no un <button>
        ("desc. csv", page.get_by_text(RE_CSV)
                      .or_(page.get_by_role("button", name="DESCARGAR CSV", exact=False))),
        ("descargar csv", page.get_by_role("button", name="DESCARGAR CSV", exact=False)),
        ("csv", page.get_by_role("button", name="CSV", exact=False)),
        ("texto csv", page.get_by_text("DESCARGAR CSV", exact=False)),
        # último recurso: cualquier texto con "csv" que no sea de PDF/Excel
        ("cualquier csv", page.get_by_text(RE_CSV_LAXO).filter(has_not_text=re.compile(r"pdf|excel|xls", re.I))),
    ]
    # el primero cubre los dos textos del botón y espera el tiempo completo;
    # los demás son un último intento rápido
    desc, loc = _primero_visible(page, cands[:1], timeout=timeout)
    if loc is None:
        desc, loc = _primero_visible(page, cands[1:], timeout=3_000)
    if loc is None:
        ruta = diagnostico(page, "cattler_resultado", carpeta_diag)
        raise RuntimeError(
            "El informe no terminó de generarse: nunca apareció DESCARGAR CSV. "
            "Ver %s.png" % ruta)
    page.wait_for_timeout(1_500)  # deja asentar la tabla
    return desc, loc


# ------------------------------------------------------ compatibilidad v1 ---

def seleccionar_fecha_y_obtener(page, fecha=None, carpeta_diag="downloads"):
    """
    Reemplazo directo de select_today_and_obtener_datos(page).
    Para los informes CON datepicker.
    """
    usados = elegir_fecha(page, fecha, carpeta_diag)
    usados["obtener"] = click_obtener_datos(page, carpeta_diag)
    usados["resultado"] = esperar_resultado(page, carpeta_diag=carpeta_diag)[0]
    print("[%s] Cattler OK: %s" % (now(), usados))
    return usados
