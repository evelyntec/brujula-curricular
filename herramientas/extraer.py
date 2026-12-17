"""Extrae los Objetivos de Aprendizaje (OA) y sus indicadores de evaluación
desde los Programas de Estudio de Matemática de 5° a 8° básico (Mineduc).

Uso:  python extraer.py <carpeta_con_mat5..mat8.pdf> <salida.json>
"""
import json
import re
import sys
import unicodedata

import pymupdf

EJES_BASICA = ["NÚMEROS Y OPERACIONES", "PATRONES Y ÁLGEBRA", "GEOMETRÍA", "MEDICIÓN", "DATOS Y PROBABILIDADES"]
EJES_MEDIA = ["Números", "Álgebra y funciones", "Geometría", "Probabilidad y estadística"]
NOMBRE_EJE = {
    "NÚMEROS Y OPERACIONES": "Números y operaciones",
    "PATRONES Y ÁLGEBRA": "Patrones y álgebra",
    "GEOMETRÍA": "Geometría",
    "MEDICIÓN": "Medición",
    "DATOS Y PROBABILIDADES": "Datos y probabilidades",
}
VIÑETA = re.compile(r"^\s*(›|>>|>|»)\s*")


def limpiar(lineas):
    """Une líneas de un párrafo: repara cortes con guion, ligaduras y notas al pie."""
    partes = []
    for ln in lineas:
        ln = unicodedata.normalize("NFKC", ln).replace("\t", " ").strip()
        if not ln:
            continue
        if VIÑETA.match(ln):
            partes.append("\n• " + VIÑETA.sub("", ln))
        elif partes and partes[-1].endswith("-") and ln[:1].islower():
            partes[-1] = partes[-1][:-1] + ln
        elif partes:
            partes[-1] = partes[-1] + " " + ln
        else:
            partes.append(ln)
    txt = "".join(partes)
    txt = re.sub(r"(?<=[a-záéíóúñ]{4})\d(?=[\s:.,;)]|$)", "", txt)  # llamadas a notas al pie
    txt = re.sub(r"\s*_\s*", " – ", txt)                          # rayas que el PDF entrega como guion bajo
    txt = re.sub(r"\b(mm|cm|km|m)2(?![0-9])", r"\1²", txt)
    txt = re.sub(r"\b(mm|cm|km|m)3(?![0-9])", r"\1³", txt)
    txt = re.sub(r"(?<![a-zA-Z])r2(?![0-9a-zA-Z])", "r²", txt)
    txt = re.sub(r"(?<=\d\d)o\b", "°", txt)
    txt = re.sub(r"[ \u00a0]+", " ", txt)
    txt = re.sub(r" ?\n• ?", "\n• ", txt)
    return txt.strip()


def lineas_de(pagina):
    """Líneas de la página con su posición: [(x0, y0, texto)]."""
    out = []
    for b in pagina.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            t = "".join(s["text"] for s in l["spans"])
            if t.strip():
                out.append((l["bbox"][0], l["bbox"][1], t))
    return out


# ---------- Listado oficial de OA (texto de las Bases Curriculares) ----------

def oficiales_basica(doc):
    """5° y 6°: páginas en dos columnas con rótulos 'OA n' a la izquierda de cada texto."""
    ini = next(i for i, p in enumerate(doc) if "listado único de objetivos" in p.get_text())
    oas, eje_de = {}, {}
    eje = None
    for i in range(ini, ini + 5):
        pag = doc[i]
        texto = pag.get_text()
        if i > ini and "Actitudes" in texto[:200] and not re.search(r"OA\s*\d", texto):
            break
        # eje de cada OA según el orden de lectura
        for m in re.finditer(r"(" + "|".join(EJES_BASICA) + r")|OA\s*\n?\s*(\d{1,2})\b", texto):
            if m.group(1):
                eje = m.group(1)
            elif eje:
                eje_de.setdefault(int(m.group(2)), NOMBRE_EJE[eje])
        palabras = pag.get_text("words")  # x0,y0,x1,y1,palabra,bloque,linea,n
        y_act = min((w[1] for w in palabras if w[4] == "Actitudes"), default=None)
        if y_act is not None:
            palabras = [w for w in palabras if w[1] < y_act - 2]
        rotulos = []
        usados = set()
        for k, w in enumerate(palabras):
            if w[4] == "OA" and k + 1 < len(palabras) and palabras[k + 1][4].isdigit():
                n = palabras[k + 1]
                if abs(n[0] - w[0]) < 40 and n[1] - w[1] < 25:
                    rotulos.append((w[0], w[1], int(n[4])))
                    usados.update({k, k + 1})
        if not rotulos:
            continue
        cols = sorted({round(r[0] / 50) * 50 for r in rotulos})
        col_x = [min(r[0] for r in rotulos if round(r[0] / 50) * 50 == c) for c in cols]
        ancho = pag.rect.width
        lineas = {}
        for k, w in enumerate(palabras):
            if k in usados:
                continue
            lineas.setdefault((w[5], w[6]), []).append(w)
        por_oa = {}
        for ws in lineas.values():
            ws.sort(key=lambda w: w[0])
            t = " ".join(w[4] for w in ws)
            if t.strip().upper() in EJES_BASICA or t.strip() in ("Ejes temáticos",):
                continue
            x, y = ws[0][0], ws[0][1]
            ci = max((j for j, cx in enumerate(col_x) if x > cx + 25), default=None)
            if ci is None:
                continue
            limite = col_x[ci + 1] if ci + 1 < len(col_x) else ancho
            if x >= limite - 5 or y < 60:
                continue
            cand = [r for r in rotulos if abs(r[0] - col_x[ci]) < 20 and r[1] <= y + 8]
            if not cand:
                continue
            n = max(cand, key=lambda r: r[1])[2]
            por_oa.setdefault(n, []).append((y, x, t))
        for n, ls in por_oa.items():
            ls.sort()
            oas[n] = {"texto": limpiar([t for _, _, t in ls]), "pagina": i + 1}
    for n in oas:
        oas[n]["eje"] = eje_de.get(n)
    return oas


