#!/usr/bin/env python3
"""Arma Fiscaliza Perú en papel antiguo: una sola hoja larga a partir del objeto DATOS de generar_web.py.

La portada va por prioridades: esta semana, los seis, asistencia, fujimorismo, semana de
representación, control político (las dos en secciones.py), proyectos y atracción parlamentaria. El resto queda plegado en «Más datos». El estilo y la
cabecera salen de web/hoja-base.html; todas las cifras salen de los datos.

Uso:  from hoja import construir; html = construir(DATOS)
      python3 hoja.py datos.json salida.html   (para probar con el DATOS de la web publicada)
"""
import html
import json
import re
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import secciones

BASE = Path(__file__).resolve().parent
e = html.escape


def construir(D, prototipo=False):
    viejo = (BASE / "web" / "hoja-base.html").read_text(encoding="utf-8")
    MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
    def fecha(f, anio=False):
        a, m, d = f[:10].split("-")
        return f"{int(d)} de {MESES[int(m)-1]}" + (f" de {a}" if anio else "")

    ACT = D["actualizado"]
    fin = date.fromisoformat(ACT); ini = fin - timedelta(days=6)
    en_semana = lambda f: f and ini.isoformat() <= f[:10] <= fin.isoformat()

    CONG = D["congresistas"]
    APE = {c["id"]: c["nombre"].split(",")[0].split()[0].capitalize() for c in CONG}
    APE.update({"192": "Holguín", "205": "Márquez", "226": "Pérez", "175": "Espinoza", "201": "López", "305": "Verano"})
    SIG = {"Ahora Nación": "AN", "Juntos por el Perú": "JP", "Partido del Buen Gobierno": "PBG", "Partido Cívico Obras": "PCO", "Fuerza Popular": "FP", "Renovación Popular": "RP"}
    CTX = D["contexto"]["congresistas"]
    VOT = D["redes"]["votacion"]; COA = D["redes"]["coautoria"]

    def cargo(c):
        fem = c["id"] == "205"
        return ("Senador" if c["camara"] == "S" else ("Diputada" if fem else "Diputado")) + " - " + SIG.get(c["partido"], c["partido"])

    # ---------- asistencia desde los pases de lista ----------
    asis, licen, fuera_susp = {}, {}, {}
    SUSP = D.get("suspensiones") or {}
    for c in CONG:
        ev = [x for x in D["eventos"] if x["camara"] == c["camara"] and x["tipo"] == "ASISTENCIA"]
        todos = len(ev)
        ev = [x for x in ev if not secciones.suspendido(D, c["id"], x["fecha"], x["hora"], x["votos"].get(c["id"]))]
        fuera_susp[c["id"]] = todos - len(ev)
        pre = sum(1 for x in ev if x["votos"].get(c["id"]) in ("PRE", "***"))
        asis[c["id"]] = (pre, len(ev), len({x["fecha"] for x in ev}))
        licen[c["id"]] = sum(1 for x in ev if x["votos"].get(c["id"]) in ("LO", "LP", "LE", "LV"))
    prom = {k: v["asistencia"] for k, v in D["contexto"]["camaras"].items()}

    # ---------- proyectos: tipo y estado ----------
    def tipo(t):
        t = t.upper()
        if "REFORMA CONSTITUCIONAL" in t: return "Reforma constitucional"
        if "RESOLUCIÓN LEGISLATIVA" in t or "RESOLUCION LEGISLATIVA" in t: return "Reglamento"
        if re.search(r"DECLARA(R)? (DE |LA |EL )?(INTER[EÉ]S|NECESIDAD|PRIORI)", t): return "Declarativo"
        return "Ley"
    def estado(s):
        s0 = s.upper()
        if "SENADO" in s0: return "Aprobado por Diputados; pasó al Senado"
        if "PUBLICAD" in s0 or s0.startswith("LEY"): return "Es ley"
        if "DICTAMEN" in s0: return "Con dictamen: listo para el Pleno"
        if "COMISI" in s0: return "En comisión"
        if "PRESENTADO" in s0: return "Presentado"
        if "ARCHIV" in s0 or "RETIR" in s0: return "Archivado o retirado"
        return s.capitalize()
    def corto(p):
        r = p.get("resumen")
        if isinstance(r, dict) and r.get("resumen"):
            s = r["resumen"].split(". ")[0].rstrip(".")
            return s if len(s) <= 170 else s[:165].rsplit(" ", 1)[0] + "…"
        t = re.sub(r"^PROPOSICI[ÓO]N\s+(DE\s+)?(LEGISLATIVA\s+|RESOLUCI[ÓO]N LEGISLATIVA\s+)?(DE LA C[ÁA]MARA DE DIPUTADOS\s+|DEL CONGRESO\s+)?(DE\s+)?(QUE\s+)?", "", p["titulo"].strip()).rstrip(". ")
        t = t[:1] + t[1:].lower()
        for a, b in [("perú", "Perú"), ("cusco", "Cusco"), ("constitución política", "Constitución Política"), ("vraem", "VRAEM"), ("pnp", "PNP"),
                     ("academia mayor de la lengua quechua", "Academia Mayor de la Lengua Quechua"), ("decreto legislativo", "Decreto Legislativo"),
                     ("decreto de urgencia", "Decreto de Urgencia"), ("código penal", "Código Penal"), ("código procesal penal", "Código Procesal Penal"), ("policía nacional", "Policía Nacional")]:
            t = t.replace(a, b)
        t = re.sub(r"\bley (\d)", r"Ley \1", t)
        return t if len(t) <= 150 else t[:145].rsplit(" ", 1)[0] + "…"
    PROP = {c["id"]: [] for c in CONG}
    for p in D["proyectos"]:
        for i, rol in (p.get("cusco") or {}).items():
            if rol == "Autor principal" and i in PROP:
                PROP[i].append(p)
    for i in PROP: PROP[i].sort(key=lambda p: p["fecha"], reverse=True)
    TIPOS = ["Ley", "Declarativo", "Reforma constitucional", "Reglamento"]

    # ---------- intermediación y fujimorismo ----------
    def inter(c):
        m = COA[c["camara"]]["metricas"].get(c["id"], {})
        return m.get("intermediacion", 0) or 0, m.get("puesto_intermediacion"), len(COA[c["camara"]]["nodos"]), m.get("fuera_de_bancada", 0) or 0, m.get("mediana_fuera_camara")
    def fp(c): return VOT[c["camara"]]["metricas"].get(c["id"], {}).get("acuerdo_por_bancada", {}).get("FP")
    lados = {p["id"]: (p["como_a"], p["como_b"]) for p in VOT["D"]["lados"]["puntos"]}
    n_lados = VOT["D"]["lados"]["votaciones"]

    num = lambda x, d=0: (f"{x:.{d}f}").replace(".", ",")

    # ---------- esta semana ----------
    ag = D["agenda"]
    agD = ag["D"]; ptsD = agD["puntos"]
    sobre = [p for p in ptsD if p.get("menciona_cusco") or p.get("provincias")]
    firmados = [p for p in ptsD if p.get("cusqueños")]
    agS = ag.get("S", {}); ptsS = agS.get("puntos", [])
    sobreS = [p for p in ptsS if p.get("menciona_cusco") or p.get("provincias")]
    def asunto_ag(p):
        t = re.sub(r"\s+", " ", p["texto"])
        m = re.match(r"(Moción \d+)", t)
        que = re.search(r"(?:proponen?|propone) que (.*?)(?:,| por el plazo| con la finalidad|$)", t)
        cus = ", ".join(APE.get(i, i) for i in p.get("cusqueños", []))
        prov = ", ".join(x.title().replace("Convencion", "Convención") for x in p.get("provincias", []))
        desc = (que.group(1) if que else t[:140]).strip()
        desc = desc[:1].upper() + desc[1:]
        return (m.group(1) if m else p["seccion"]), desc, prov, cus

    men = [m for m in D["menciones"] if en_semana(m["fecha"])]
    nuevos = [p for p in D["proyectos"] if en_semana(p["fecha"]) and any(r == "Autor principal" for r in (p.get("cusco") or {}).values())]
    coaut = [p for p in D["proyectos"] if en_semana(p["fecha"]) and not any(r == "Autor principal" for r in (p.get("cusco") or {}).values()) and p.get("cusco")]
    interv = [i for i in D["intervenciones"] if en_semana(i["fecha"])]
    ses = {}
    for x in D["eventos"]:
        if en_semana(x["fecha"]) and x["tipo"] == "ASISTENCIA":
            ses.setdefault((x["camara"], x["fecha"]), []).append(x)

    def ln(n, v, mal=False, small=""):
        return f'<div class="ln{" mal" if mal else ""}"><span class="n">{n}{f"<small>{small}</small>" if small else ""}</span><span class="p"></span><span class="v">{v}</span></div>'

    rango = (f"del {int(ini.day)} al {fecha(fin.isoformat())}" if ini.month == fin.month else f"del {fecha(ini.isoformat())} al {fecha(fin.isoformat())}")

    # titulares de la semana: la agenda sobre el Cusco, los proyectos nuevos y el Pleno
    grupos, piezas = {}, []
    for p in sobre:
        t_ = re.sub(r"\s+([.,;])", r"\1", re.sub(r"\s+", " ", p["texto"]))
        pl_ = re.match(r"(Proposici(?:ón|ones) legislativas? [\d, y]+)\. Se propone (.+?)(?:\.\s|$)", t_)
        if pl_:  # proyectos de ley: número y lo que proponen, sin la lista de departamentos
            varias = pl_.group(1).startswith("Proposiciones")
            que = re.sub(r" en los departamentos de .*?, para ", ", para ", pl_.group(2)).replace(",,", ",")
            lug = ", ".join(x.title().replace("Convencion", "Convención") for x in p.get("provincias", [])) or "el Cusco"
            piezas.append(f'{"las proposiciones" if varias else "la proposición"}{e(pl_.group(1).split(" ", 1)[1].join([" ", ""]))} {"proponen" if varias else "propone"} {e(que)} (el texto menciona {e(lug)})')
            continue
        a_, desc, prov, cus = asunto_ag(p)
        m_ = re.search(r"Comisi[oó]n especial[^,.;]*?(Apur[ií]mac|$)", desc)
        clave = (prov, "VRAEM" if "VRAEM" in p["texto"] else (m_.group(0)[:40] if m_ else desc[:60]))
        g = grupos.setdefault(clave, {"n": [], "desc": desc, "prov": prov, "cus": set()})
        g["n"].append(a_.replace("Moción ", "")); g["cus"].update(c for c in cus.split(", ") if c)
    for (prov, k), g in grupos.items():
        que = "formar la Comisión especial del VRAEM" if k == "VRAEM" else g["desc"][:1].lower() + g["desc"][1:]
        nums = (("las mociones " + " y ".join(g["n"])) if len(g["n"]) > 1 else "la moción " + g["n"][0])
        piezas.append(f'{nums} piden {e(que)}, que incluye {e(prov) or "al Cusco"}' + (f'; las firma {e(", ".join(sorted(g["cus"])))}' if g["cus"] else ""))
    senado = (f' El Senado ({fecha(agS["fecha"])}) no tiene ninguno.' if ptsS and not sobreS else (f' En el Senado, {len(sobreS)}.' if sobreS else ""))
    tit = []
    tit.append((str(len(sobre)), True, f'<b>{"asunto" if len(sobre)==1 else "asuntos"} sobre el Cusco</b> en la agenda del Pleno de Diputados del {fecha(agD["fecha"])}: ' + "; ".join(piezas) + '.',
                f'De {len(ptsD)} asuntos en total, algún cusqueño firma {len(firmados)}.{senado} <a href="{e(agD["fuente"])}">Ver la agenda</a>'))
    if nuevos:
        partes = []
        for p in nuevos:
            aut_ = " y ".join(APE[i] for i, r in p["cusco"].items() if r == "Autor principal")
            toca = any(m["ref"] == p["numero"] for m in men)
            c_ = corto(p); c_ = c_[:1].lower() + c_[1:]
            partes.append(f'<b>{e(aut_)}</b> (<a href="{e(p["pdf"])}">{p["numero"][:5]}</a>) {e(c_)}' + (' <span class="rojo">- menciona al Cusco</span>' if toca else ""))
        tit.append((str(len(nuevos)), False, f'<b>{"proyecto nuevo" if len(nuevos)==1 else "proyectos nuevos"}</b> de los seis: ' + "; ".join(partes) + ".",
                    f'Además firmaron {len(coaut)} como coautores.' if coaut else ""))
    def hablo(i):
        return f'{APE[i["congresista"]]} sobre {e(i["tema"])}' if i.get("tema") else f'{APE[i["congresista"]]}, el {fecha(i["fecha"])} (tema por resumir)'
    if interv:
        tit.append((str(len(interv)), False, f'<b>{"intervención" if len(interv)==1 else "intervenciones"}</b> de los seis en el Pleno: ' + "; ".join(hablo(i) for i in interv) + ".", ""))
    else:
        det = []
        for (cam, f_), evs in sorted(ses.items()):
            for c in [c for c in CONG if c["camara"] == cam]:
                det.append(f'{APE[c["id"]]} estuvo en {sum(1 for x in evs if x["votos"].get(c["id"]) in ("PRE","***"))} de {len(evs)} pases de lista del {"Senado" if cam=="S" else "Pleno"} el {fecha(f_)}')
        sin_d = not any(k[0] == "D" for k in ses)
        tit.append(("0", True, '<b>intervenciones</b> de los seis en el Pleno.' + (" Diputados no tuvo sesión de Pleno." if sin_d else ""), ("; ".join(det) + ".") if det else ""))
    semana = [f'''  <section class="sec titulares" id="semana" aria-labelledby="t-semana">
        <h2 class="ant6" id="t-semana">Esta semana, {rango}</h2>
        <div class="tits">''']
    for n_, rojo, txt, peq in tit:
        semana.append(f'      <div class="tit"><span class="n{" r" if rojo else ""}">{n_}</span><p>{txt}{f"<small>{peq}</small>" if peq else ""}</p></div>')
    semana.append("    </div>\n  </section>")

    # ---------- asistencia rápida ----------
    filas = sorted(CONG, key=lambda c: -asis[c["id"]][0] / asis[c["id"]][1])
    asi = ['''  <section class="sec chica" id="asistencia" aria-labelledby="t-asis">
        <div class="cab"><p class="ant">Asistencia</p><h2 id="t-asis">¿Van al Pleno?</h2><p class="sub">Pases de lista que respondieron. En rojo, bajo el promedio de su cámara.</p></div>
        <div class="guia">''']
    for c in filas:
        pre, tot, _ = asis[c["id"]]; pc = 100 * pre / tot
        asi.append("      " + ln(APE[c["id"]] + (" (Senado)" if c["camara"] == "S" else ""), f"<b>{pre}</b> de {tot} - {num(pc)}%" + ("*" if licen[c["id"]] else ""), pc < prom[c["camara"]]))
    dD = next(asis[c["id"]] for c in CONG if c["camara"] == "D"); dS = next(asis[c["id"]] for c in CONG if c["camara"] == "S")
    con_lic = sorted((c for c in CONG if licen[c["id"]]), key=lambda c: -licen[c["id"]])
    pie = "; ".join(f'{APE[c["id"]]}, {licen[c["id"]]} de {asis[c["id"]][1] - asis[c["id"]][0]}' for c in con_lic)
    asi.append("    </div>" + (f'\n        <p class="nota">* Faltas con licencia: {pie}. El porcentaje las cuenta como faltas.</p>' if con_lic else "")
               + "".join(f'\n        <p class="nota">El Pleno suspendió a {APE[i]} por {s_["dias"]} días el {fecha(s_["aprobada"])}. No se cuentan los {fuera_susp.get(i, 0)} pases de lista posteriores.</p>' for i, s_ in SUSP.items() if i in APE and not s_.get("hasta")) + "\n      </section>")

    # ---------- autoría ----------
    tot_prop = sum(len(v) for v in PROP.values())
    cuenta_t = {t: sum(1 for v in PROP.values() for p in v if tipo(p["titulo"]) == t) for t in TIPOS}
    rc = D["recorrido"]["camaras"]["D"]
    aut = [f'''  <section class="sec" id="proyectos" aria-labelledby="t-aut">
        <div class="cab"><p class="ant">Autoría</p><h2 id="t-aut">Los proyectos que presentan</h2><p class="sub">Solo los que firmaron como autores principales: {tot_prop} entre los seis. Cada uno con su tipo y el punto en que está.</p></div>
        <div class="tipos">
          <p><b>Ley</b> - crea, cambia o deroga una norma que obliga a todos. {cuenta_t["Ley"]} de {tot_prop}.</p>
          <p><b>Declarativo</b> - declara algo «de interés nacional» o «de necesidad pública». No obliga a nadie ni asigna dinero: queda como un pedido al Ejecutivo. {cuenta_t["Declarativo"]} de {tot_prop}.</p>
          <p><b>Reforma constitucional</b> - cambia la Constitución; necesita más votos y dos votaciones. {cuenta_t["Reforma constitucional"]} de {tot_prop}.</p>
          <p><b>Reglamento</b> - cambia las reglas internas del Congreso; no es una ley. {cuenta_t["Reglamento"]} de {tot_prop}.</p>
        </div>
        <p class="nota">Cada proyecto pasa por estas etapas: presentado, en comisión, con dictamen, aprobado en el Pleno y publicado como ley. En toda la Cámara de Diputados, de {rc["total"]} proyectos, {rc["por_etapa"][4]} {"es ley" if rc["por_etapa"][4]==1 else "son ley"} y {rc["por_etapa"][1]} siguen en comisión.</p>''']
    for c in sorted(CONG, key=lambda c: -len(PROP[c["id"]])):
        v = PROP[c["id"]]
        if not v:
            aut.append(f'    <div class="autor vacio"><b>{APE[c["id"]]}</b> <span>no presentó proyectos como autor principal.</span></div>')
            continue
        ct = {t: sum(1 for p in v if tipo(p["titulo"]) == t) for t in TIPOS}
        NOM = {"Ley": ("ley", "leyes"), "Declarativo": ("declarativo", "declarativos"),
               "Reforma constitucional": ("reforma constitucional", "reformas constitucionales"), "Reglamento": ("cambio al reglamento", "cambios al reglamento")}
        det = ", ".join(f"{n} {NOM[t][n > 1]}" for t, n in ct.items() if n)
        det = det[:1].upper() + det[1:]
        avanz = [p for p in v if estado(p["estado"]) not in ("En comisión", "Presentado")]
        aut.append(f'    <details class="autor"><summary><b>{APE[c["id"]]}</b><span class="cuantos">{len(v)}</span><span class="resu">{det}.{" " + str(len(avanz)) + " avanzó más allá de la comisión." if len(avanz)==1 else (" " + str(len(avanz)) + " avanzaron más allá de la comisión." if avanz else " Todos siguen en comisión o recién presentados.")}</span></summary><ol class="pls">')
        for p in v:
            t = tipo(p["titulo"]); es = estado(p["estado"])
            aut.append(f'      <li><p>{e(corto(p))}</p><small><a href="{e(p["pdf"])}">N.° {p["numero"][:5]}</a> - <span class="tipo{" decl" if t=="Declarativo" else ""}">{t}</span> - <span class="est{" av" if es not in ("En comisión","Presentado") else ""}">{es}</span></small></li>')
        aut.append("    </ol></details>")
    aut.append("  </section>")

    # ---------- red de coautorías (solo en la portada general) ----------
    BANC = {"FP": "Fuerza Popular", "RP": "Renovación Popular", "PCO": "Cívico Obras", "AN": "Ahora Nación", "JP": "Juntos por el Perú", "PBG": "Buen Gobierno"}
    def red_svg():
        R = COA["D"]; W, H = R.get("ancho", 960), R.get("alto", 720)
        N = {n["id"]: n for n in R["nodos"]}
        cus = {n["id"] for n in R["nodos"] if n["cusco"]}
        uno = {c["id"] for c in CONG if c["camara"] == "D" and inter(c)[0] > 0}
        rad = lambda n: round(2.6 + (n["inter"] ** .5) * 26, 1)
        dentro, entre, rojo = [], [], []
        for a in R["aristas"]:
            x, y = N[a["a"]], N[a["b"]]
            d = f'M{x["x"]:.0f} {x["y"]:.0f}L{y["x"]:.0f} {y["y"]:.0f}'
            if x["bancada"] == y["bancada"]: dentro.append(d)
            elif a["a"] in uno or a["b"] in uno: rojo.append(d)
            else: entre.append(d)
        cx0, cy0 = W / 2, H / 2
        eti = []
        for g in R["grupos"]:
            lx, ly, anc = g["x"], (g["y"] - g["r"] - 12 if g["y"] < cy0 + 100 else g["y"] + g["r"] + 32), "middle"
            eti.append(f'<circle class="rb" cx="{g["x"]:.0f}" cy="{g["y"]:.0f}" r="{g["r"]:.0f}"/><text class="rt" x="{lx:.0f}" y="{ly:.0f}" text-anchor="{anc}">{e(BANC.get(g["bancada"], g["bancada"]))} ({g["miembros"]})</text>')
        top = max(R["nodos"], key=lambda n: n["inter"])
        nod = []
        for n in sorted(R["nodos"], key=lambda n: n["id"] in cus):
            k = "rc" if n["id"] in cus else ("rz" if n is top else "rn")
            nod.append(f'<circle class="{k}" cx="{n["x"]:.0f}" cy="{n["y"]:.0f}" r="{rad(n)}"/>')
        lab = []
        for n in R["nodos"]:
            if n["id"] in cus or n is top:
                nom = APE.get(n["id"]) or n["nombre"].split()[0].capitalize()
                dx, dy, anc = {"Zunini": (0, rad(n) + 30, "middle"), "Márquez": (-rad(n) - 8, 10, "end"), "Pérez": (rad(n) + 6, -8, "start")}.get(nom, (0, -rad(n) - 8, "middle"))
                lab.append(f'<text class="{"rl" if n["id"] in cus else "rl z"}" x="{n["x"] + dx:.0f}" y="{n["y"] + dy:.0f}" text-anchor="{anc}">{e(nom)}</text>')
        return f'''    <figure class="red">
          <svg viewBox="-20 -40 {W + 40} {H + 90}" role="img" aria-label="Red de coautorías de los {len(N)} diputados, agrupados por bancada. Los puntos más grandes unen más bancadas. Los cusqueños, en rojo.">
            <g class="rd"><path d="{"".join(dentro)}"/></g>
            <g class="re"><path d="{"".join(entre)}"/></g>
            <g class="rr"><path d="{"".join(rojo)}"/></g>
            {"".join(eti)}
            {"".join(nod)}
            {"".join(lab)}
          </svg>
          <figcaption>Cada punto es un diputado; cada línea, al menos un proyecto firmado juntos. Cuanto más grande el punto, más bancadas une. En rojo, los cusqueños; las líneas rojas son las firmas con otras bancadas de los que sí unen ({e(" y ".join(sorted(APE[i] for i in uno)))}). El que más une es {e(top["nombre"].split()[0].capitalize())}.</figcaption>
        </figure>'''

    # ---------- intermediación ----------
    pu = ['''  <section class="sec" id="puentes" aria-labelledby="t-pue">
        <div class="cab"><p class="ant">Intermediación</p><h2 id="t-pue">Atracción parlamentaria</h2></div>
        <div class="recuadro explica">
          <p class="sc">Qué mide</p>
          <p>Imagina a todos los diputados unidos por los proyectos que firman juntos. La intermediación cuenta cuántas veces alguien queda en el camino entre dos colegas que no firman entre sí. Quien tiene un valor alto tiene <b>atracción parlamentaria</b>: varios de los caminos más cortos entre colegas pasan por su firma, aunque no sea la única conexión entre ellos. Quien tiene cero puede firmar con muchos, pero sus coautores ya firman entre sí sin pasar por él.</p>
        </div>
        <div class="guia">''']
    for c in sorted(CONG, key=lambda c: -inter(c)[0]):
        v, pto, n, fuera, med = inter(c)
        val = f"<b>{pto}.°</b> de {n}" if v > 0 else "sin atracción"
        pu.append("      " + ln(APE[c["id"]] + (" (Senado)" if c["camara"] == "S" else ""), val, v == 0, f"{num(fuera,1)}% de sus firmas con otras bancadas"))
    medD = inter(next(c for c in CONG if c["camara"] == "D"))[4]
    pu.append(f'''    </div>
        <p class="nota">El puesto compara con los {len(COA["D"]["nodos"])} diputados (o los {len(COA["S"]["nodos"])} senadores). Para comparar, la mitad de los diputados firma con otras bancadas menos del {num(medD,1)}% de las veces.</p>
      </section>''')
    pu[-1] = pu[-1][:pu[-1].rindex("  </section>")] + red_svg() + "\n  </section>"

    # ---------- secciones armadas con los datos (antes eran fijas en el prototipo) ----------
    NOMB = {v: k for k, v in SIG.items()}
    FEM = {"205"}
    def quien(c, art=False):
        f = c["id"] in FEM
        q = "senadora" if c["camara"] == "S" and f else "senador" if c["camara"] == "S" else "diputada" if f else "diputado"
        return (("la " if f else "el ") + q) if art else q
    pctf = lambda x: num(x, 0 if abs(x - round(x)) < .05 else 1)
    def cab(ant, id_, tit, sub):
        return f'''    <div class="cab"><p class="ant">{ant}</p><h2 id="{id_}">{tit}</h2><p class="sub">{sub}</p></div>'''

    # Fujimorismo
    fpc = sorted([c for c in CONG if fp(c) is not None], key=lambda c: -fp(c))
    fuji = [f'''  <section class="sec" id="fujimorismo" aria-labelledby="t-fuji">
{cab("Fujimorismo", "t-fuji", '¿Votan como Fuerza Popular? <span class="aclara">(Posible apoyo al Oficialismo)</span>', "Porcentaje de votaciones en que cada representante votó igual que la bancada fujimorista.")}''']
    if fpc:
        t_, b_ = fpc[0], fpc[-1]
        fuji.append(f'''    <div class="recuadro">
      <p class="it">Se hace saber que quien más coincide con el fujimorismo es {quien(t_, True)}</p>
      <p style="font:400 2.6rem/1 var(--madera);margin:4px 0">{e(APE[t_["id"]].upper())}</p>
      <p class="it">que votó igual que Fuerza Popular en el {round(fp(t_))}% de las votaciones. {"La" if b_["id"] in FEM else "El"} que menos, {quien(b_, True)} {e(APE[b_["id"]])}, con {round(fp(b_))}%.</p>
    </div>
    <div class="guia">''')
        for c in fpc:
            v_ = round(fp(c))
            fuji.append("      " + ln(APE[c["id"]], f"<b>{v_}%</b>", c is t_, f'{quien(c)}, {SIG.get(c["partido"], c["partido"])}'))
            fuji.append(f'      <div class="escala" aria-hidden="true"><i style="width:{v_}%"></i></div>')
        fuji.append('''    </div>
    <div class="reglilla"><span>0%</span><span>la mitad</span><span>100%</span></div>''')
    LA, LB = VOT["D"]["lados"].get("a", "FP"), VOT["D"]["lados"].get("b", "JP")
    con_lado = [c for c in CONG if lados.get(c["id"]) and sum(lados[c["id"]])]
    if con_lado:
        fuji.append(f'''    <p class="nota">Coincidir no siempre es apoyar: muchas votaciones se aprueban casi sin oposición. Por eso importa más lo que hicieron cuando {LA} y {LB} votaron distinto.</p>
    <p class="titulillo">CUANDO {LA} Y {LB} VOTAN DISTINTO<small>{n_lados} votaciones de Diputados en que se separaron</small></p>
    <div class="guia">''')
        for c in sorted(con_lado, key=lambda c: (-lados[c["id"]][1] / sum(lados[c["id"]]), -sum(lados[c["id"]]))):
            a_, b2 = lados[c["id"]]
            v_ = f"con {LB} {b2} de {a_ + b2}" if not a_ else (f"con {LA} {a_} de {a_ + b2}" if not b2 else f"{b2} con {LB}, {a_} con {LA}")
            fuji.append("      " + ln(APE[c["id"]], v_))
        fuji.append("    </div>")
    fuji.append("  </section>")
    fuji = "\n".join(fuji)

    ctl, FIS = secciones.control(D, CONG, APE, fecha, cab)
    vis, VIS = secciones.representacion(D, CONG, APE, fecha, cab, ln)

    # Cómo votan con su bancada y a qué bancada se parecen
    leal = [(c, VOT[c["camara"]]["metricas"].get(c["id"], {})) for c in CONG]
    leal = [(c, m) for c, m in leal if m.get("lealtad") is not None]
    leal.sort(key=lambda x: -x[1]["lealtad"])
    votos = [f'''  <section class="sec" id="votos" aria-labelledby="t-votos">
{cab("Votaciones", "t-votos", "Cómo votan", "Con qué frecuencia cada uno vota igual que la mayoría de su bancada.")}
    <div class="guia">''']
    minl = min((m["lealtad"] for _, m in leal), default=0)
    for c, m in leal:
        votos.append("      " + ln(APE[c["id"]] + (" (Senado)" if c["camara"] == "S" else ""), f'<b>{pctf(m["lealtad"])}%</b>', m["lealtad"] == minl and minl < 90))
    bancs = sorted({b for _, m in leal for b in m.get("acuerdo_por_bancada", {})})
    votos.append(f'''    </div>
    <p class="titulillo">¿A QUIÉN SE PARECEN?<small>Porcentaje de votaciones en que coincidió con cada bancada. En rojo, la más parecida; subrayada, la propia.</small></p>
    <div class="tw"><table>
      <thead><tr><th></th>{"".join(f"<th>{b}</th>" for b in bancs)}</tr></thead>
      <tbody>''')
    otra = []
    for c, m in leal:
        ab = m.get("acuerdo_por_bancada", {}); propia = SIG.get(c["partido"]); top = max(ab, key=ab.get) if ab else None
        if top and propia in ab and top != propia and round(ab[top]) > round(ab[propia]):
            otra.append(f'{APE[c["id"]]}, de {c["partido"]}, votó más parecido a {NOMB.get(top, top)} ({round(ab[top])}%) que a su propia bancada ({round(ab[propia])}%)')
        celdas = "".join(f'<td{(" class=" + chr(34) + " ".join(x for x in ("top" if b == top else "", "propia" if b == propia else "") if x) + chr(34)) if b in (top, propia) else ""}>{round(ab[b]) if b in ab else "-"}</td>' for b in bancs)
        votos.append(f'        <tr><th>{APE[c["id"]]}</th>{celdas}</tr>')
    votos.append(f'''      </tbody>
    </table></div>
    <p class="nota">{("; ".join(otra) + ".") if otra else "Todos votan más parecido a su propia bancada que a cualquier otra."}</p>
  </section>''')
    votos = "\n".join(votos)

    # Territorio: veces que nombraron cada provincia
    PROVS = ["Acomayo", "Anta", "Calca", "Canas", "Canchis", "Chumbivilcas", "Cusco", "Espinar", "La Convención", "Paruro", "Paucartambo", "Quispicanchi", "Urubamba"]
    llano = lambda t: t.upper().replace("Ó", "O").replace("Á", "A").replace("É", "E").replace("Í", "I").replace("Ú", "U")
    cprov = Counter(llano(m["prov"]) for m in D.get("menciones", []))
    PR = sorted([[p_, cprov.get(llano(p_), 0)] for p_ in PROVS], key=lambda r_: (-r_[1], r_[0]))
    nadie = [p_ for p_, n_ in PR if not n_]
    terr = f'''  <section class="sec" id="territorio" aria-labelledby="t-terr">
{cab("Territorio", "t-terr", "Las trece provincias", "Veces que cada provincia del Cusco fue nombrada por sus representantes, en proyectos o en el Pleno. Un palote por vez.")}
    <div class="guia" id="prov"></div>
  </section>'''

    # Temas de los proyectos propios y las intervenciones
    ctem = Counter()
    for v in PROP.values():
        for p in v: ctem.update(p.get("temas") or [])
    for i in D.get("intervenciones", []):
        if i["congresista"] in PROP: ctem.update(i.get("temas") or [])
    NT = D.get("temas", {})
    tem = [f'''  <section class="sec" id="temas" aria-labelledby="t-temas">
{cab("Temas", "t-temas", "De qué se ocupan", "Proyectos propios e intervenciones en el Pleno de los seis, según su tema, del más al menos tratado.")}
    <div class="guia">''']
    for k, n_ in ctem.most_common():
        tem.append("      " + ln(e(NT.get(k, k)), f"<b>{n_}</b>", k in ("salud", "educacion") and n_ <= 5))
    bajos = [f'{NT[k]} ({ctem.get(k, 0)})' for k in ("salud", "educacion") if k in NT and ctem.get(k, 0) <= 5]
    tem.append("    </div>" + (f'\n    <p class="nota">{" y ".join(bajos)} {"están" if len(bajos) > 1 else "está"} entre los temas menos tratados.</p>' if bajos else "") + "\n  </section>")
    tem = "\n".join(tem)

    # Quién habla
    chab = Counter(i["congresista"] for i in D.get("intervenciones", []))
    hab = [f'''  <section class="sec" id="habla" aria-labelledby="t-habla">
{cab("Diario de Debates", "t-habla", "Quién habla", "Veces que cada uno tomó la palabra en el Pleno, según la transcripción oficial.")}
    <div class="guia">''']
    minh = min(chab.get(c["id"], 0) for c in CONG)
    for c in sorted(CONG, key=lambda c: -chab.get(c["id"], 0)):
        n_ = chab.get(c["id"], 0)
        hab.append("      " + ln(APE[c["id"]], f'<b>{n_}</b> {"vez" if n_ == 1 else "veces"}', n_ == minh))
    hab.append("    </div>\n  </section>")
    hab = "\n".join(hab)

    # Recorrido de los proyectos de toda la cámara y los recién presentados
    pe = rc["por_etapa"]
    ETQ = ["Presentados", "En comisión", "Con dictamen", "Aprobados en el Pleno", "Publicados como ley", "Archivados o retirados"]
    frac = pe[1] / rc["total"] if rc["total"] else 0
    dice = next((t for lim, t in ((.85, "Nueve de cada diez"), (.75, "Cuatro de cada cinco"), (.65, "Siete de cada diez"), (.55, "Más de la mitad")) if frac >= lim), "Una parte")
    recientes = sorted((p for v in PROP.values() for p in v), key=lambda p: p["fecha"], reverse=True)[:3]
    reco = [f'''  <section class="sec" id="recorrido" aria-labelledby="t-reco">
{cab("Movimiento de proyectos", "t-reco", "Lo que proponen", "Dónde está cada proyecto de la Cámara de Diputados.")}
    <div class="recorrido" role="img" aria-label="De {rc["total"]} proyectos, {pe[1]} en comisión">{"".join(f'<i class="{k}" style="flex:{n_}"></i>' for k, n_ in zip(["o", "c", "o", "r", "r", "o"], pe))}</div>
    <div class="guia">''']
    for n_, v_ in zip(ETQ, pe):
        reco.append("      " + ln(n_, f"<b>{v_}</b>", n_ == "Publicados como ley" and not v_))
    reco.append(f'''    </div>
    <p class="nota">{rc["total"]} proyectos en la Cámara de Diputados, al {fecha(ACT)}. {dice} siguen en comisión.</p>''')
    if recientes:
        reco.append('    <p class="titulillo">RECIÉN PRESENTADOS<small>por los representantes del Cusco</small></p>\n    <div class="guia">')
        for p in recientes:
            aut_ = " y ".join(APE[i] for i, r_ in p["cusco"].items() if r_ == "Autor principal" and i in APE)
            reco.append("      " + ln(f'<a href="{e(p["pdf"])}">N.° {p["numero"][:5]}</a>', f'{e(aut_)}, {fecha(p["fecha"])}'))
        reco.append("    </div>")
    reco.append("  </section>")
    reco = "\n".join(reco)

    # Escríbele: el ciudadano pone su nombre, el asunto y su mensaje; la carta se arma debajo
    COPIA = "contacto@ciudadsur.pe"   # Ciudad Sur recibe copia para seguir las respuestas
    CARTAS = [{"n": APE[c["id"]], "s": ("Señora " if c["id"] in FEM else "Señor ") + quien(c) + " " + APE[c["id"]] + ":",
               "m": (D.get("contacto", {}).get(c["id"]) or {}).get("correo")} for c in CONG]
    escribe = f'''  <section class="sec" id="escribele" aria-labelledby="t-esc">
{cab("Correspondencia", "t-esc", "Escríbele", "Elige a quién, escribe tu nombre, el asunto y tu mensaje. La carta se arma abajo mientras escribes.")}
    <div class="botones" role="group" aria-label="Destinatario">{"".join(f'<button class="boton{" lleno" if k == 0 else ""}" type="button" data-i="{k}" aria-pressed="{"true" if k == 0 else "false"}">{e(x["n"])}</button>' for k, x in enumerate(CARTAS))}</div>
    <div class="campos">
      <label for="c-nom">Tu nombre</label><input id="c-nom" type="text" autocomplete="name" maxlength="80">
      <label for="c-asu">Asunto</label><input id="c-asu" type="text" maxlength="120">
      <label for="c-txt">Tu mensaje</label><textarea id="c-txt" rows="6" maxlength="4000"></textarea>
    </div>
    <div class="misiva" id="carta" aria-live="polite"></div>
    <div class="botones"><button class="boton lleno" type="button" id="copiar">Copiar la carta</button><a class="boton" id="correo" href="#">Enviar por correo</a></div>
    <p class="nota" id="c-aviso">Se abre en tu propio correo para que lo revises y lo envíes tú. Ciudad Sur ({COPIA}) va en copia para hacer seguimiento de las respuestas. Esta página no guarda nada.</p>
  </section>'''

    mas_html = "\n".join([votos, terr, tem, hab, reco, f'  <p class="nota completo"><a href="completo.html">Versión completa con buscador, agenda y ficha de cada representante</a></p>'])

    cab_a = viejo.index('<header class="cabecera">'); cab_b = viejo.index("</header>") + len("</header>")
    cabecera = viejo[cab_a:cab_b]
    cabeza = viejo[:viejo.index('<div class="hoja">')]
    pie_a = viejo.index("<footer"); pie_b = viejo.index("</footer>") + len("</footer>")
    pie = viejo[pie_a:pie_b]

    css_extra = """
    .cab h2 .aclara{display:block;font:italic 400 1.15rem/1.3 var(--fell);letter-spacing:0;margin-top:6px}
    /* ===== portada por prioridades: esta semana, los seis, asistencia, autoría, puentes y fujimorismo ===== */
    .guia{grid-template-columns:minmax(0,1fr)}
    .titulares .tit p small{display:block;font-style:italic;font-size:.8rem;color:var(--gris);margin-top:3px;line-height:1.25}
    .titulares .tit p b{font-weight:700}
    .titulares .tit{align-items:start}
    .titulares .tit .n{padding-top:2px}
    .semana{text-align:left}
    .semana .ant6{text-align:center}
    .dest{display:grid;grid-template-columns:auto 1fr;gap:12px;align-items:center;padding:2px 0 6px}
    .grande-n{font:400 3.4rem/.85 var(--madera);margin:0}
    .dest p{font-size:1rem;line-height:1.3}
    .dest b{font:400 1.05rem var(--negrita);letter-spacing:.01em}
    .semana .asunto{border:0;padding:4px 0;font-size:.95rem;line-height:1.35}
    .semana .asunto b{display:inline;font:400 .95rem var(--madera)}
    .semana .asunto i{color:var(--gris)}
    .semana .nota{text-align:left;margin:4px 0 0;max-width:none;font-size:.9rem}
    .sub-sem{font:.9rem var(--fellsc);letter-spacing:.1em;text-align:center;margin:12px 0 2px;border-top:1px solid color-mix(in srgb,var(--tinta) 30%,transparent);padding-top:10px}
    .medio-n{font:400 1.35rem/1.05 var(--negrita);letter-spacing:.03em;margin-top:4px}
    .asunto{text-align:left;padding:8px 0;border-bottom:1px dotted var(--tinta)}
    .asunto b{font:400 1rem var(--madera);display:block}
    .asunto span{display:block;font-size:.98rem;line-height:1.3}
    .asunto small{display:block;font-style:italic;font-size:.86rem;color:var(--gris)}
    .hechos{text-align:left}
    .hecho{display:grid;grid-template-columns:3.8rem 1fr;gap:8px;padding:6px 0;border-bottom:1px solid color-mix(in srgb,var(--tinta) 25%,transparent)}
    .hecho .d{font:.74rem/1.2 var(--fellsc);letter-spacing:.04em;padding-top:3px}
    .hecho p{font-size:.92rem;line-height:1.32}
    .hecho p b{font:400 .98rem var(--madera)}
    .ln small{display:block;font-style:italic;font-size:.8rem;color:var(--gris);line-height:1.2}
    .tipos{text-align:left;margin:4px 0 8px}
    .tipos p{font-size:.95rem;line-height:1.35;padding:5px 0;border-bottom:1px dotted var(--tinta)}
    .tipos b{font:400 .98rem var(--madera)}
    details.autor{text-align:left;border-bottom:2px solid var(--tinta)}
    details.autor summary{list-style:none;cursor:pointer;display:grid;grid-template-columns:1fr auto;gap:0 10px;padding:10px 0}
    details.autor summary::-webkit-details-marker{display:none}
    details.autor summary b{font:400 1.3rem/1 var(--madera)}
    details.autor summary b{grid-column:1;grid-row:1}
    details.autor summary .cuantos{font:400 1.5rem/1 var(--madera);grid-column:2;grid-row:1}
    details.autor summary .resu{grid-column:1/-1;font-style:italic;font-size:.92rem;line-height:1.3;margin-top:3px}
    details.autor summary::after{content:"Ver la lista +";grid-column:1/-1;font:.8rem var(--fellsc);letter-spacing:.06em;color:var(--rojo);margin-top:4px}
    details.autor[open] summary::after{content:"Cerrar la lista −"}
    details.autor summary:focus-visible{outline:2px solid var(--rojo)}
    .autor.vacio{text-align:left;padding:10px 0;border-bottom:2px solid var(--tinta);font-style:italic}
    .autor.vacio b{font:400 1.3rem var(--madera);font-style:normal}
    ol.pls{list-style:none;margin:0;padding:0 0 10px}
    ol.pls li{padding:7px 0;border-top:1px dotted var(--tinta)}
    ol.pls p{font-size:.95rem;line-height:1.3}
    ol.pls small{font-size:.8rem;font-family:var(--fellsc);letter-spacing:.03em}
    ol.pls .tipo.decl{color:var(--rojo)}
    ol.pls .est.av{text-decoration:underline;text-underline-offset:3px}
    .explica{text-align:left}
    .explica p{font-size:.98rem;line-height:1.4;margin:4px 0}
    .red{margin:14px 0 4px}
    .red svg{width:100%;height:auto;display:block}
    .red .rd path{fill:none;stroke:var(--tinta);stroke-opacity:.1;stroke-width:.8}
    .red .re path{fill:none;stroke:var(--tinta);stroke-opacity:.13;stroke-width:.8}
    .red .rr path{fill:none;stroke:var(--rojo);stroke-opacity:.55;stroke-width:1.2}
    .red .rb{fill:color-mix(in srgb,var(--tinta) 5%,transparent);stroke:var(--tinta);stroke-opacity:.5;stroke-width:1.5;stroke-dasharray:4 5}
    .red .rt{font:26px var(--fellsc);fill:var(--tinta);letter-spacing:.04em}
    .red .rn{fill:var(--tinta);stroke:var(--papel);stroke-width:1}
    .red .rz{fill:var(--tinta);stroke:var(--papel);stroke-width:1.5}
    .red .rc{fill:var(--rojo);stroke:var(--papel);stroke-width:2}
    .red .rl{font:400 30px var(--madera);fill:var(--rojo);paint-order:stroke;stroke:var(--papel);stroke-width:6px;stroke-linejoin:round}
    .red .rl.z{fill:var(--tinta)}
    .red figcaption{font-style:italic;font-size:.9rem;line-height:1.35;text-align:left;margin-top:6px}
    .chica .cab{margin-bottom:6px}
    .chica .cab h2{font-size:clamp(1.6rem,7vw,2.2rem)}
    .chica .cab .sub{font-size:.92rem}
    .chica .ln{font-size:.9rem;padding:2px 0 1px}
    .chica .ln .v b{font-size:1rem}
    .menu{position:static;background:none;background-color:transparent}
    .f6 .foto6{float:right;width:84px;height:84px;object-fit:cover;margin:0 0 6px 10px;border:2px solid var(--tinta);filter:grayscale(1) sepia(.35) contrast(1.15)}
.f6 a.mas+a.mas{margin-left:14px}
.nota.completo{margin:18px auto 6px}
#correo[hidden]{display:none}
.gancho{font:400 clamp(1.9rem,8.5vw,2.8rem)/1 var(--madera);letter-spacing:.01em;margin:18px 0 6px;text-wrap:balance}
#caja-semana[hidden]{display:none}
.cierra{margin:10px 0 0}
.cierra .boton{font-size:.85rem;padding:6px 12px}
#buscar[hidden]{display:none}
.buscador{text-align:left;border-bottom:3px double var(--tinta);padding-bottom:10px}
.buscador .sc{display:block;font-family:var(--fellsc);letter-spacing:.06em;margin:4px 0 8px;text-align:center}
.fila-q{display:flex;gap:8px}
.fila-q input{flex:1;min-width:0;font:1.05rem var(--fell);color:var(--tinta);background:transparent;border:2px solid var(--tinta);padding:9px 10px;border-radius:0}
.fila-q input:focus{outline:2px solid var(--rojo);outline-offset:1px}
.campos{display:grid;grid-template-columns:minmax(0,1fr);gap:4px;margin:18px 0 14px;text-align:left}
.campos label{font:600 .8rem/1.2 var(--fell);letter-spacing:.08em;text-transform:uppercase;margin-top:8px}
.campos input,.campos textarea{width:100%;box-sizing:border-box;font:1.05rem/1.4 var(--fell);color:var(--tinta);background:transparent;border:2px solid var(--tinta);padding:9px 10px;border-radius:0}
.campos textarea{resize:vertical;min-height:8em}
.campos input:focus,.campos textarea:focus{outline:2px solid var(--rojo);outline-offset:1px}
.misiva .asu{display:block;font-size:.9rem;margin-bottom:12px}
.misiva .hueco{color:var(--gris);font-style:italic}
#correo.apagado{opacity:.45;cursor:not-allowed}
.fila-q .boton{margin:0}
.nota-q{font-style:italic;font-size:.88rem;color:var(--gris);margin:8px 0 4px}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0}
.chip{font:.85rem var(--fellsc);letter-spacing:.04em;border:1px solid var(--tinta);background:none;color:var(--tinta);padding:4px 9px;cursor:pointer}
.chip[aria-pressed="true"]{background:var(--tinta);color:var(--papel)}
.res-q{padding:9px 0;border-top:1px dotted var(--tinta)}
.meta-q{font:.78rem var(--fellsc);letter-spacing:.05em;color:var(--gris);margin:0}
.tit-q{font:400 1rem/1.25 var(--madera);margin:3px 0}
.txt-q{font-size:.92rem;line-height:1.35;margin:2px 0 4px}
.res-q a{font:.82rem var(--fellsc);letter-spacing:.04em;color:var(--rojo)}
.buscador mark{background:color-mix(in srgb,var(--rojo) 22%,transparent);color:inherit;padding:0 1px}
.menu a.lupa::before{content:"⌕ ";font-family:var(--fell)}
details.mas{border-top:3px double var(--tinta);margin-top:18px}
    details.mas>summary{cursor:pointer;list-style:none;padding:14px 0;font:400 1.3rem var(--madera)}
    details.mas>summary::-webkit-details-marker{display:none}
    details.mas>summary small{display:block;font:italic .92rem var(--fell);margin-top:4px}
    """
    for a_, b_ in [(".carta{text-align:left;border:2px", ".misiva{text-align:left;border:2px"), (".carta .sc{", ".misiva .sc{"),
                   (".carta{background-image:var(--grano)", ".misiva{background-image:var(--grano)"), (".carta{background-color:transparent", ".misiva{background-color:transparent")]:
        cabeza = cabeza.replace(a_, b_)
    escribe = escribe.replace('class="carta"', 'class="misiva"')
    cabeza = cabeza.replace("</style>", css_extra + secciones.CSS + "</style>", 1)

    DAT = []
    for c in CONG:
        pre, tot, _ = asis[c["id"]]; v = PROP[c["id"]]
        iv, pto, n, fuera, _m = inter(c)
        DAT.append({"n": APE[c["id"]], "c": cargo(c), "a": [pre, tot], "lic": licen[c["id"]], "fis": FIS.get(c["id"]), "vis": VIS.get(c["id"]),
                    "susp": {k: SUSP[c["id"]][k] for k in ("corto", "texto", "fuente")} if c["id"] in SUSP and not SUSP[c["id"]].get("hasta") else None, "fp": int((fp(c) or 0) + 0.5), "pr": len(v),
                    "decl": sum(1 for p in v if tipo(p["titulo"]) == "Declarativo"),
                    "av": sum(1 for p in v if estado(p["estado"]) not in ("En comisión", "Presentado")),
                    "pto": pto if iv > 0 else 0, "nn": n, "lados": lados.get(c["id"]),
                    "slug": c.get("slug"), "foto": (D.get("fotos") or {}).get(c["id"])})

    script = """<script>
    (function(){
      var P=__DAT__, NL=__NL__;
      // territorio (en «más datos»)
      var pv=document.getElementById("prov");
      if(pv){var PR=__PR__;
        pv.innerHTML=PR.map(function(r){var v=r[1]?'<span class="palotes" aria-label="'+r[1]+'">'+(r[1]>=5?'<s>IIII</s>':'I'.repeat(r[1]))+'</span> '+r[1]:'<span class="nadie">NADIE</span>';return '<div class="ln'+(r[1]?'':' mal')+'"><span class="n">'+r[0]+'</span><span class="p"></span><span class="v">'+v+'</span></div>';}).join("");}
      var CA=__CARTAS__,CC=__COPIA__,ca=document.getElementById("carta"),co=document.getElementById("correo"),cual=0;
      var fn=document.getElementById("c-nom"),fa=document.getElementById("c-asu"),ft=document.getElementById("c-txt");
      var es=function(t){return t.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");};
      var hueco=function(t){return '<span class="hueco">'+t+'</span>';};
      function texto(){var x=CA[cual];return x.s+"\\n\\n"+ft.value.trim()+"\\n\\nAtentamente,\\n"+fn.value.trim();}
      function arma(){var x=CA[cual],n=fn.value.trim(),a=fa.value.trim(),t=ft.value.trim(),listo=n&&a&&t;
        ca.innerHTML='<span class="asu">Asunto: '+(a?es(a):hueco("el asunto"))+'</span>'+
          '<span class="sc">'+x.s+'</span>'+(t?es(t).replace(/\\n/g,"<br>"):hueco("Aquí aparecerá tu mensaje."))+
          '<br><br><span class="it">Atentamente,</span><br>'+(n?es(n):hueco("tu nombre"));
        co.hidden=!x.m;co.classList.toggle("apagado",!listo);co.setAttribute("aria-disabled",!listo);
        co.href=listo&&x.m?"mailto:"+x.m+"?cc="+CC+"&subject="+encodeURIComponent(a)+"&body="+encodeURIComponent(texto().replace(/\\n/g,"\\r\\n")):"#escribele";}
      function carta(i){cual=i;arma();
        document.querySelectorAll("#escribele [data-i]").forEach(function(b){var on=+b.dataset.i===i;b.classList.toggle("lleno",on);b.setAttribute("aria-pressed",on);});}
      document.querySelectorAll("#escribele [data-i]").forEach(function(b){b.addEventListener("click",function(){carta(+b.dataset.i);});});
      [fn,fa,ft].forEach(function(c){c.addEventListener("input",arma);});
      co.addEventListener("click",function(ev){if(co.classList.contains("apagado")){ev.preventDefault();(fn.value.trim()?(fa.value.trim()?ft:fa):fn).focus();}});
      document.getElementById("copiar").addEventListener("click",function(){var b=this,t="Asunto: "+fa.value.trim()+"\\n\\n"+texto();
        function ok(){b.textContent="Copiada";setTimeout(function(){b.textContent="Copiar la carta";},1800);}
        if(navigator.clipboard)navigator.clipboard.writeText(t).then(ok,function(){});});
      carta(0);
      // las seis cartas
      var pct=function(p){return Math.round(100*p.a[0]/p.a[1]);};
      var minA=Math.min.apply(0,P.map(pct)),maxF=Math.max.apply(0,P.map(function(p){return p.fp;}));
      var r=function(c){return c?' class="r"':'';};
      var sd=5;function rn(){sd=(sd*9301+49297)%233280;return sd/233280;}
      function borde(o,R,j){var W=160,H=110,c=[[o,o],[W-o,o],[W-o,H-o],[o,H-o]];function J(){return +((rn()-.5)*2*j).toFixed(2);}
        var d="M"+(c[0][0]+R[0]+J())+" "+(c[0][1]+J());
        d+=" L"+(W/2+J())+" "+(o+J()*1.2)+" L"+(c[1][0]-R[1]+J())+" "+(c[1][1]+J())+" A"+R[1]+" "+R[1]+" 0 0 0 "+(c[1][0]+J())+" "+(c[1][1]+R[1]+J());
        d+=" L"+(W-o+J()*1.2)+" "+(H/2+J())+" L"+(c[2][0]+J())+" "+(c[2][1]-R[2]+J())+" A"+R[2]+" "+R[2]+" 0 0 0 "+(c[2][0]-R[2]+J())+" "+(c[2][1]+J());
        d+=" L"+(W/2+J())+" "+(H-o+J()*1.2)+" L"+(c[3][0]+R[3]+J())+" "+(c[3][1]+J())+" A"+R[3]+" "+R[3]+" 0 0 0 "+(c[3][0]+J())+" "+(c[3][1]-R[3]+J());
        d+=" L"+(o+J()*1.2)+" "+(H/2+J())+" L"+(c[0][0]+J())+" "+(c[0][1]+R[0]+J())+" A"+R[0]+" "+R[0]+" 0 0 0 "+(c[0][0]+R[0])+" "+c[0][1]+"Z";return d;}
      function marco(i){var R=[0,0,0,0].map(function(){return 7+rn()*5;}),R2=R.map(function(x){return Math.max(3,x-2.5);}),id="cc"+i,d1=borde(1,R,.6);
        return '<svg class="b" viewBox="0 0 160 110" preserveAspectRatio="none" aria-hidden="true"><filter id="'+id+'" x="-5%" y="-5%" width="110%" height="110%"><feTurbulence type="fractalNoise" baseFrequency=".05" numOctaves="2" seed="'+(13+i)+'" result="t"/><feDisplacementMap in="SourceGraphic" in2="t" scale="1.6" xChannelSelector="R" yChannelSelector="G"/></filter><g filter="url(#'+id+')" stroke="currentColor" stroke-linejoin="round"><path class="fondo" d="'+d1+'" stroke="none"/><path d="'+d1+'" fill="none" stroke-width="1.8" vector-effect="non-scaling-stroke"/><path d="'+borde(4.5,R2,.6)+'" fill="none" stroke-width=".8" vector-effect="non-scaling-stroke"/></g></svg>';}
      var seis=document.getElementById("seis"),f6=document.getElementById("f6"),activa=-1;
      function abre(i){var bs=seis.querySelectorAll(".carta");
        if(activa===i){activa=-1;f6.hidden=true;bs.forEach(function(x){x.classList.remove("on");x.setAttribute("aria-expanded","false");});return;}
        activa=i;var p=P[i];
        bs.forEach(function(x,j){x.classList.toggle("on",j===i);x.setAttribute("aria-expanded",j===i);});
        var pr=p.pr?'<b>'+p.pr+'</b>'+(p.decl?' ('+p.decl+' declarativo)':''):'ninguno';
        var avz=p.pr?(p.av?(p.av===1?'Uno de sus proyectos avanzó':p.av+' de sus proyectos avanzaron')+' más allá de la comisión. ':'Todos sus proyectos siguen en comisión o recién presentados. '):'';
        var lado=p.lados?' Cuando FP y JP votaron distinto, se puso con FP '+p.lados[0]+' '+(p.lados[0]===1?'vez':'veces')+' y con JP '+p.lados[1]+'.':'';
        f6.innerHTML=(p.foto?'<img class="foto6" src="'+p.foto+'" alt="Foto oficial de '+p.n+'">':'')+'<p class="nom">'+p.n.toUpperCase()+'</p><p class="sc">'+p.c+'</p>'+
          (p.susp?'<p class="susp"><b>'+p.susp.corto+'</b>'+p.susp.texto+' <a href="'+p.susp.fuente+'">Fuente: RPP</a></p>':'')+
          '<div class="guia"><div class="ln"><span class="n">Asistencia</span><span class="p"></span><span class="v"><b>'+p.a[0]+'</b> de '+p.a[1]+(p.lic?'*':'')+'</span></div>'+
          '<div class="ln"><span class="n">Proyectos como autor</span><span class="p"></span><span class="v">'+pr+'</span></div>'+
          '<div class="ln'+(p.pto?'':' mal')+'"><span class="n">Atracción parlamentaria</span><span class="p"></span><span class="v">'+(p.pto?'<b>'+p.pto+'.°</b> de '+p.nn:'no')+'</span></div>'+
          '<div class="ln"><span class="n">Vota como Fuerza Popular<small>(posible apoyo al oficialismo)</small></span><span class="p"></span><span class="v"><b>'+p.fp+'%</b></span></div>'+
          (p.fis!=null?'<div class="ln'+(p.fis?'':' mal')+'"><span class="n">Mociones para fiscalizar</span><span class="p"></span><span class="v"><b>'+p.fis+'</b></span></div>':'')+
          (p.vis!=null?'<div class="ln"><span class="n">Provincias que visitó</span><span class="p"></span><span class="v"><b>'+p.vis+'</b> de 13</span></div>':'')+'</div>'+
          (p.lic?'<p class="nota">* '+p.lic+' de sus '+(p.a[1]-p.a[0])+' faltas son con licencia.</p>':'')+'<p class="nota">'+avz+lado+'</p><a class="mas" href="#proyectos">Ver sus proyectos →</a> <a class="mas" href="#escribele" data-carta="'+i+'">Escríbele →</a>';
        var ec=f6.querySelector("[data-carta]");if(ec)ec.addEventListener("click",function(){carta(+ec.dataset.carta);});
        f6.hidden=false;}
      P.forEach(function(p,i){var b=document.createElement("button");b.type="button";b.className="carta";b.setAttribute("aria-expanded","false");b.setAttribute("aria-controls","f6");
        b.innerHTML=marco(i)+'<b>'+p.n+'</b><small>'+p.c+(p.susp?'<br><span class="sus">Suspendido</span>':'')+'</small><div class="tres"><span'+r(pct(p)===minA)+'>'+pct(p)+'%<em>asistió</em></span><span'+r(p.fp===maxF)+'>'+p.fp+'%<em>como FP</em></span><span'+r(!p.pr)+'>'+p.pr+'<em>proyectos</em></span></div>';
        b.addEventListener("click",function(){abre(i);});seis.appendChild(b);});
      function porHash(){var h=decodeURIComponent(location.hash.slice(1)),k=P.findIndex(function(p){return p.slug===h;});
        if(k>=0){if(activa!==k)abre(k);seis.scrollIntoView();}}
      // «Esta semana» queda guardada: solo aparece si se pide desde la barra (o con el enlace #semana)
      var cs=document.getElementById("caja-semana");
      function verSemana(){cs.hidden=false;document.getElementById("semana").scrollIntoView();}
      document.querySelectorAll('a[href="#semana"]').forEach(function(a){a.addEventListener("click",function(ev){ev.preventDefault();verSemana();try{history.replaceState(null,"","#semana");}catch(_){}});});
      document.getElementById("cierra-semana").addEventListener("click",function(){cs.hidden=true;try{history.replaceState(null,"",location.pathname);}catch(_){}seis.scrollIntoView();});
      if(location.hash==="#semana")verSemana();
      // Buscador: el índice (busqueda.json) se descarga la primera vez que se abre
      var bq=document.getElementById("buscar"),fq=document.getElementById("form-q"),iq=document.getElementById("q"),rq=document.getElementById("q-res"),tq=document.getElementById("q-tipos");
      var IDX=null,cargando=null,tipoQ="",limQ=10,MESC=["ene.","feb.","mar.","abr.","may.","jun.","jul.","ago.","sep.","oct.","nov.","dic."];
      var NOMQ={proyecto:"Proyectos","votación":"Votaciones",diario:"Diario de Debates"};
      var nq=function(t){return (t||"").normalize("NFD").replace(/[\\u0300-\\u036f]/g,"").toLowerCase();};
      var esq=function(t){return String(t||"").replace(/[&<>"]/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c];});};
      var fq_=function(f){if(!f)return "";var p=f.slice(0,10).split("-");return (+p[2])+" "+MESC[+p[1]-1]+" "+p[0];};
      function indice(){if(IDX)return Promise.resolve(IDX);if(cargando)return cargando;
        cargando=fetch(new URL("busqueda.json",location.href)).then(function(r){if(!r.ok)throw r.status;return r.json();})
          .then(function(d){IDX=d.map(function(x){x.n=nq((x.h||"")+" "+(x.q||"")+" "+(x.x||""));return x;});return IDX;})
          .catch(function(){cargando=null;return null;});return cargando;}
      function abreQ(){bq.hidden=false;bq.scrollIntoView();setTimeout(function(){iq.focus();},250);indice();}
      function buscarQ(mas){var q=iq.value;limQ=mas?limQ+20:10;
        var terms=nq(q).split(/\\s+/).filter(function(w){return w.length>1;});
        if(!terms.length){rq.innerHTML="";tq.innerHTML="";return;}
        rq.innerHTML='<p class="nota-q">Buscando…</p>';
        indice().then(function(I){
          if(!I){rq.innerHTML='<p class="nota-q">No se pudo cargar el índice. Revisa tu conexión e inténtalo de nuevo.</p>';return;}
          var er=function(t){return t.replace(/[.*+?^$()|[\\]\\\\{}]/g,"\\\\$&");};
          var fin=function(t){return t.length>=6?"":"(?:s|es)?(?![a-z0-9])";};
          var pr=terms.map(function(t){return new RegExp("(?<![a-z0-9])"+er(t)+fin(t));});
          var hall=I.filter(function(d){return pr.every(function(r){return r.test(d.n);});});
          var pt={};hall.forEach(function(d){pt[d.t]=(pt[d.t]||0)+1;});
          if(tipoQ&&!pt[tipoQ])tipoQ="";
          tq.innerHTML=hall.length?[["","Todo",hall.length]].concat(Object.keys(pt).map(function(t){return [t,NOMQ[t]||t,pt[t]];}))
            .map(function(x){return '<button type="button" class="chip" data-qt="'+x[0]+'" aria-pressed="'+(tipoQ===x[0])+'">'+x[1]+' <b>'+x[2]+'</b></button>';}).join(""):"";
          var todos=hall.filter(function(d){return !tipoQ||d.t===tipoQ;}).sort(function(a,b){return (b.f||"").localeCompare(a.f||"");});
          var V={a:"[aáàä]",e:"[eéèë]",i:"[iíìï]",o:"[oóòö]",u:"[uúùü]",n:"[nñ]"};
          var pat=function(t){return t.split("").map(function(ch){return V[ch]||er(ch);}).join("");};
          var rec=function(d){var n=nq(d.x),m=n.search(pr[0]),i=Math.max(0,m-110),s=esq((d.x||"").slice(i,i+300));
            terms.forEach(function(t){s=s.replace(new RegExp("(?<!\\\\p{L})("+pat(t)+(t.length>=6?"":"(?:s|es)?(?!\\\\p{L})")+")","giu"),"<mark>$1</mark>");});
            return (i?"…":"")+s+"…";};
          rq.innerHTML=hall.length?'<p class="nota-q">'+hall.length+(hall.length===1?" resultado":" resultados")+', del más reciente al más antiguo.</p>'+
            todos.slice(0,limQ).map(function(d){return '<div class="res-q"><p class="meta-q">'+fq_(d.f)+' - '+(NOMQ[d.t]||d.t)+(d.c&&d.c.length&&d.t!=="votación"?' - <span class="rojo">Cusco</span>':'')+'</p>'+
              '<p class="tit-q">'+esq(d.t==="diario"?d.q:d.h)+'</p><p class="txt-q">'+rec(d)+'</p><a href="'+esq(d.u)+'" target="_blank" rel="noopener">Ver el documento oficial →</a></div>';}).join("")+
            (todos.length>limQ?'<p><button type="button" class="boton" id="mas-q">Ver más ('+(todos.length-limQ)+' restantes)</button></p>':'')
            :'<p class="nota-q">Sin resultados para «'+esq(q)+'».</p>';});}
      fq.addEventListener("submit",function(ev){ev.preventDefault();tipoQ="";buscarQ();});
      tq.addEventListener("click",function(ev){var b=ev.target.closest("[data-qt]");if(b){tipoQ=b.dataset.qt;buscarQ();}});
      rq.addEventListener("click",function(ev){if(ev.target.id==="mas-q")buscarQ(true);});
      document.querySelectorAll('a[href="#buscar"]').forEach(function(a){a.addEventListener("click",function(ev){ev.preventDefault();abreQ();});});
      document.getElementById("cierra-q").addEventListener("click",function(){bq.hidden=true;});
      if(location.hash==="#buscar")abreQ();
      porHash();window.addEventListener("hashchange",function(){if(location.hash==="#semana")verSemana();if(location.hash==="#buscar")abreQ();porHash();});
    })();
    </script>
    """.replace("__DAT__", json.dumps(DAT, ensure_ascii=False)).replace("__NL__", str(n_lados)).replace("__PR__", json.dumps(PR, ensure_ascii=False)).replace("__CARTAS__", json.dumps(CARTAS, ensure_ascii=False).replace("</", "<\\/")).replace("__COPIA__", json.dumps(COPIA))

    menu = '''  <div class="menu"><nav aria-label="Secciones">
        <a href="#semana">Esta semana</a><a href="#los-seis">Los seis</a><a href="#asistencia">Asistencia</a><a href="#fujimorismo">Fujimorismo</a><a href="#visitas">Visitas</a><a href="#control">Control</a><a href="#proyectos">Proyectos</a><a href="#puentes">Atracción</a><a href="#escribele">Escríbele</a><a href="#mas">Más datos</a><a href="#buscar" class="lupa">Buscar</a>
      </nav></div>'''
    seis = '''  <section class="sec portada6" id="los-seis" aria-labelledby="t-elige">
        <p class="gancho">En qué anda tu congresista…</p>
        <h2 class="ant6" id="t-elige">Elige a tu representante</h2>
        <div class="seis" id="seis"></div>
        <div class="f6" id="f6" hidden></div>
      </section>'''
    orn = '\n  <p class="orn">❦ ❦ ❦</p>\n'
    dbl = '\n  <div class="doble"></div>\n'
    cuerpo = f'''<div class="hoja">
      <div class="imprenta"><span>Un proyecto de Ciudad Sur</span><span>Actualizado el {fecha(ACT, True)}</span></div>
{f'      <p class="prototipo">Prototipo de diseño. Datos del sitio al {fecha(ACT, True)}.</p>' if prototipo else ""}

      {cabecera}

    {menu}
      <section class="sec buscador" id="buscar" aria-label="Buscador" hidden>
        <form id="form-q" role="search">
          <label for="q" class="sc">Buscar en los documentos del Congreso</label>
          <div class="fila-q"><input type="search" id="q" placeholder="Bellas Artes, agua, Espinar…" autocomplete="off"><button type="submit" class="boton lleno">Buscar</button></div>
        </form>
        <p class="nota-q">Proyectos de ley, votaciones y todo el Diario de Debates de ambas cámaras.</p>
        <div class="chips" role="group" aria-label="Tipo de documento" id="q-tipos"></div>
        <div id="q-res" aria-live="polite"></div>
        <p class="cierra"><button type="button" class="boton" id="cierra-q">Cerrar el buscador</button></p>
      </section>

    <div id="caja-semana" hidden>
    {chr(10).join(semana)}
      <p class="cierra"><button type="button" class="boton" id="cierra-semana">Ocultar esta semana</button></p>
    {orn}
    </div>
    {seis}
    {dbl}
    {chr(10).join(asi)}
    {dbl}
    {fuji}
    {dbl}
    {vis}
    {dbl}
    {ctl}
    {dbl}
    {chr(10).join(aut)}
    {dbl}
    {chr(10).join(pu)}
    {dbl}
    {escribe}

      <details class="mas" id="mas"><summary>Más datos<small>Cómo votan con su bancada, territorio, temas, quién habla y el recorrido de los proyectos.</small></summary>
    {mas_html}
      </details>
    {dbl}
      {pie}
    </div>
    '''

    out = cabeza + cuerpo + script
    assert "·" not in out
    return out


if __name__ == "__main__":
    D = json.load(open(sys.argv[1], encoding="utf-8"))
    Path(sys.argv[2]).write_text(construir(D, prototipo=True), encoding="utf-8")
    print("listo", sys.argv[2])
