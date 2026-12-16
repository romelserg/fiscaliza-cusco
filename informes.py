#!/usr/bin/env python3
"""Lista de informes de semana de representación que cada ficha oficial publica.

Los informes se leen a mano: el contenido va en datos/representacion.json. Este script solo detecta los que
faltan leer, y pendientes.py los pone en el aviso semanal.

Uso:  python3 informes.py   → datos/informes.json   (si una ficha no responde, conserva su última lista)
"""
import html
import json
import re
from pathlib import Path

from contacto import SITIO, slug
from votaciones import leer_url

BASE = Path(__file__).resolve().parent
DESTINO = BASE / "datos" / "informes.json"


def main():
    previo = json.loads(DESTINO.read_text()) if DESTINO.exists() else {}
    salida = {}
    for c in json.loads((BASE / "congresistas.json").read_text()):
        id_ = str(c["id"])
        url = SITIO[c["camara"]].format(slug(c["nombre"])) + "representacion/informe-representacion/"
        try:
            pagina = html.unescape(leer_url(url, 2).decode("utf-8", "ignore"))
            pdfs = list(dict.fromkeys(re.findall(r'href="([^"]+/uploads/[^"]+\.pdf)"', pagina)))
        except Exception as err:
            print(f"informes.py: {c['corto']} no respondió ({type(err).__name__})")
            pdfs = []
        salida[id_] = {"ficha": url, "pdfs": pdfs or previo.get(id_, {}).get("pdfs", [])}
    DESTINO.write_text(json.dumps(salida, ensure_ascii=False, indent=1) + "\n")
    print("datos/informes.json:", {k: len(v["pdfs"]) for k, v in salida.items()})


if __name__ == "__main__":
    main()