def oficiales_media(doc):
    """7° y 8°: lista numerada bajo 'Ejes temáticos'."""
    ini = next(i for i, p in enumerate(doc) if re.search(r"Ejes temáticos\s*\n\s*Números\s*\n\s*1\.", p.get_text()))
    oas, eje, actual, activo = {}, None, None, False
    for i in range(ini, ini + 4):
        for x, y, t in sorted(lineas_de(doc[i]), key=lambda l: (round(l[1]), l[0])):
            s = t.replace("\t", " ").strip()
            if y > 730 or y < 60:
                continue  # encabezados y pies de página
            if s == "Ejes temáticos":
                activo = True
                continue
            if not activo:
                continue
            if s in EJES_MEDIA:
                eje, actual = s, None
                continue
            if s.startswith("Actitudes") or s.startswith("Visión global"):
                return oas
            m = re.match(r"^(\d{1,2})\.\s+(.*)$", s)
            if m and eje:
                actual = int(m.group(1))
                oas[actual] = {"lineas": [m.group(2)], "eje": eje, "pagina": i + 1}
            elif actual:
                oas[actual]["lineas"].append(s)
    return oas


# ---------- Indicadores de evaluación por unidad ----------

def unidad_por_pagina(doc):
    """Unidad vigente en cada página, según el último tramo de páginas tituladas 'Unidad n'."""
    tramos = []  # [página inicial, unidad]
    for i, pag in enumerate(doc):
        m = re.search(r"^\s*UNIDAD\s+(\d)\s*$", pag.get_text(), re.I | re.M)
        if m and (not tramos or tramos[-1][1] != int(m.group(1))):
            tramos.append([i, int(m.group(1))])
    inicio = {u: i for i, u in tramos}  # se queda con la última aparición de cada unidad
    mapa = []
    for i in range(len(doc)):
        previas = [u for u, ini in inicio.items() if ini <= i]
        mapa.append(max(previas, key=lambda u: inicio[u]) if previas else None)
    return mapa


def es_ruido(t):
    """Pestañas del margen ('U 1', '1'), números de página sueltos y encabezados repetidos de la tabla."""
    return bool(re.match(r"^\s*(U\s*\d|\d{1,3})\s*$", t)
                or re.search(r"han alcanzado|Se espera que los estudiantes|^\s*capaces de:|aprendizajes? esperados?:?\s*$|^\s*aprendizaje:\s*$", t))


