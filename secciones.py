"""Secciones de votos clave, control político y semana de representación (las usa hoja.py).

Datos: datos/votos_clave.json y datos/representacion.json (escritos a mano, leyendo las fuentes),
datos/control.json (control.py), datos/informes.json (informes.py) y datos/suspensiones.json.
"""
from collections import Counter
from datetime import datetime
from html import escape as e

VISOR = "https://wb2server.congreso.gob.pe/visor-pedidos-informacion/#/publico/consulta/pedidos-diputado"
PROVS = ["Acomayo", "Anta", "Calca", "Canas", "Canchis", "Chumbivilcas", "Cusco", "Espinar", "La Convención", "Paruro", "Paucartambo", "Quispicanchi", "Urubamba"]
FISCALIZA = ("interpelacion", "censura", "invitacion", "investigacion", "vacancia")
DICE = {"SI": ("sí", "si"), "NO": ("no", "no"), "ABST": ("abstención", "ab"), "AUS": ("ausente", "fa"), "SINRES": ("no marcó", "fa"), "***": ("presidía", "ab"),
        "LO": ("licencia", "fa"), "LP": ("licencia", "fa"), "LE": ("licencia", "fa"), "LV": ("licencia", "fa"), "SUS": ("suspendido", "fa"), "REVISAR": ("por verificar", "fa")}
# Mociones de fiscalización que encabeza un cusqueño, dichas en corto
CORTO = {("D", 1246): "Interpelar al ministro de Energía y Minas", ("D", 256): "Interpelar al ministro del Interior por la inseguridad",
         ("D", 475): "Investigar una presunta injerencia extranjera en las elecciones de 2026", ("D", 1259): "Censurar al ministro de Relaciones Exteriores",
         ("D", 26): "Investigar las muertes en las protestas de 2022 a 2026", ("D", 605): "Investigar presuntos vínculos de Fernando Cerimedo con la campaña de Fuerza Popular"}
ESTADO = {"CONCURRE MINISTRO": "el ministro fue al Pleno", "AL ARCHIVO": "archivada", "EN AGENDA DEL PLENO": "espera turno en el Pleno", "EN DEBATE": "en debate",
          "PARA SER VISTA POR LA JUNTA DE PORTAVOCES": "espera a la Junta de Portavoces", "ADMITIDA LA MOCIÓN": "admitida", "APROBADA": "aprobada", "NO APROBADA": "no aprobada", "EN COMISIÓN": "en comisión"}

CSS = """
.vc{text-align:left;border-bottom:2px solid var(--tinta);padding:12px 0}
.vc h3{font:400 1.2rem/1.1 var(--madera);margin:0 0 4px}
.vc p{font-size:.95rem;line-height:1.35;margin:0 0 6px}
.vc .res{font:.82rem/1.3 var(--fellsc);letter-spacing:.04em}
.vv{display:grid;grid-template-columns:repeat(auto-fit,minmax(92px,1fr));gap:5px;margin:6px 0}
.vv span{border:1.5px solid var(--tinta);padding:4px 5px;font-size:.84rem;line-height:1.15;text-align:center}
.vv b{display:block;font:400 1rem/1.15 var(--madera)}
.vv .si{background:var(--tinta);color:var(--papel)}
.vv .no{border-color:var(--rojo);color:var(--rojo)}
.vv .fa{border-style:dotted;color:var(--gris)}
.vv .fa b,.vv .ab b{font:italic 400 .9rem/1.2 var(--fell)}
details.mas2{text-align:left;border-bottom:1px solid var(--tinta)}
details.mas2>summary{cursor:pointer;list-style:none;padding:11px 0;font:.98rem var(--fellsc);letter-spacing:.04em;color:var(--rojo)}
details.mas2>summary::-webkit-details-marker{display:none}
details.mas2>summary::after{content:" +"}
details.mas2[open]>summary::after{content:" −"}
details.mas2>summary:focus-visible{outline:2px solid var(--rojo)}
.tc table{min-width:0;table-layout:fixed}
.tc th,.tc td{padding:7px 2px}
.tc thead th{font-size:.78rem;line-height:1.1;vertical-align:bottom}
.tc thead th:first-child,.tc tbody th{width:27%}
.tc td b{font:400 1.25rem var(--madera)}
.tc .cero{color:var(--gris)}
.mapa-v svg{width:100%;max-width:400px;height:auto;display:block;margin:8px auto}
.mapa-v path{stroke:var(--tinta);stroke-width:1.6;stroke-linejoin:round}
.mapa-v path.nadie-v{stroke:var(--rojo);stroke-width:3;stroke-dasharray:6 4}
.mapa-v text{font:400 22px var(--madera);text-anchor:middle;fill:var(--tinta);paint-order:stroke;stroke:var(--papel);stroke-width:5px;stroke-linejoin:round}
.mapa-v text.nadie-v{fill:var(--rojo)}
.vis{text-align:left;padding:8px 0;border-top:1px dotted var(--tinta)}
.vis p{font-size:.93rem;line-height:1.35;margin:2px 0}
.vis .cu{font:.82rem var(--fellsc);letter-spacing:.04em}
.susp{border:2px solid var(--rojo);padding:8px 10px;margin:8px 0;text-align:left;font-size:.93rem;line-height:1.35;clear:both}
.carta .sus{color:var(--rojo)}
.susp b{font:400 1.05rem var(--madera);color:var(--rojo);display:block}
"""


