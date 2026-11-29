from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import html
import json
import math
import random
import urllib.request


def obtener_json(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return {}


def prob_normal(valor, media, desviacion):
    if desviacion <= 0:
        return 0.5
    z = (valor - media) / (desviacion * math.sqrt(2.0))
    return 0.5 * (1.0 + math.erf(z))


def nivel_confianza(prob):
    if prob >= 70.0:
        return "ALTA", "badge-high"
    if prob >= 60.0:
        return "MEDIA-ALTA", "badge-medhigh"
    if prob >= 54.0:
        return "MEDIA", "badge-med"
    return "PAREJO", "badge-low"


HTML_TEMPLATE = '''<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
  <meta name="theme-color" content="#080c14">
  <title>NBA Analytics Pro</title>
  <style>
    :root {
      --bg: #080c14;
      --card: #111827;
      --card-inner: #0b111e;
      --border: rgba(255, 255, 255, 0.08);
      --text: #f3f4f6;
      --muted: #9ca3af;
      --green: #10b981;
      --cyan: #38bdf8;
      --amber: #f59e0b;
      --purple: #818cf8;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; -webkit-tap-highlight-color: transparent; }
    body {
      background: var(--bg);
      color: var(--text);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
      line-height: 1.45;
      padding: 16px 14px 48px;
      font-variant-numeric: tabular-nums;
    }
    .container { max-width: 720px; margin: 0 auto; }
    header { display: flex; flex-direction: column; gap: 6px; margin-bottom: 18px; padding-bottom: 14px; border-bottom: 1px solid var(--border); }
    .title-row { display: flex; align-items: center; justify-content: space-between; }
    h1 { font-size: 1.35rem; font-weight: 800; letter-spacing: -0.02em; }
    h1 span { color: var(--green); }
    .live-pill { background: rgba(16, 185, 129, 0.14); color: var(--green); border: 1px solid rgba(16, 185, 129, 0.3); font-size: 0.72rem; font-weight: 700; padding: 3px 9px; border-radius: 999px; }
    .subtitle { color: var(--muted); font-size: 0.8rem; }
    .filters { display: flex; gap: 8px; margin-bottom: 18px; overflow-x: auto; scrollbar-width: none; }
    .filters::-webkit-scrollbar { display: none; }
    .filter-btn { background: var(--card); color: var(--muted); border: 1px solid var(--border); padding: 8px 14px; border-radius: 999px; font-size: 0.82rem; font-weight: 600; cursor: pointer; white-space: nowrap; }
    .filter-btn.active { background: var(--text); color: var(--bg); border-color: var(--text); }
    .card { background: linear-gradient(180deg, #131c2e 0%, #0f1624 100%); border: 1px solid var(--border); border-radius: 18px; padding: 16px; margin-bottom: 16px; box-shadow: 0 10px 25px -5px rgba(0,0,0,0.45); content-visibility: auto; contain-intrinsic-size: 460px; }
    .card.hidden { display: none; }
    .card-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 14px; }
    .sim-badge { font-size: 0.68rem; font-weight: 700; letter-spacing: 0.04em; color: var(--muted); }
    .conf-badge { font-size: 0.72rem; font-weight: 800; padding: 3px 10px; border-radius: 999px; }
    .badge-high { background: rgba(16, 185, 129, 0.16); color: #34d399; border: 1px solid rgba(16, 185, 129, 0.35); }
    .badge-medhigh { background: rgba(56, 189, 248, 0.16); color: #7dd3fc; border: 1px solid rgba(56, 189, 248, 0.35); }
    .badge-med { background: rgba(245, 158, 11, 0.16); color: #fbbf24; border: 1px solid rgba(245, 158, 11, 0.35); }
    .badge-low { background: rgba(156, 163, 175, 0.16); color: #d1d5db; border: 1px solid rgba(156, 163, 175, 0.3); }
    .matchup { display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; gap: 10px; text-align: center; margin-bottom: 14px; }
    .team img { width: 44px; height: 44px; object-fit: contain; margin-bottom: 4px; }
    .team-name { font-weight: 700; font-size: 0.95rem; }
    .team-rec { font-size: 0.74rem; color: var(--muted); }
    .sim-score-box { background: var(--card-inner); border: 1px solid var(--border); border-radius: 12px; padding: 8px 12px; }
    .sim-label { font-size: 0.62rem; font-weight: 700; color: var(--cyan); letter-spacing: 0.05em; }
    .sim-numbers { font-size: 1.45rem; font-weight: 800; margin: 2px 0; }
    .sim-numbers span { color: var(--muted); font-weight: 400; }
    .sim-range { font-size: 0.68rem; color: var(--muted); }
    .prob-bar-wrap { margin-bottom: 14px; }
    .prob-labels { display: flex; justify-content: space-between; font-size: 0.74rem; font-weight: 700; margin-bottom: 5px; color: #d1d5db; }
    .prob-bar { display: flex; height: 7px; border-radius: 999px; overflow: hidden; background: #1f2937; gap: 2px; }
    .prob-fill-v { background: var(--purple); }
    .prob-fill-l { background: var(--green); }
    .picks-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-bottom: 14px; }
    .pick-box { background: var(--card-inner); border: 1px solid var(--border); border-radius: 12px; padding: 10px 8px; text-align: center; }
    .pick-title { font-size: 0.65rem; font-weight: 700; color: var(--muted); margin-bottom: 3px; }
    .pick-val { font-size: 0.96rem; font-weight: 800; }
    .pick-sub { font-size: 0.67rem; color: var(--muted); margin-top: 2px; }
    .accent-green { color: var(--green); }
    .accent-cyan { color: var(--cyan); }
    .accent-amber { color: var(--amber); }
    .trend-box, .props-section { background: var(--card-inner); border: 1px solid var(--border); border-radius: 12px; padding: 11px 12px; margin-top: 10px; }
    .section-label { font-size: 0.68rem; font-weight: 800; color: var(--muted); letter-spacing: 0.04em; margin-bottom: 6px; }
    .trend-box p { font-size: 0.8rem; color: #d1d5db; }
    .injuries-box { margin-top: 8px; padding-top: 8px; border-top: 1px dashed var(--border); font-size: 0.75rem; color: #fca5a5; }
    .prop-row { display: flex; justify-content: space-between; align-items: center; gap: 10px; padding: 8px 0; border-bottom: 1px solid var(--border); }
    .prop-row:last-child { border-bottom: none; padding-bottom: 0; }
    .prop-info { display: flex; flex-direction: column; }
    .prop-player { font-size: 0.83rem; font-weight: 700; }
    .prop-player small { color: var(--muted); font-weight: 600; }
    .prop-trend { font-size: 0.71rem; color: var(--muted); }
    .prop-pick { display: flex; align-items: center; gap: 6px; flex-shrink: 0; }
    .prop-line { background: rgba(56, 189, 248, 0.14); color: var(--cyan); border: 1px solid rgba(56, 189, 248, 0.3); font-size: 0.75rem; font-weight: 800; padding: 4px 8px; border-radius: 8px; }
    .prop-prob { font-size: 0.76rem; font-weight: 800; color: var(--green); min-width: 34px; text-align: right; }
    .empty-state { text-align: center; padding: 40px 20px; background: var(--card); border-radius: 16px; color: var(--muted); }
    body.only-props .matchup, body.only-props .prob-bar-wrap, body.only-props .picks-grid, body.only-props .trend-box { display: none; }
  </style>
</head>
<body>
  <div class="container">
    <header>
      <div class="title-row">
        <h1>NBA <span>Analytics Pro</span></h1>
        <span class="live-pill">{{TOTAL_JUEGOS}} PARTIDOS</span>
      </div>
      <div class="subtitle">Actualizado: {{HORA}} (UTC-5) · Modelo Monte Carlo</div>
    </header>
    <nav class="filters">
      <button class="filter-btn active" onclick="filtrar('all', this)">Todos ({{TOTAL_JUEGOS}})</button>
      <button class="filter-btn" onclick="filtrar('high', this)">🔥 Alta Confianza ({{ALTA_CONF}})</button>
      <button class="filter-btn" onclick="filtrar('props', this)">🎯 Solo Player Props</button>
    </nav>
    <main id="lista-partidos">{{CONTENIDO}}</main>
  </div>
  <script>
    function filtrar(modo, btn) {
      document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      document.body.classList.toggle('only-props', modo === 'props');
      document.querySelectorAll('.card').forEach(c => {
        if (modo === 'high') {
          c.classList.toggle('hidden', c.dataset.high !== 'true');
        } else {
          c.classList.remove('hidden');
        }
      });
    }
  </script>
</body>
</html>'''


def main():
    standings = obtener_json("https://site.api.espn.com/apis/v2/sports/basketball/nba/standings")
    equipos = {}
    for conf in standings.get("children", []):
        for entry in conf.get("standings", {}).get("entries", []):
            team_id = str(entry.get("team", {}).get("id"))
            stats = {s["name"]: s for s in entry.get("stats", [])}
            equipos[team_id] = {
                "pf": float(stats.get("avgPointsFor", {}).get("value", 114.0)),
                "pa": float(stats.get("avgPointsAgainst", {}).get("value", 114.0)),
                "w": int(stats.get("wins", {}).get("value", 0)),
                "l": int(stats.get("losses", {}).get("value", 0)),
                "diff": float(stats.get("differential", {}).get("value", 0.0)),
                "streak": stats.get("streak", {}).get("displayValue", "-"),
            }

    scoreboard = obtener_json("https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard")
    partidos = scoreboard.get("events", [])

    event_ids = [str(p.get("id", "")) for p in partidos if p.get("id")]
    resumenes = {}
    if event_ids:
        with ThreadPoolExecutor(max_workers=6) as pool:
            urls = [f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={eid}" for eid in event_ids]
            for eid, data in zip(event_ids, pool.map(obtener_json, urls)):
                resumenes[eid] = data

    hora_col = datetime.now(timezone(timedelta(hours=-5))).strftime("%d/%m/%Y · %I:%M %p")
    VENTAJA_LOCAL = 2.8
    SIMULACIONES = 2500
    random.seed(datetime.now().strftime("%Y%m%d"))

    tarjetas_html = []
    alta_conf_count = 0

    for partido in partidos:
        eid = str(partido.get("id", ""))
        comp = partido["competitions"][0]["competitors"]
        local = next(c for c in comp if c["homeAway"] == "home")
        visita = next(c for c in comp if c["homeAway"] == "away")

        l_id = str(local["team"]["id"])
        v_id = str(visita["team"]["id"])
        l_sigla = html.escape(local["team"]["abbreviation"])
        v_sigla = html.escape(visita["team"]["abbreviation"])
        l_nombre = html.escape(local["team"]["shortDisplayName"])
        v_nombre = html.escape(visita["team"]["shortDisplayName"])
        l_logo = html.escape(local["team"].get("logo", ""))
        v_logo = html.escape(visita["team"].get("logo", ""))

        l_casa = html.escape(next((r["summary"] for r in local.get("records", []) if r.get("type") == "home"), "-"))
        v_fuera = html.escape(next((r["summary"] for r in visita.get("records", []) if r.get("type") == "road"), "-"))

        l_st = equipos.get(l_id, {"pf": 114.0, "pa": 114.0, "w": 0, "l": 0, "diff": 0.0, "streak": "-"})
        v_st = equipos.get(v_id, {"pf": 114.0, "pa": 114.0, "w": 0, "l": 0, "diff": 0.0, "streak": "-"})

        resumen = resumenes.get(eid, {})

        bajas_l, bajas_v = [], []
        for grupo in resumen.get("injuries", []):
            t_id = str(grupo.get("team", {}).get("id", ""))
            for inj in grupo.get("injuries", []):
                est = inj.get("status", "")
                jug = inj.get("athlete", {}).get("displayName", "")
                if est in ("Out", "Doubtful", "Questionable") and jug:
                    item = f"{html.escape(jug)} ({html.escape(est)})"
                    if t_id == l_id:
                        bajas_l.append(item)
                    elif t_id == v_id:
                        bajas_v.append(item)

        ajuste_l = min(sum(1 for b in bajas_l if "(Out)" in b), 3) * 1.1
        ajuste_v = min(sum(1 for b in bajas_v if "(Out)" in b), 3) * 1.1

        base_l = ((l_st["pf"] + v_st["pa"]) / 2.0) + (VENTAJA_LOCAL / 2.0) - ajuste_l
        base_v = ((v_st["pf"] + l_st["pa"]) / 2.0) - (VENTAJA_LOCAL / 2.0) - ajuste_v

        pickcenter = resumen.get("pickcenter", [])
        ou_mercado = pickcenter[0].get("overUnder") if pickcenter else None
        spread_mercado = pickcenter[0].get("spread") if pickcenter else None

        gana_l = 0
        sum_l, sum_v = 0.0, 0.0
        margenes, totales = [], []

        for _ in range(SIMULACIONES):
            ritmo = random.gauss(0.0, 4.5)
            pl = max(75.0, random.gauss(base_l, 10.5) + ritmo)
            pv = max(75.0, random.gauss(base_v, 10.5) + ritmo)
            if pl > pv:
                gana_l += 1
            sum_l += pl
            sum_v += pv
            margenes.append(pl - pv)
            totales.append(pl + pv)

        prob_l = (gana_l / SIMULACIONES) * 100.0
        prob_v = 100.0 - prob_l
        proy_l = sum_l / SIMULACIONES
        proy_v = sum_v / SIMULACIONES
        dif_proy = proy_l - proy_v
        total_proy = proy_l + proy_v

        margenes.sort()
        p25 = margenes[int(SIMULACIONES * 0.25)]
        p75 = margenes[int(SIMULACIONES * 0.75)]

        if prob_l >= prob_v:
            fav_sigla, fav_nombre, conf_pct = l_sigla, l_nombre, prob_l
        else:
            fav_sigla, fav_nombre, conf_pct = v_sigla, v_nombre, prob_v

        etiqueta_conf, clase_conf = nivel_confianza(conf_pct)
        es_alta = "true" if conf_pct >= 62.0 else "false"
        if conf_pct >= 62.0:
            alta_conf_count += 1

        if spread_mercado is not None:
            sp = float(spread_mercado)
            if dif_proy + sp >= 0:
                hc_pick = f"{l_sigla} {sp:+.1f}"
                hc_razon = f"Línea {sp:+.1f} · Proy. {-dif_proy:+.1f}"
            else:
                hc_pick = f"{v_sigla} {-sp:+.1f}"
                hc_razon = f"Línea {-sp:+.1f} · Proy. {dif_proy:+.1f}"
        else:
            if dif_proy >= 0:
                seg = max(1.5, round((dif_proy - 2.5) * 2) / 2)
                hc_pick = f"{l_sigla} -{seg:.1f}"
            else:
                seg = max(1.5, round((abs(dif_proy) - 2.5) * 2) / 2)
                hc_pick = f"{v_sigla} -{seg:.1f}"
            hc_razon = f"Margen esperado {abs(dif_proy):.1f} pts"

        if ou_mercado is not None:
            ref_ou = float(ou_mercado)
            p_over = (sum(1 for t in totales if t > ref_ou) / SIMULACIONES) * 100.0
            if p_over >= 50.0:
                ou_pick = f"OVER {ref_ou:.1f}"
                ou_razon = f"Proy. {total_proy:.1f} pts ({p_over:.0f}% sim)"
            else:
                ou_pick = f"UNDER {ref_ou:.1f}"
                ou_razon = f"Proy. {total_proy:.1f} pts ({100 - p_over:.0f}% sim)"
        else:
            if total_proy >= 226.0:
                ref_ou = round((total_proy - 3.5) * 2) / 2
                ou_pick = f"OVER {ref_ou:.1f}"
            else:
                ref_ou = round((total_proy + 3.5) * 2) / 2
                ou_pick = f"UNDER {ref_ou:.1f}"
            ou_razon = f"Total simulado {total_proy:.1f} pts"

        if dif_proy >= 0:
            rango_txt = f"Gana {l_sigla} por {max(1, int(round(p25)))} a {max(2, int(round(p75)))} pts"
        else:
            rango_txt = f"Gana {v_sigla} por {max(1, int(round(abs(p75))))} a {max(2, int(round(abs(p25))))} pts"

        props_html = []
        f_def_l = max(0.94, min(1.06, l_st["pa"] / 114.0))
        f_def_v = max(0.94, min(1.06, v_st["pa"] / 114.0))
        cats_map = {"points": ("PTS", 1.5, 6.2), "rebounds": ("REB", 1.0, 2.8), "assists": ("AST", 1.0, 2.5)}

        for bloque in resumen.get("leaders", []):
            eq_abbr = html.escape(bloque.get("team", {}).get("abbreviation", ""))
            eq_id = str(bloque.get("team", {}).get("id", ""))
            f_rival = f_def_l if eq_id == v_id else f_def_v
            pa_rival = l_st["pa"] if eq_id == v_id else v_st["pa"]

            for cat in bloque.get("leaders", []):
                ck = cat.get("name", "")
                if ck in cats_map and cat.get("leaders"):
                    top = cat["leaders"][0]
                    jug = html.escape(top.get("athlete", {}).get("displayName", ""))
                    prom = float(top.get("value", 0.0))
                    if prom <= 0 or not jug:
                        continue
                    etq_cat, colchon, desv = cats_map[ck]
                    proy_j = prom * f_rival
                    linea_p = max(1.5, round((proy_j - colchon) * 2) / 2)
                    prob_p = (1.0 - prob_normal(linea_p, proy_j, desv)) * 100.0
                    props_html.append(
                        f'<div class="prop-row"><div class="prop-info"><span class="prop-player">{jug} <small>({eq_abbr})</small></span>'
                        f'<span class="prop-trend">Prom: {prom:.1f} · Proy: {proy_j:.1f} (Rival permite {pa_rival:.0f} pts)</span></div>'
                        f'<div class="prop-pick"><span class="prop-line">Over {linea_p:.1f} {etq_cat}</span><span class="prop-prob">{prob_p:.0f}%</span></div></div>'
                    )

        bajas_bloque = ""
        if bajas_l or bajas_v:
            bl_txt = ", ".join(bajas_l[:3]) if bajas_l else "Sin bajas"
            bv_txt = ", ".join(bajas_v[:3]) if bajas_v else "Sin bajas"
            bajas_bloque = f'<div class="injuries-box"><span>🏥 <strong>Bajas:</strong> {v_sigla}: {bv_txt} · {l_sigla}: {bl_txt}</span></div>'

        props_bloque = ""
        if props_html:
            props_bloque = f'<div class="props-section"><div class="section-label">🎯 PROPS DE JUGADORES PROYECTADOS</div>{"".join(props_html)}</div>'

        tarjeta = f'''<article class="card" data-high="{es_alta}">
  <div class="card-top"><span class="sim-badge">2,500 SIMULACIONES</span><span class="conf-badge {clase_conf}">{etiqueta_conf} · {conf_pct:.1f}%</span></div>
  <div class="matchup">
    <div class="team"><img src="{v_logo}" alt="{v_sigla}" loading="lazy" onerror="this.style.display='none'"><div class="team-name">{v_nombre}</div><div class="team-rec">{v_st['w']}-{v_st['l']} (Vis: {v_fuera})</div></div>
    <div class="sim-score-box"><div class="sim-label">MARCADOR SIMULADO</div><div class="sim-numbers">{proy_v:.0f} <span>-</span> {proy_l:.0f}</div><div class="sim-range">{rango_txt}</div></div>
    <div class="team"><img src="{l_logo}" alt="{l_sigla}" loading="lazy" onerror="this.style.display='none'"><div class="team-name">{l_nombre}</div><div class="team-rec">{l_st['w']}-{l_st['l']} (Loc: {l_casa})</div></div>
  </div>
  <div class="prob-bar-wrap">
    <div class="prob-labels"><span>{v_sigla} {prob_v:.1f}%</span><span>{l_sigla} {prob_l:.1f}%</span></div>
    <div class="prob-bar"><div class="prob-fill-v" style="width:{prob_v:.1f}%"></div><div class="prob-fill-l" style="width:{prob_l:.1f}%"></div></div>
  </div>
  <div class="picks-grid">
    <div class="pick-box"><div class="pick-title">GANADOR</div><div class="pick-val accent-green">{fav_sigla}</div><div class="pick-sub">{fav_nombre}</div></div>
    <div class="pick-box"><div class="pick-title">HÁNDICAP</div><div class="pick-val accent-cyan">{hc_pick}</div><div class="pick-sub">{hc_razon}</div></div>
    <div class="pick-box"><div class="pick-title">TOTAL PUNTOS</div><div class="pick-val accent-amber">{ou_pick}</div><div class="pick-sub">{ou_razon}</div></div>
  </div>
  <div class="trend-box">
        <div class="section-label">📊 TENDENCIA Y ESTADÍSTICAS DEL PICK</div>
    <p><strong>{l_sigla}</strong> (Racha: {html.escape(str(l_st['streak']))}, Dif: {l_st['diff']:+.1f}) anota <strong>{l_st['pf']:.1f}</strong> y permite <strong>{l_st['pa']:.1f}</strong>. <strong>{v_sigla}</strong> (Racha: {html.escape(str(v_st['streak']))}, Dif: {v_st['diff']:+.1f}) anota <strong>{v_st['pf']:.1f}</strong> y permite <strong>{v_st['pa']:.1f}</strong> pts/j.</p>
    {bajas_bloque}
  </div>
  {props_bloque}
</article>'''
        tarjetas_html.append(tarjeta)

    contenido = "".join(tarjetas_html) if tarjetas_html else '<div class="empty-state">🏀 No hay partidos oficiales de la NBA programados para hoy.</div>'

    pagina = (
        HTML_TEMPLATE
        .replace("{{TOTAL_JUEGOS}}", str(len(partidos)))
        .replace("{{ALTA_CONF}}", str(alta_conf_count))
        .replace("{{HORA}}", hora_col)
        .replace("{{CONTENIDO}}", contenido)
    )

    with open("index.html", "w", encoding="utf-8") as f:
        f.write(pagina)


if __name__ == "__main__":
    main()

# FIN DEL ARCHIVO
