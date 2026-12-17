"""Buscador de Objetivos de Aprendizaje: BM25 en Python puro, sin servicios externos.

El currículum de Matemática de 5° a 8° son 87 objetivos, así que el índice completo
vive en memoria y cada búsqueda toma menos de un milisegundo.
"""
import json
import math
import re
import unicodedata
from pathlib import Path

RUTA = Path(__file__).parent / "datos" / "curriculo.json"

VACIAS = set("""a al algo ante asi aun bajo cada como con contra cual cuales cuando de del desde donde dos e el ella
ellas ellos en entre era es esa ese eso esta este esto estos estas forma ha hay la las le les lo los mas me mi muy no
nos o otra otro para pero por que quien se segun ser si sin sobre son su sus tambien tanto te tiene todo todos tu un una
uno unos unas y ya yo ve ven ver vemos trabaja trabajan trabajar pasa pasan ensena ensenan ensenar oa objetivo objetivos
curso cursos basico basica nivel niveles estudiante estudiantes alumno alumnos nino ninos clase clases tema temas contenido
contenidos avanza avanzan progresion aprende aprenden""".split())

# Vocabulario de sala de clases -> términos que usa el currículum
SINONIMOS = {
    "quebrado": "fraccion", "sumar": "adicion", "suma": "adicion", "restar": "sustraccion", "resta": "sustraccion",
    "multiplicar": "multiplicacion", "dividir": "division", "tabla": "multiplicacion tabla",
    "negativo": "entero", "positivo": "entero", "iva": "porcentaje", "descuento": "porcentaje", "oferta": "porcentaje",
    "incognita": "ecuacion", "despejar": "ecuacion", "letra": "algebraico expresion", "algebra": "algebraico expresion ecuacion",
    "promedio": "promedio media tendencia", "media": "promedio tendencia central", "moda": "tendencia central",
    "mediana": "tendencia central", "azar": "probabilidad aleatorio", "dado": "probabilidad experimento aleatorio",
    "moneda": "probabilidad experimento aleatorio", "pitagora": "pitagoras teorema", "hipotenusa": "pitagoras",
    "circunferencia": "circulo", "pi": "circulo perimetro", "radio": "circulo", "diametro": "circulo",
    "isometria": "traslacion rotacion reflexion", "isometrica": "traslacion rotacion reflexion",
    "simetria": "reflexion", "giro": "rotacion", "raiz": "raices cuadradas", "exponente": "potencia",
    "notacion": "potencia", "cientifica": "potencia base", "funcion": "funcion lineal afin",
    "patron": "sucesion regla patron", "secuencia": "sucesion regla", "teselacion": "teselado",
    "mcm": "multiplo", "mcd": "factor", "primo": "primo compuesto factor", "divisor": "factor",
    "razon": "razon proporcion", "regla": "regla proporcion", "proporcionalidad": "proporcion directa inversa",
    "cuartil": "posicion percentil cuartil", "percentil": "posicion percentil cuartil",
    "combinatoria": "combinatorio multiplicativo", "encuesta": "muestreo muestra poblacion",
    "grafico": "grafico tabla", "barra": "grafico", "coordenada": "cartesiano plano", "cartesiano": "plano coordenada",
    "cubo": "cubo paralelepipedo volumen", "prisma": "prisma volumen area", "cilindro": "cilindro volumen",
    "medir": "medicion unidad longitud", "unidad": "unidad medida", "desigualdad": "inecuacion",
    "decimal": "decimal", "mixto": "mixto fraccion impropia", "equivalente": "equivalente fraccion",
    "calculadora": "calculadora", "mental": "calculo mental", "estimacion": "estimar", "redondeo": "aproximar redondear",
    "poligono": "poligono angulo", "transportador": "angulo medir", "paralela": "paralelo recta", "area": "area superficie",
}

# Frases completas que se traducen antes de separar en palabras
FRASES = {
    "regla de tres": "proporcion directa inversa", "tanto por ciento": "porcentaje", "por ciento": "porcentaje",
    "numeros con signo": "entero", "bajo cero": "entero", "valor posicional": "valor posicional digito",
    "tablas de multiplicar": "multiplicacion calculo mental", "cuerpos geometricos": "figura prisma cubo",
    "medidas de tendencia central": "tendencia central", "minimo comun multiplo": "multiplo",
    "maximo comun divisor": "factor", "transformaciones isometricas": "traslacion rotacion reflexion",
}
PALABRA_CURSO = {"quinto": 5, "sexto": 6, "septimo": 7, "octavo": 8}
PATRON_CURSO = re.compile(
    r"(?<![\d,.])([5-8])\s*(?:°|º|to\b|mo\b|vo\b|o\b)(?:\s*basico)?|(?<![\d,.])([5-8])\s*basico|\ben\s+([5-8])\b(?!\s*(?:%|por))"
    r"|\b(quinto|sexto|septimo|octavo)\b(?:\s*basico)?")
PATRON_OA = re.compile(r"\boa\s*0?(\d{1,2})\b")
K1, B = 1.4, 0.6


def normalizar(texto):
    texto = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


def raiz(palabra):
    """Lematización liviana: quita plurales y deja los primeros 6 caracteres."""
    if len(palabra) > 4 and palabra.endswith("es") and palabra[-3] not in "aeiou":
        palabra = palabra[:-2]
    elif len(palabra) > 3 and palabra.endswith("s"):
        palabra = palabra[:-1]
    return palabra[:6]


def terminos(texto):
    return [raiz(p) for p in re.findall(r"[a-zñ]+|\d+", normalizar(texto)) if p not in VACIAS and (len(p) > 1 or p.isdigit())]


