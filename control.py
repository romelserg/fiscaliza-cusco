#!/usr/bin/env python3
"""Control político: mociones que firmaron los representantes de Cusco y pedidos de información registrados.

Fuentes: los servicios públicos del portal del Congreso (mociones y visor de pedidos de información).
Ojo: en el visor "ATENDIDO" significa que el Congreso tramitó el pedido, no que la entidad respondió. La respuesta
existe solo si hay un documento "Oficio de Respuesta". El visor reúne todos los pedidos registrados (su total calza
con los "ingresados" del cuadro estadístico oficial), pero no los oficios que un despacho envía sin registrar.
El servicio identifica a cada persona por su documento; se lee en el momento y nunca se guarda.

Uso:  python3 control.py   → datos/control.json   (si el portal no responde, conserva el último dato)
"""
import base64
import json
import re
import unicodedata
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

BASE = Path(__file__).resolve().parent
DESTINO = BASE / "datos" / "control.json"
MOC = "https://api.congreso.gob.pe/smociones-portal-service"
PED = "https://api.congreso.gob.pe/visor-pedidos-informacion-service/reporte-web"
PERIODO = 2026


def pedir(url, cuerpo=None, intentos=3):
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    for k in range(intentos):
        try:
            r = urllib.request.Request(url, data=datos, headers={"User-Agent": "Mozilla/5.0", "Content-Type": "application/json", "Accept": "application/json"})
            with urllib.request.urlopen(r, timeout=90) as f:
                return json.loads(f.read())
        except Exception:
            if k == intentos - 1:
                raise


def grupo(tipo):
    """Reduce los tipos oficiales (distintos en cada cámara) a cinco grupos."""
    t = unicodedata.normalize("NFKD", tipo.upper())
    t = "".join(c for c in t if not unicodedata.combining(c))
    for clave, nombre in (("CENSURA", "censura"), ("INTERPELACION", "interpelacion"), ("VACANCIA", "vacancia"), ("INVESTIGACI", "investigacion"),
                          ("INVITACION", "invitacion"), ("ESPECIAL", "especial"), ("SALUDO", "saludo"), ("INTERES NACIONAL", "interes")):
        if clave in t:
            return nombre
    return "otra"


def iso(f):
    m = re.match(r"(\d{2})/(\d{2})/(\d{4})", f or "")
    return f"{m[3]}-{m[2]}-{m[1]}" if m else (f or "")[:10] or None


def mociones(congresistas, dni):
    salida, claves = {}, set()
    for c in congresistas:
        cod = base64.b64encode(dni[c["id"]].encode()).decode().rstrip("=")
        salida[c["id"]] = [{"num": m["mocionNum"], "camara": c["camara"], "fecha": m["fecPresentacion"], "tipo": grupo(m["desTipoMocion"]),
                            "oficial": m["desTipoMocion"], "estado": m["desEstadoMocion"], "sumilla": re.sub(r"\s+", " ", m["sumilla"]).strip()}
                           for m in pedir(f"{MOC}/mocion/congresista/{PERIODO}/{cod}")["data"]]
        claves |= {(c["camara"], m["num"]) for m in salida[c["id"]]}

    def firmante(clave):
        d = pedir(f"{MOC}/mocion/{clave[0]}/{PERIODO}/{clave[1]}")["data"]
        f = d.get("firmantes") or []
        return clave, (str(f[0]["congresistaId"]) if f else None), len(f)
    with ThreadPoolExecutor(6) as ex:
        primero = {k: (p, n) for k, p, n in ex.map(firmante, sorted(claves))}
    for id_, lista in salida.items():
        for m in lista:
            p, n = primero[(m["camara"], m["num"])]
            m["encabeza"], m["firmas"] = p == id_, n
        lista.sort(key=lambda m: (m["fecha"], m["num"]), reverse=True)
    return salida


def pedidos(congresistas, dni):
    salida = {}
    for c in congresistas:
        cuerpo = {"periodoParlamentarioId": PERIODO, "congresistaDni": dni[c["id"]], "page": 0, "size": 1000, "first": 0, "paginar": 1}
        filas = (pedir(f"{PED}/pedidos-parlamentario", cuerpo).get("data") or {}).get("content") or []
        tipo = "diputado" if c["camara"] == "D" else "senador"
        salida[c["id"]] = []
        for p in filas:
            d = pedir(f"{PED}/pedidos-{tipo}-web-detail/{p['pedidoId']}")["result"]
            docs = pedir(f"{PED}/pedidos-{tipo}-web-documentos/{p['pedidoId']}")["result"] or []
            resp = sorted(iso(x["fechaDocumento"]) for x in docs if "respuesta" in x["tipoDocumento"].lower())
            salida[c["id"]].append({"num": p["numeroPedido"], "fecha": iso(d["fecDocumento"]), "vence": iso(d["fecVencimiento"]), "respuesta": resp[0] if resp else None,
                                    "entidad": p["entidad"], "sumilla": re.sub(r"\s+", " ", p["sumilla"]).strip(), "estado": p["tipoAtencion"]})
        salida[c["id"]].sort(key=lambda p: p["fecha"] or "", reverse=True)
    return salida


def main():
    congresistas = json.loads((BASE / "congresistas.json").read_text())
    for c in congresistas:
        c["id"] = str(c["id"])
    previo = json.loads(DESTINO.read_text()) if DESTINO.exists() else {}
    try:
        dni = {}
        for cam in "DS":
            for x in pedir(f"{MOC}/general/info-filtros-lista-mociones/{cam}/{PERIODO}")["data"]["congresistas"]:
                dni[str(x["congresistaId"])] = x["dni"]
        nuevo = {"actualizado": date.today().isoformat(), "mociones": mociones(congresistas, dni)}
    except Exception as err:
        print(f"control.py: las mociones no respondieron ({type(err).__name__}); se conserva el último dato")
        return
    try:
        nuevo["pedidos"] = pedidos(congresistas, dni)
        tot = {}
        for cam, tipo in (("D", "diputado"), ("S", "senador")):
            tot[cam] = pedir(f"{PED}/pedidos-{tipo}", {"periodoParlamentarioId": PERIODO, "page": 0, "size": 1, "first": 0, "paginar": 1})["data"]["totalItems"]
        nuevo["pedidos_total"], nuevo["pedidos_al"] = tot, nuevo["actualizado"]
    except Exception as err:
        print(f"control.py: los pedidos no respondieron ({type(err).__name__}); se conserva el último dato")
        for k in ("pedidos", "pedidos_total", "pedidos_al"):
            nuevo[k] = previo.get(k)
    DESTINO.write_text(json.dumps(nuevo, ensure_ascii=False, indent=1) + "\n")
    print("datos/control.json:", {c["corto"]: (len(nuevo["mociones"][c["id"]]), len((nuevo["pedidos"] or {}).get(c["id"], []))) for c in congresistas})


if __name__ == "__main__":
    main()