def indicadores(doc, of):
    max_oa = max(of)
    """Tablas 'Objetivos de Aprendizaje | Indicadores de evaluación' de cada unidad."""
    res = {}
    unidades = unidad_por_pagina(doc)
    anterior = None
    for i, pag in enumerate(doc):
        texto = pag.get_text()
        ls = lineas_de(pag)
        cab = [l for l in ls if re.match(r"\s*indicadores de evaluaci[oó]n", l[2], re.I)]
        if not cab or "capaces de" not in texto or "han alcanzado" not in texto:
            continue
        unidad = unidades[i]
        y_ini = max(c[1] for c in cab) + 18
        cuerpo = [l for l in ls if y_ini < l[1] < pag.rect.height - 55 and not es_ruido(l[2])]
        rot = [l for l in cuerpo if re.match(r"^\s*OA\s*\d{1,2}\s*$", l[2])]
        x_rot = min((l[0] for l in rot), default=min((l[0] for l in cuerpo), default=0))
        vin = sorted(l[0] for l in cuerpo if VIÑETA.match(l[2].strip()) and l[0] > x_rot + 100)
        corte = (vin[0] - 8) if vin else (min(c[0] for c in cab) - 12)
        col_izq = sorted([l for l in cuerpo if l[0] < corte], key=lambda l: (l[1], l[0]))
        col_der = sorted([l for l in cuerpo if l[0] >= corte], key=lambda l: (l[1], l[0]))
        marcas = []  # (y, número de OA)
        for x, y, t in col_izq:
            mm = re.match(r"^\s*OA\s*(\d{1,2})\s*$", t)
            if mm and int(mm.group(1)) <= max_oa:
                marcas.append((y, int(mm.group(1))))
            # rótulo puesto al final del texto, como "(OA 19)": se busca dónde parte ese objetivo
            tardio = re.match(r"^\s*\(OA\s*(\d{1,2})\)\s*$", t)
            if tardio and int(tardio.group(1)) in of:
                n = int(tardio.group(1))
                comienzo = " ".join(of[n]["texto"].split()[:3])
                ini = [l[1] for l in col_izq if l[1] < y and l[2].strip().startswith(comienzo)]
                if ini:
                    marcas.append((max(ini) - 2, n))
        marcas.sort()
        col_izq = [l for l in col_izq if not re.match(r"^\s*\(OA\s*\d{1,2}\)\s*$", l[2])]
        for k, (y, n) in enumerate(marcas):
            y_fin = marcas[k + 1][0] if k + 1 < len(marcas) else 1e9
            t_oa = limpiar([t for x, yy, t in col_izq if y - 3 < yy < y_fin - 3 and not re.match(r"^\s*OA\s*\d{1,2}\s*$", t)])
            res.setdefault((unidad, n, i + 1, y), {"texto_tabla": t_oa, "ind": []})
        for x, y, t in col_der:
            previas = [mk for mk in marcas if mk[0] <= y + 6]
            if previas:
                yk, n = max(previas)
                clave = (unidad, n, i + 1, yk)
                anterior = clave
            elif anterior:
                clave = anterior  # la tabla continúa desde la página anterior
            else:
                continue
            res[clave]["ind"].append(t)
    salida = []
    for (u, n, p, y), v in res.items():
        items = [s.strip() for s in re.split(r"(?:^|\n)• ", limpiar(v["ind"])) if s.strip()]
        salida.append({"unidad": u, "oa": n, "pagina": p, "texto_tabla": v["texto_tabla"], "indicadores": items})
    return salida


def parecido(a, b):
    """Parecido entre dos textos (0 a 1) según sus palabras."""
    pa, pb = set(re.findall(r"\w{4,}", a.lower())), set(re.findall(r"\w{4,}", b.lower()))
    return len(pa & pb) / max(1, min(len(pa), len(pb)))


def corregir_numeracion(of, ind, grado, avisos):
    """Si el rótulo de una tabla no calza con el texto oficial (errata del programa), se reasigna."""
    for t in ind:
        if not t["texto_tabla"]:
            continue
        propio = parecido(t["texto_tabla"], of[t["oa"]]["texto"]) if t["oa"] in of else 0
        if propio >= 0.6:
            continue
        mejor = max(of, key=lambda n: parecido(t["texto_tabla"], of[n]["texto"]))
        if parecido(t["texto_tabla"], of[mejor]["texto"]) >= 0.7 and mejor != t["oa"]:
            avisos.append(f"{grado}° básico, pág. {t['pagina']}: tabla rotulada OA {t['oa']} corresponde al OA {mejor}")
            t["oa"] = mejor


def main(carpeta, salida):
    todo, avisos = [], []
    for grado in (5, 6, 7, 8):
        doc = pymupdf.open(f"{carpeta}/mat{grado}.pdf")
        if grado <= 6:
            of = oficiales_basica(doc)
        else:
            of = oficiales_media(doc)
            for v in of.values():
                v["texto"] = limpiar(v.pop("lineas"))
        ind = [t for t in indicadores(doc, of) if t["unidad"]]
        corregir_numeracion(of, ind, grado, avisos)
        for n in sorted(of):
            todo.append({
                "id": f"{grado}-OA{n:02d}", "curso": grado, "oa": n, "eje": of[n]["eje"],
                "texto": of[n]["texto"], "pagina_oa": of[n]["pagina"],
                "tablas": [t for t in ind if t["oa"] == n],
            })
        print(f"{grado}° básico: {len(of)} OA; tablas de indicadores: {len(ind)}")
    # Corrección manual: en el listado del programa de 5° falta la viñeta antes de "aproximando cantidades"
    for o in todo:
        if o["id"] == "5-OA01":
            o["texto"] = o["texto"].replace("expandida aproximando cantidades", "expandida\n• aproximando cantidades")
        if o["id"] == "7-OA11":  # en el PDF el símbolo π quedó desplazado dentro de la frase
            for t in o["tablas"]:
                t["indicadores"] = [k.replace('de una"π" circunferencia y comparar el resultado con.',
                                              'de una circunferencia y comparan el resultado con π.') for k in t["indicadores"]]
    for a in avisos:
        print("AVISO:", a)
    json.dump(todo, open(salida, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