class Buscador:
    def __init__(self, ruta=RUTA):
        datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
        self.fuente, self.nota = datos["fuente"], datos["nota"]
        self.oas = datos["oa"]
        self.por_id = {o["id"]: o for o in self.oas}
        self.docs = []
        for o in self.oas:
            # el texto oficial pesa más que los indicadores
            toks = terminos(o["texto"]) * 3 + terminos(o["eje"]) * 2 + terminos(" ".join(o["indicadores"]))
            frec = {}
            for t in toks:
                frec[t] = frec.get(t, 0) + 1
            self.docs.append((frec, len(toks)))
        self.largo_medio = sum(n for _, n in self.docs) / len(self.docs)
        df = {}
        for frec, _ in self.docs:
            for t in frec:
                df[t] = df.get(t, 0) + 1
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}

    def interpretar(self, consulta):
        """Devuelve (términos con peso, curso detectado, OA pedido por número)."""
        norm = normalizar(consulta)
        m = PATRON_OA.search(norm)
        oa_num = int(m.group(1)) if m else None
        norm = PATRON_OA.sub(" ", norm)
        curso = None
        m = PATRON_CURSO.search(norm)
        if m:
            curso = int(next(g for g in m.groups()[:3] if g)) if any(m.groups()[:3]) else PALABRA_CURSO[m.group(4)]
            norm = PATRON_CURSO.sub(" ", norm)
        pesos = {}
        self.legible = {}  # raíz -> palabra que se muestra en "cómo busca"
        for frase, extra in FRASES.items():
            if frase in norm:
                norm = norm.replace(frase, " ")
                for t in extra.split():
                    pesos[raiz(t)] = 1.0
                    self.legible[raiz(t)] = t
        for palabra in re.findall(r"[a-zñ]+|\d+", norm):
            if palabra in VACIAS or (len(palabra) < 2 and not palabra.isdigit()):
                continue
            pesos[raiz(palabra)] = 1.0
            self.legible[raiz(palabra)] = palabra
            singular = palabra[:-2] if palabra.endswith("es") and len(palabra) > 4 else palabra.rstrip("s")
            for clave in (palabra, singular):
                if clave in SINONIMOS:
                    for extra in SINONIMOS[clave].split():
                        if raiz(extra) not in pesos:
                            pesos[raiz(extra)] = 0.6
                            self.legible[raiz(extra)] = extra
        return pesos, curso, oa_num

    def buscar(self, consulta="", curso=None, familia=None, limite=8):
        pesos, curso_q, oa_num = self.interpretar(consulta)
        curso = curso or curso_q
        candidatos = [i for i, o in enumerate(self.oas)
                      if (not curso or o["curso"] == curso) and (not familia or o["familia"] == familia)]
        if oa_num and not pesos:  # "OA 5 de 6°": búsqueda por código
            hallados = [self._salida(i, 1.0, []) for i in candidatos if self.oas[i]["oa"] == oa_num]
            return {"resultados": hallados, "curso": curso, "terminos": [], "modo": "codigo"}
        if not pesos:  # sin texto: se listan los OA del filtro en su orden oficial
            lista = [self._salida(i, None, []) for i in candidatos]
            return {"resultados": lista if (curso or familia) else lista[:0], "curso": curso, "terminos": [], "modo": "listado"}
        puntajes = []
        for i in candidatos:
            frec, largo = self.docs[i]
            total, hallados = 0.0, []
            for t, w in pesos.items():
                f = frec.get(t)
                if not f:
                    continue
                total += w * self.idf.get(t, 0) * f * (K1 + 1) / (f + K1 * (1 - B + B * largo / self.largo_medio))
                hallados.append(t)
            if total > 0:
                directos = [t for t, w in pesos.items() if w == 1.0]
                cobertura = sum(1 for t in directos if t in hallados) / max(1, len(directos))
                puntajes.append((total * (0.6 + 0.4 * cobertura), i, hallados))
        puntajes.sort(key=lambda x: (-x[0], self.oas[x[1]]["curso"], self.oas[x[1]]["oa"]))
        leg = dict(self.legible)
        return {"resultados": [self._salida(i, round(p, 3), [leg.get(t, t) for t in h]) for p, i, h in puntajes[:limite]],
                "curso": curso, "terminos": [leg.get(t, t) for t in sorted(pesos, key=lambda t: -pesos[t])], "modo": "relevancia"}

    def progresion(self, consulta, por_curso=3):
        """Los OA más relacionados con un tema, curso por curso (5° a 8°)."""
        pesos, _, _ = self.interpretar(consulta)
        sin_curso = PATRON_CURSO.sub(" ", normalizar(consulta))  # la progresión siempre recorre los cuatro cursos
        todos = self.buscar(sin_curso, limite=87)["resultados"] if pesos else []
        if not todos:
            return {"cursos": {}, "tema": "", "terminos": []}
        umbral = todos[0]["puntaje"] * 0.3
        cursos = {}
        for r in todos:
            if r["puntaje"] >= umbral and len(cursos.setdefault(r["curso"], [])) < por_curso:
                cursos[r["curso"]].append(r)
        return {"cursos": {c: cursos.get(c, []) for c in (5, 6, 7, 8)},
                "tema": " ".join(self.legible.get(t, t) for t, w in pesos.items() if w == 1.0),
                "terminos": [self.legible.get(t, t) for t in sorted(pesos, key=lambda t: -pesos[t])]}

    def _salida(self, i, puntaje, hallados):
        return {**self.oas[i], "puntaje": puntaje, "coincidencias": hallados}