def _h(f, h):
    return datetime.strptime(f"{f} {h}", "%Y-%m-%d %I:%M %p")


def suspendido(D, id_, fecha, hora, codigo):
    """¿La ausencia es posterior a la votación del Pleno que lo suspendió?"""
    s = (D.get("suspensiones") or {}).get(id_)
    return bool(s) and codigo in ("AUS", "SUS") and _h(fecha, hora) > _h(s["aprobada"], s["hora"]) and (not s.get("hasta") or fecha <= s["hasta"])


def _y(l):
    return l[0] if len(l) == 1 else ", ".join(l[:-1]) + " y " + l[-1]


def votos_clave(D, CONG, APE, fecha, cab):
    V = D.get("votos_clave") or {}
    ev = {(x["camara"], x["fecha"], x["hora"]): x for x in D["eventos"] if x["tipo"] != "ASISTENCIA"}
    piezas = []
    for v in sorted(V.get("votos", []), key=lambda v: v["fecha"], reverse=True):
        x = ev.get((v["camara"], v["fecha"], v["hora"]))
        if not x:  # nunca inventar un voto: si el acta no está, no sale
            continue
        celdas = []
        for c in CONG:
            if c["camara"] != v["camara"]:
                continue
            k = x["votos"].get(c["id"], "REVISAR")
            dice, cl = DICE["SUS"] if suspendido(D, c["id"], v["fecha"], v["hora"], k) else DICE.get(k, (k, "fa"))
            celdas.append(f'<span class="{cl}">{e(APE[c["id"]])}<b>{dice}</b></span>')
        n = x.get("nominal")
        cuenta, fp = "", ""
        if n:
            cuenta = f'{n["si"]} a favor, {n["no"]} en contra, {n["ab"]} {"abstención" if n["ab"] == 1 else "abstenciones"}. '
            fp = f'Fuerza Popular: {n["fp"]}. ' if n.get("fp") else ""
        piezas.append(f'''    <div class="vc"><h3>{e(v["titulo"])}</h3>
      <p>{e(v["que"])}</p>
      <div class="vv">{"".join(celdas)}</div>
      <p class="res">{e(v["resultado"])}. {cuenta}{fp}<a href="{e(x["fuente"])}{"#page=" + str(x["pagina"]) if x.get("pagina") else ""}">Acta, {fecha(v["fecha"])}</a></p></div>''')
    if not piezas:
        return ""
    resto = f'\n    <details class="mas2"><summary>Ver los otros {len(piezas) - 4} votos</summary>\n' + "\n".join(piezas[4:]) + "\n    </details>" if len(piezas) > 5 else "\n".join(piezas[4:])
    return f'''  <section class="sec" id="votos-clave" aria-labelledby="t-vc">
{cab("Votos clave", "t-vc", "¿Cómo votaron los del Cusco?", "Votaciones del Pleno que tocan al Cusco o que marcaron la relación con el Gobierno y la justicia.")}
{chr(10).join(piezas[:4])}{resto}
    <p class="nota">Ciudad Sur eligió estas votaciones. Los totales son los del tablero, sin los votos dichos de palabra.</p>
  </section>'''


