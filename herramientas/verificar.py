"""Comprueba el índice contra los PDF oficiales, sin usar el extractor:
cada objetivo e indicador debe aparecer en la página que cita.

Uso:  python verificar.py <carpeta_con_mat5..mat8.pdf> <curriculo.json>
"""
import json
import re
import sys
import unicodedata

import pymupdf


def plano(t):
    t = unicodedata.normalize("NFKC", t).lower().replace("°", "o").replace("º", "o")
    t = re.sub(r"-\s*\n\s*", "", t)             # palabras cortadas con guion
    t = "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "", t)


def main(carpeta, ruta):
    datos = json.load(open(ruta, encoding="utf-8"))["oa"]
    paginas = {g: [plano(p.get_text()) for p in pymupdf.open(f"{carpeta}/mat{g}.pdf")] for g in (5, 6, 7, 8)}
    fallas, n_oa, n_ind = [], 0, 0
    for o in datos:
        pags = paginas[o["curso"]]
        # 1) el inicio del objetivo está en la página del listado oficial
        inicio = plano(o["texto"].split("\n")[0])[:60]
        n_oa += 1
        if inicio not in pags[o["pagina_oa"] - 1]:
            fallas.append((o["id"], "objetivo", o["pagina_oa"], o["texto"][:60]))
        # 2) cada indicador está en la página de la tabla (o en la siguiente, si la tabla continúa)
        zona = pags[o["pagina_indicadores"] - 1] + pags[min(o["pagina_indicadores"], len(pags) - 1)]
        for ind in o["indicadores"]:
            n_ind += 1
            clave = plano(ind)
            trozo = clave[:45] if len(clave) > 45 else clave
            if trozo not in zona:
                fallas.append((o["id"], "indicador", o["pagina_indicadores"], ind[:70]))
    print(f"Objetivos verificados: {n_oa - sum(1 for f in fallas if f[1] == 'objetivo')} de {n_oa}")
    print(f"Indicadores verificados: {n_ind - sum(1 for f in fallas if f[1] == 'indicador')} de {n_ind}")
    for f in fallas:
        print("  REVISAR:", f)
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
