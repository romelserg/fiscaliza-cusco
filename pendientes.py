#!/usr/bin/env python3
"""Lista de lo que necesita revisión humana después de una actualización automática.

- Votos de los cusqueños que el OCR no pudo leer con certeza (se publican como "Por verificar").
- Proyectos de los cusqueños sin resumen (se publican con su título oficial y "Resumen pendiente").
- Intervenciones en el Pleno sin resumen.
- Informes de semana de representación publicados y todavía sin leer.
- Suspensiones que ya debieron terminar.

Uso:  python3 pendientes.py   → pendientes.md (la actualización automática lo publica como un aviso en GitHub)
"""
import json
from datetime import date, timedelta
from pathlib import Path

BASE = Path(__file__).resolve().parent


def cargar(ruta, defecto):
    f = BASE / ruta
    return json.loads(f.read_text()) if f.exists() else defecto


def main():
    congresistas = {str(c["id"]): c["corto"] for c in cargar("congresistas.json", [])}
    eventos = cargar("votaciones/eventos.json", [])
    proyectos = cargar("datos/proyectos.json", {})
    resumenes = cargar("datos/resumenes.json", {})
    turnos = cargar("intervenciones/intervenciones.json", [])
    res_int = cargar("intervenciones/resumenes.json", {})

    votos = [(e["fecha"], e["pdf"], e["pagina"], congresistas.get(i, i)) for e in eventos for i, v in e["votos"].items() if v == "REVISAR"]
    # Solo se resumen los proyectos en que un cusqueño es autor principal
    sin_resumen = sorted((p["fecha"], p["numero"], p["titulo"]) for p in proyectos.values()
                         if p["numero"] not in resumenes and "Autor principal" in p["cusco"].values())
    sin_res_int = sorted((t["fecha"], t["id"], congresistas.get(str(t["congresista"]), ""), t["palabras"], t["fuente"])
                         for t in turnos if t["id"] not in res_int and not t.get("preside"))
    l = ["Lista generada por la actualización automática. Lo que está aquí ya se publicó, marcado como pendiente.", ""]
    l += [f"## Votos por verificar ({len(votos)})", ""]
    l += [f"- [ ] {f} - {n} - `{pdf}` pág. {pag}" for f, pdf, pag, n in votos] or ["Ninguno."]
    l += ["", "Se corrigen en `votaciones/correcciones.json` (clave `archivo.pdf#página|id`).", ""]
    l += [f"## Proyectos sin resumen ({len(sin_resumen)})", ""]
    l += [f"- [ ] {f} - {num} - {tit.capitalize()[:120]}" for f, num, tit in sin_resumen] or ["Ninguno."]
    l += ["", "Los resúmenes van en `datos/resumenes.json`.", ""]
    l += [f"## Intervenciones sin resumen ({len(sin_res_int)})", ""]
    l += [f"- [ ] {f} - {n} - {pal} palabras - [transcripción]({url})" for f, _, n, pal, url in sin_res_int] or ["Ninguna."]
    l += ["", "Los resúmenes van en `intervenciones/resumenes.json`."]
    leidos = {x["url"] for L in cargar("datos/representacion.json", {}).get("informes", {}).values() for x in L}
    nuevos = [(congresistas.get(i, i), u) for i, x in cargar("datos/informes.json", {}).items() for u in x["pdfs"] if u not in leidos]
    l += ["", f"## Informes de representación por leer ({len(nuevos)})", ""]
    l += [f"- [ ] {n} - {u}" for n, u in nuevos] or ["Ninguno."]
    l += ["", "Se resumen en `datos/representacion.json`."]
    vencidas = [(congresistas.get(i, i), s) for i, s in cargar("datos/suspensiones.json", {}).items()
                if not s.get("hasta") and date.today() >= date.fromisoformat(s["aprobada"]) + timedelta(days=s["dias"])]
    l += [f"\n- [ ] Verificar si terminó la suspensión de {n} ({s['dias']} días desde el {s['aprobada']}) y poner `hasta` en `datos/suspensiones.json`." for n, s in vencidas]
    (BASE / "pendientes.md").write_text("\n".join(l) + "\n")
    print(f"pendientes.md: {len(votos)} votos por verificar, {len(sin_resumen)} proyectos y {len(sin_res_int)} intervenciones sin resumen")


if __name__ == "__main__":
    main()