def control(D, CONG, APE, fecha, cab):
    K = D.get("control") or {}
    M = K.get("mociones")
    if not M:
        return "", {}
    cols = [("Para fiscalizar", FISCALIZA), ("Comisión especial", ("especial",)), ("Interés nacional", ("interes",)), ("Saludos", ("saludo", "otra"))]
    n = {c["id"]: Counter(m["tipo"] for m in M.get(c["id"], [])) for c in CONG}
    fis = {i: sum(x[t] for t in FISCALIZA) for i, x in n.items()}
    filas = []
    for c in sorted(CONG, key=lambda c: -fis[c["id"]]):
        v = [sum(n[c["id"]][t] for t in ts) for _, ts in cols]
        filas.append(f'        <tr><th>{e(APE[c["id"]])}</th>' + "".join(f'<td{"" if x else chr(32) + "class=" + chr(34) + "cero" + chr(34)}>{f"<b>{x}</b>" if k == 0 else x}</td>' for k, x in enumerate(v)) + "</tr>")
    tot = Counter()
    for x in n.values():
        tot.update(x)
    enc = []
    for c in CONG:
        for m in M.get(c["id"], []):
            if m["encabeza"] and m["tipo"] in FISCALIZA:
                t = CORTO.get((m["camara"], m["num"])) or m["sumilla"][:1] + m["sumilla"][1:110].lower().rsplit(" ", 1)[0] + "…"
                enc.append((m["fecha"], f'      <p><b>{e(APE[c["id"]])}.</b> {e(t)}: {e(ESTADO.get(m["estado"], m["estado"].lower()))}. <i>{fecha(m["fecha"])}</i></p>'))
    enc = [t for _, t in sorted(enc, reverse=True)]
    P = K.get("pedidos") or {}
    ped = []
    con = [(c, P[c["id"]]) for c in CONG if P.get(c["id"])]
    tp = sum((K.get("pedidos_total") or {}).values())
    if K.get("pedidos_al"):
        ped.append(f'    <p class="titulillo">PEDIDOS DE INFORMACIÓN<small>Oficios con que exigen datos a ministerios y otras entidades, según el <a href="{VISOR}">portal de pedidos del Congreso</a></small></p>')
        if con:
            sin = [APE[c["id"]] for c in CONG if not P.get(c["id"])]
            for c, L in con:
                tarde = sum(1 for p in L if p["respuesta"] and p["vence"] and p["respuesta"] > p["vence"])
                resp = sum(1 for p in L if p["respuesta"])
                ped.append(f'    <div class="tipos"><p><b>{e(APE[c["id"]])}: {len(L)} pedidos en el portal.</b> {"Todos tienen" if resp == len(L) else f"{resp} tienen"} respuesta publicada; en {tarde} llegó después del plazo.</p></div>')
            if sin:
                fuera = "".join(f' {e(APE[x["id"]])}, por ejemplo, <a href="{e(x["url"])}">{e(x["texto"])}</a>, que no aparecen.' for x in (D.get("representacion") or {}).get("pedidos_sin_registro", []) if x["id"] in APE)
                ped.append(f'    <p class="nota">De {e(_y(sin))} no figura ninguno. Estas cifras son las del portal del Congreso, que reúne los pedidos registrados, con respuesta o sin ella: {f"{tp:,}".replace(",", " ")} en las dos cámaras. El portal puede estar incompleto.{fuera}</p>')
            for c, L in con:
                ped.append(f'    <details class="mas2"><summary>Ver qué pidió {e(APE[c["id"]])}</summary>')
                for p in L:
                    r_ = f'respondido el {fecha(p["respuesta"])}' + (", fuera de plazo" if p["vence"] and p["respuesta"] > p["vence"] else "") if p["respuesta"] else "sin respuesta publicada"
                    ped.append(f'      <div class="vis"><p>{e(p["sumilla"])}</p><p class="cu">{e(p["entidad"])}. Pedido el {fecha(p["fecha"])}, {r_}</p></div>')
                ped.append("    </details>")
        else:
            ped.append('    <p class="nota">Ninguno figura entre los pedidos registrados en el Congreso.</p>')
    mas = [c for c in CONG if n[c["id"]]["saludo"] > sum(n[c["id"]].values()) / 2]
    nota = "; ".join(f'{n[c["id"]]["saludo"]} de las {sum(n[c["id"]].values())} mociones de {APE[c["id"]]} son saludos' for c in mas)
    html = f'''  <section class="sec" id="control" aria-labelledby="t-ctl">
{cab("Control político", "t-ctl", "¿Fiscalizan al Gobierno?", "Mociones que firmó cada uno, según para qué sirven. Fiscalizar es interpelar, censurar o invitar a ministros, o crear comisiones investigadoras.")}
    <div class="tw tc"><table>
      <thead><tr><th></th>{"".join(f"<th>{t}</th>" for t, _ in cols)}</tr></thead>
      <tbody>
{chr(10).join(filas)}
      </tbody>
    </table></div>
    <p class="nota">{nota + ". " if nota else ""}Firmar no es lo mismo que proponer: la mayoría se firma en grupo.</p>
    <p class="titulillo">LAS QUE ENCABEZAN<small>Mociones para fiscalizar en que su firma va primero</small></p>
    <div class="tipos">
{chr(10).join(enc) or "      <p>Ninguna.</p>"}
    </div>
{chr(10).join(ped)}
    <p class="nota">Portal del Congreso, al {fecha(K["actualizado"])}.</p>
  </section>'''
    return html, fis


def representacion(D, CONG, APE, fecha, cab, ln):
    R = D.get("representacion") or {}
    if not R.get("informes"):
        return "", {}
    inf, sem = R["informes"], R["semanas"]
    pub = D.get("informes") or {}
    visitas = {c["id"]: sorted({p for x in inf.get(c["id"], []) for p in x.get("provincias", [])}) for c in CONG}
    quienes = {p: [APE[c["id"]] for c in CONG if p in visitas[c["id"]]] for p in PROVS}
    nadie = [p for p in PROVS if not quienes[p]]
    l = [f'''  <section class="sec" id="visitas" aria-labelledby="t-vis">
{cab("Semana de representación", "t-vis", "¿A dónde van?", "Cinco días al mes dejan Lima para atender a la población. Esto es lo que cada uno dice haber hecho, según su propio informe.")}
    <div class="guia">''']
    for c in CONG:
        L = inf.get(c["id"], [])
        hechos = [x for x in L if not x.get("exonerada")]
        ex = len(L) - len(hechos)
        falta = len(sem) - len(L)
        small = f"{len(visitas[c['id']])} provincias" + (f"; pidió no hacer la de {'octubre' if any(x.get('exonerada') and x['semana'].endswith('-10') for x in L) else 'un mes'}" if ex else "")
        l.append("      " + ln(APE[c["id"]] + (" (Senado)" if c["camara"] == "S" else ""), f"<b>{len(hechos)}</b> de {len(sem)} informes", falta > 0, small))
    l.append("    </div>")
    tarde = [(APE[c["id"]], [sem[s] for s in sem if s not in {x["semana"] for x in inf.get(c["id"], [])}]) for c in CONG]
    tarde = [(a, s) for a, s in tarde if s]
    if tarde:
        l.append('    <p class="nota">' + " ".join(f'En la ficha oficial de {a} no figura informe de las semanas del {_y(s)}.' for a, s in tarde) + "</p>")
    mapa = (D.get("mapa") or {})
    if mapa.get("provincias"):
        llano = lambda t: t.upper().replace("Ó", "O")
        mx = max(len(v) for v in quienes.values()) or 1
        caminos, textos = [], []
        for p in PROVS:
            g = mapa["provincias"].get(llano(p))
            if not g:
                continue
            k = len(quienes[p])
            caminos.append(f'<path d="{g["d"]}" ' + (f'style="fill:color-mix(in srgb,var(--tinta) {round(8 + 42 * k / mx)}%,transparent)"' if k else 'class="nadie-v" fill="none"') + f'><title>{p}: {k}</title></path>')
            textos.append(f'<text x="{g["x"]}" y="{g["y"] + 8}"{"" if k else chr(32) + "class=" + chr(34) + "nadie-v" + chr(34)}>{k}</text>')
        l.append(f'''    <p class="titulillo">LAS PROVINCIAS QUE VISITARON<small>Cuántos de los seis fueron a cada una entre agosto y noviembre</small></p>
    <figure class="mapa-v" style="margin:0"><svg viewBox="0 0 {mapa["ancho"]} {mapa["alto"]}" role="img" aria-label="Mapa del Cusco con el número de representantes que visitó cada provincia">{"".join(caminos)}{"".join(textos)}</svg></figure>''')
    l.append('    <div class="guia">')
    for p in sorted(PROVS, key=lambda p: (len(quienes[p]), p)):
        q = quienes[p]
        l.append("      " + ln(p, '<span class="nadie">NADIE</span>' if not q else f"<b>{len(q)}</b>", not q, "" if not q else ("los seis" if len(q) == len(CONG) else _y(q))))
    l.append("    </div>")
    DES = R.get("despues") or {}
    if DES:
        l.append('    <p class="titulillo">¿Y DESPUÉS DE LA VISITA?<small>Lo que pasó de la visita a un pedido, una moción o un proyecto</small></p>\n    <div class="tipos">')
        sin = [APE[c["id"]] for c in CONG if not DES.get(c["id"])]
        l += [f'      <p><b>{e(APE[c["id"]])}.</b> {e(DES[c["id"]])}</p>' for c in CONG if DES.get(c["id"])]
        if sin:
            l.append(f'      <p><b>{e(_y(sin))}.</b> No encontramos todavía una moción, un proyecto o un pedido publicado que recoja lo que vieron.</p>')
        l.append("    </div>")
    l.append('    <details class="mas2"><summary>Ver semana por semana, con los informes</summary>')
    for c in CONG:
        l.append(f'      <p class="titulillo">{e(APE[c["id"]].upper())}</p>')
        L = {x["semana"]: x for x in inf.get(c["id"], [])}
        for s, rot in sem.items():
            x = L.get(s)
            if not x:
                l.append(f'      <div class="vis"><p class="cu">{rot}</p><p><i>Sin informe publicado.</i></p></div>')
            elif x.get("exonerada"):
                l.append(f'      <div class="vis"><p class="cu">{rot}</p><p>{e(x["exonerada"])} <a href="{e(x["url"])}">Ver el oficio</a></p></div>')
            else:
                lug = _y(x["provincias"]) + (f'; también {x["fuera"]}' if x.get("fuera") else "")
                l.append(f'      <div class="vis"><p class="cu">{rot}: {e(lug)}</p><p>{e(x["resumen"])} <a href="{e(x["url"])}">{x["actividades"]} actividades, ver el informe</a></p></div>')
    l.append("    </details>")
    nuevos = [APE[c["id"]] for c in CONG if set(pub.get(c["id"], {}).get("pdfs", [])) - {x["url"] for x in inf.get(c["id"], [])}]
    aviso = f' Hay un informe nuevo de {_y(nuevos)} que todavía no incluimos.' if nuevos else ""
    l.append(f'''    <p class="nota">Una provincia cuenta solo si el informe dice que la actividad fue allí. Son sus palabras: no verificamos cada visita.{aviso}</p>
  </section>''')
    return "\n".join(l), {i: len(v) for i, v in visitas.items()}
