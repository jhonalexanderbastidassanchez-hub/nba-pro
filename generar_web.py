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


def obtener_equipos_b2b(fecha_hoy_dt):
    ayer_str = (fecha_hoy_dt - timedelta(days=1)).strftime("%Y%m%d")
    sb_ayer = obtener_json(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={ayer_str}")
    equipos_ayer = set()
    for ev in sb_ayer.get("events", []):
        for comp in ev.get("competitions", []):
            for c in comp.get("competitors", []):
                tid = str(c.get("team", {}).get("id", ""))
                if tid:
                    equipos_ayer.add(tid)
    return equipos_ayer


def cargar_stats_jugadores(team_ids):
    por_id = {}
    por_abbr = {}
    url = (
        "https://site.web.api.espn.com/apis/common/v3/sports/basketball/nba/"
        "statistics/byathlete?region=us&lang=en&contentorigin=espn&isqualified=false&page=1&limit=350&sort=offensive.avgPoints:desc"
    )
    data = obtener_json(url)
    cat_indices = {}
    for cat in data.get("categories", []):
        cname = cat.get("name", "")
        names = cat.get("names", [])
        cat_indices[cname] = {stat_name: idx for idx, stat_name in enumerate(names)}

    for item in data.get("athletes", []):
        ath = item.get("athlete", {})
        nombre = ath.get("displayName", "")
        team_obj = ath.get("team") or (ath.get("teams")[0] if ath.get("teams") else {})
        t_id = str(team_obj.get("id", "") or ath.get("teamId", ""))
        t_abbr = str(team_obj.get("abbreviation", "") or ath.get("teamAbbreviation", ""))
        if not nombre or (not t_id and not t_abbr):
            continue

        vals_map = {}
        for c in item.get("categories", []):
            cname = c.get("name", "")
            values = c.get("values", [])
            idx_map = cat_indices.get(cname, {})
            for sname, idx in idx_map.items():
                if idx < len(values):
                    try:
                        vals_map[sname] = float(values[idx])
                    except (ValueError, TypeError):
                        pass

        pts = vals_map.get("avgPoints", 0.0)
        reb = vals_map.get("avgRebounds", 0.0)
        ast = vals_map.get("avgAssists", 0.0)
        if pts > 0:
            registro = {"nombre": nombre, "pts": pts, "reb": reb, "ast": ast}
            if t_id:
                por_id.setdefault(t_id, []).append(registro)
            if t_abbr:
                por_abbr.setdefault(t_abbr, []).append(registro)

    # Respaldo directo por equipo en paralelo si falta algun equipo
    faltantes = [tid for tid in team_ids if len(por_id.get(tid, [])) < 2]
    if faltantes:
        def fetch_team_leaders(tid):
            d = obtener_json(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{tid}/leaders")
            mapa = {}
            for cat in d.get("leaders", []):
                ck = cat.get("name", "")
                for entry in cat.get("leaders", [])[:4]:
                    ath = entry.get("athlete", {})
                    nom = ath.get("displayName", "")
                    val = float(entry.get("value", 0.0))
                    if not nom:
                        continue
                    mapa.setdefault(nom, {"nombre": nom, "pts": 0.0, "reb": 0.0, "ast": 0.0})
                    if ck == "points":
                        mapa[nom]["pts"] = val
                    elif ck == "rebounds":
                        mapa[nom]["reb"] = val
                    elif ck == "assists":
                        mapa[nom]["ast"] = val
            return tid, list(mapa.values())

        with ThreadPoolExecutor(max_workers=6) as pool:
            for tid, lista in pool.map(fetch_team_leaders, faltantes):
                if lista:
                    por_id[tid] = lista

    return por_id, por_abbr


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
      --red: #f87171;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; -webkit-tap-highlight-color: transparent; }
    body {
      background: var(--bg);
      color: var(--text);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
      line-height: 1.45;
      padding: 14px 12px 56px;
      font-variant-numeric: tabular-nums;
    }
    .container { max-width: 720px; margin: 0 auto; }
    header { display: flex; flex-direction: column; gap: 5px; margin-bottom: 14px; padding-bottom: 12px; border-bottom: 1px solid var(--border); }
    .title-row { display: flex; align-items: center; justify-content: space-between; }
    h1 { font-size: 1.3rem; font-weight: 800; letter-spacing: -0.02em; }
    h1 span { color: var(--green); }
    .live-pill { background: rgba(16, 185, 129, 0.14); color: var(--green); border: 1px solid rgba(16, 185, 129, 0.3); font-size: 0.7rem; font-weight: 700; padding: 3px 9px; border-radius: 999px; }
    .subtitle { color: var(--muted); font-size: 0.78rem; }

    .parlay-box {
      background: linear-gradient(135deg, rgba(16, 185, 129, 0.12) 0%, rgba(56, 189, 248, 0.08) 100%);
      border: 1px solid rgba(16, 185, 129, 0.3);
      border-radius: 16px;
      padding: 13px 14px;
      margin-bottom: 14px;
    }
    .parlay-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
    .parlay-title { font-size: 0.76rem; font-weight: 800; color: #34d399; letter-spacing: 0.03em; }
    .parlay-prob { font-size: 0.72rem; font-weight: 700; color: var(--text); background: rgba(0,0,0,0.35); padding: 2px 8px; border-radius: 999px; }
    .parlay-list { display: flex; flex-direction: column; gap: 6px; margin-bottom: 10px; }
    .parlay-item { display: flex; justify-content: space-between; align-items: center; font-size: 0.79rem; background: rgba(8, 12, 20, 0.55); padding: 6px 10px; border-radius: 9px; }
    .parlay-item strong { color: var(--cyan); }
    .stake-bar { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding-top: 8px; border-top: 1px dashed rgba(255,255,255,0.12); font-size: 0.75rem; color: var(--muted); }
    .stake-input { width: 96px; background: var(--card-inner); border: 1px solid var(--border); color: var(--text); padding: 5px 8px; border-radius: 8px; font-size: 0.78rem; font-weight: 700; text-align: right; }
    .stake-out { color: var(--green); font-weight: 800; }

    .search-wrap { margin-bottom: 10px; }
    .search-input {
      width: 100%;
      background: var(--card);
      border: 1px solid var(--border);
      color: var(--text);
      padding: 10px 14px;
      border-radius: 12px;
      font-size: 0.84rem;
      outline: none;
    }
    .search-input:focus { border-color: var(--cyan); }

    .filters { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; margin-bottom: 16px; }
    .filter-btn { background: var(--card); color: var(--muted); border: 1px solid var(--border); padding: 8px 6px; border-radius: 999px; font-size: 0.75rem; font-weight: 700; cursor: pointer; text-align: center; white-space: nowrap; }
    .filter-btn.active { background: var(--text); color: var(--bg); border-color: var(--text); }

    .card { background: linear-gradient(180deg, #131c2e 0%, #0f1624 100%); border: 1px solid var(--border); border-radius: 18px; padding: 15px; margin-bottom: 16px; box-shadow: 0 10px 25px -5px rgba(0,0,0,0.45); content-visibility: auto; contain-intrinsic-size: 560px; }
    .card.hidden { display: none; }
    .card-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
    .sim-badge { font-size: 0.65rem; font-weight: 700; letter-spacing: 0.04em; color: var(--muted); }
    .conf-badge { font-size: 0.7rem; font-weight: 800; padding: 3px 10px; border-radius: 999px; }
    .badge-high { background: rgba(16, 185, 129, 0.16); color: #34d399; border: 1px solid rgba(16, 185, 129, 0.35); }
    .badge-medhigh { background: rgba(56, 189, 248, 0.16); color: #7dd3fc; border: 1px solid rgba(56, 189, 248, 0.35); }
    .badge-med { background: rgba(245, 158, 11, 0.16); color: #fbbf24; border: 1px solid rgba(245, 158, 11, 0.35); }
    .badge-low { background: rgba(156, 163, 175, 0.16); color: #d1d5db; border: 1px solid rgba(156, 163, 175, 0.3); }

    .matchup { display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; gap: 8px; text-align: center; margin-bottom: 12px; }
    .team img { width: 42px; height: 42px; object-fit: contain; margin-bottom: 3px; }
    .team-name { font-weight: 700; font-size: 0.92rem; }
    .team-rec { font-size: 0.71rem; color: var(--muted); }
    .b2b-tag { display: inline-block; margin-top: 3px; font-size: 0.62rem; font-weight: 800; color: #fbbf24; background: rgba(245, 158, 11, 0.15); border: 1px solid rgba(245, 158, 11, 0.3); padding: 1px 6px; border-radius: 6px; }

    .sim-score-box { background: var(--card-inner); border: 1px solid var(--border); border-radius: 12px; padding: 8px 10px; }
    .sim-label { font-size: 0.59rem; font-weight: 700; color: var(--cyan); letter-spacing: 0.05em; }
    .sim-numbers { font-size: 1.4rem; font-weight: 800; margin: 2px 0; }
    .sim-numbers span { color: var(--muted); font-weight: 400; }
    .sim-range { font-size: 0.65rem; color: var(--muted); }
    .sim-half { font-size: 0.62rem; color: #93c5fd; margin-top: 2px; }

    .prob-bar-wrap { margin-bottom: 12px; }
    .prob-labels { display: flex; justify-content: space-between; font-size: 0.73rem; font-weight: 700; margin-bottom: 4px; color: #d1d5db; }
    .prob-bar { display: flex; height: 7px; border-radius: 999px; overflow: hidden; background: #1f2937; gap: 2px; }
    .prob-fill-v { background: var(--purple); }
    .prob-fill-l { background: var(--green); }

    .picks-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 7px; margin-bottom: 12px; }
    .pick-box { background: var(--card-inner); border: 1px solid var(--border); border-radius: 12px; padding: 9px 6px; text-align: center; display: flex; flex-direction: column; justify-content: center; }
    .pick-title { font-size: 0.61rem; font-weight: 700; color: var(--muted); margin-bottom: 3px; }
    .pick-val { font-size: 0.9rem; font-weight: 800; }
    .pick-sub { font-size: 0.63rem; color: var(--muted); margin-top: 3px; line-height: 1.25; }
    .accent-green { color: var(--green); }
    .accent-cyan { color: var(--cyan); }
    .accent-amber { color: var(--amber); }

    .trend-box, .props-section { background: var(--card-inner); border: 1px solid var(--border); border-radius: 12px; padding: 11px 12px; margin-top: 10px; }
    .section-label { font-size: 0.67rem; font-weight: 800; color: var(--muted); letter-spacing: 0.04em; margin-bottom: 6px; }
    .trend-box p { font-size: 0.79rem; color: #d1d5db; margin-bottom: 6px; }
    .trend-box p:last-child { margin-bottom: 0; }
    .hc-explain { color: #93c5fd !important; font-size: 0.75rem !important; }
    .injuries-box { margin-top: 8px; padding-top: 8px; border-top: 1px dashed var(--border); font-size: 0.74rem; color: #fca5a5; }

    .prop-row { display: flex; justify-content: space-between; align-items: center; gap: 8px; padding: 8px 0; border-bottom: 1px solid var(--border); }
    .prop-row:last-child { border-bottom: none; padding-bottom: 0; }
    .prop-info { display: flex; flex-direction: column; }
    .prop-player { font-size: 0.82rem; font-weight: 700; }
    .prop-player small { color: var(--muted); font-weight: 600; }
    .prop-trend { font-size: 0.69rem; color: var(--muted); }
    .prop-pick { display: flex; align-items: center; gap: 6px; flex-shrink: 0; }
    .prop-line { background: rgba(56, 189, 248, 0.14); color: var(--cyan); border: 1px solid rgba(56, 189, 248, 0.3); font-size: 0.72rem; font-weight: 800; padding: 4px 8px; border-radius: 8px; }
    .prop-prob { font-size: 0.74rem; font-weight: 800; color: var(--green); min-width: 32px; text-align: right; }
    .props-match-header { display: none; font-size: 0.78rem; font-weight: 800; color: var(--cyan); margin-bottom: 8px; }
    .empty-state { text-align: center; padding: 40px 20px; background: var(--card); border-radius: 16px; color: var(--muted); }

    body.only-props .card-top, body.only-props .matchup, body.only-props .prob-bar-wrap, body.only-props .picks-grid, body.only-props .trend-box { display: none; }
    body.only-props .props-match-header { display: block; }
    body.only-props .props-section { margin-top: 0; }
  </style>
</head>
<body>
  <div class="container">
    <header>
      <div class="title-row">
        <h1>NBA <span>Analytics Pro</span></h1>
        <span class="live-pill">{{TOTAL_JUEGOS}} PARTIDOS</span>
      </div>
      <div class="subtitle">Actualizado: {{HORA}} (UTC-5) · Monte Carlo + Fatiga B2B</div>
    </header>

    {{PARLAY_HTML}}

    <div class="search-wrap">
      <input type="search" id="buscador" class="search-input" placeholder="🔍 Buscar equipo o jugador (ej. Lakers, LeBron, Spurs)..." oninput="buscar(this.value)">
    </div>

    <nav class="filters">
      <button class="filter-btn active" onclick="filtrar('all', this)">Todos ({{TOTAL_JUEGOS}})</button>
      <button class="filter-btn" onclick="filtrar('high', this)">🔥 Top Picks ({{ALTA_CONF}})</button>
      <button class="filter-btn" onclick="filtrar('props', this)">🎯 Props Jugadores</button>
    </nav>

    <main id="lista-partidos">{{CONTENIDO}}</main>
  </div>

  <script>
    let modoActual = 'all';
    function aplicarFiltros() {
      const q = (document.getElementById('buscador').value || '').toLowerCase().trim();
      document.body.classList.toggle('only-props', modoActual === 'props');
      document.querySelectorAll('.card').forEach(c => {
        const pasaModo = (modoActual !== 'high') || (c.dataset.high === 'true');
        const pasaTexto = !q || (c.dataset.search || '').includes(q);
        c.classList.toggle('hidden', !(pasaModo && pasaTexto));
      });
    }
    function filtrar(modo, btn) {
      modoActual = modo;
      document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      aplicarFiltros();
    }
    function buscar() {
      aplicarFiltros();
    }
    function calcStake(val) {
      const monto = parseFloat(val) || 0;
      const out = document.getElementById('stake-retorno');
      if (out) {
        const cuotaEst = parseFloat(out.dataset.cuota || '2.85');
        out.textContent = '$' + (monto * cuotaEst).toLocaleString('es-CO', { maximumFractionDigits: 0 });
      }
    }
  </script>
</body>
</html>'''


def main():
    ahora_col = datetime.now(timezone(timedelta(hours=-5)))
    equipos_b2b = obtener_equipos_b2b(ahora_col)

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

    team_ids_hoy = []
    event_ids = []
    for p in partidos:
        if p.get("id"):
            event_ids.append(str(p["id"]))
        for c in p.get("competitions", [{}])[0].get("competitors", []):
            tid = str(c.get("team", {}).get("id", ""))
            if tid:
                team_ids_hoy.append(tid)

    jugadores_por_id, jugadores_por_abbr = cargar_stats_jugadores(team_ids_hoy)

    resumenes = {}
    if event_ids:
        with ThreadPoolExecutor(max_workers=6) as pool:
            urls = [f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={eid}" for eid in event_ids]
            for eid, data in zip(event_ids, pool.map(obtener_json, urls)):
                resumenes[eid] = data

    hora_col = ahora_col.strftime("%d/%m/%Y · %I:%M %p")
    VENTAJA_LOCAL = 2.8
    PENALIZACION_B2B = 2.2
    SIMULACIONES = 2500
    random.seed(ahora_col.strftime("%Y%m%d"))

    tarjetas_html = []
    alta_conf_count = 0
    candidatos_parlay = []

    for partido in partidos:
        eid = str(partido.get("id", ""))
        comp = partido["competitions"][0]["competitors"]
        local = next(c for c in comp if c["homeAway"] == "home")
        visita = next(c for c in comp if c["homeAway"] == "away")

        l_id = str(local["team"]["id"])
        v_id = str(visita["team"]["id"])
        l_sigla_raw = local["team"]["abbreviation"]
        v_sigla_raw = visita["team"]["abbreviation"]
        l_sigla = html.escape(l_sigla_raw)
        v_sigla = html.escape(v_sigla_raw)
        l_nombre = html.escape(local["team"]["shortDisplayName"])
        v_nombre = html.escape(visita["team"]["shortDisplayName"])
        l_logo = html.escape(local["team"].get("logo", ""))
        v_logo = html.escape(visita["team"].get("logo", ""))

        l_casa = html.escape(next((r["summary"] for r in local.get("records", []) if r.get("type") == "home"), "-"))
        v_fuera = html.escape(next((r["summary"] for r in visita.get("records", []) if r.get("type") == "road"), "-"))

        l_st = equipos.get(l_id, {"pf": 114.0, "pa": 114.0, "w": 0, "l": 0, "diff": 0.0, "streak": "-"})
        v_st = equipos.get(v_id, {"pf": 114.0, "pa": 114.0, "w": 0, "l": 0, "diff": 0.0, "streak": "-"})

        l_b2b = l_id in equipos_b2b
        v_b2b = v_id in equipos_b2b
        b2b_tag_l = '<div class="b2b-tag">⚡ B2B (Jugó ayer)</div>' if l_b2b else ""
        b2b_tag_v = '<div class="b2b-tag">⚡ B2B (Jugó ayer)</div>' if v_b2b else ""

        resumen = resumenes.get(eid, {})

        bajas_l, bajas_v = [], []
        nombres_out = set()
        for grupo in resumen.get("injuries", []):
            t_id = str(grupo.get("team", {}).get("id", ""))
            for inj in grupo.get("injuries", []):
                est = inj.get("status", "")
                jug = inj.get("athlete", {}).get("displayName", "")
                if est in ("Out", "Doubtful", "Questionable") and jug:
                    if est in ("Out", "Doubtful"):
                        nombres_out.add(jug.lower())
                    item = f"{html.escape(jug)} ({html.escape(est)})"
                    if t_id == l_id:
                        bajas_l.append(item)
                    elif t_id == v_id:
                        bajas_v.append(item)

        ajuste_l = min(sum(1 for b in bajas_l if "(Out)" in b), 3) * 1.1 + (PENALIZACION_B2B if l_b2b else 0.0)
        ajuste_v = min(sum(1 for b in bajas_v if "(Out)" in b), 3) * 1.1 + (PENALIZACION_B2B if v_b2b else 0.0)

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

        pts_v_show = int(round(proy_v))
        pts_l_show = int(round(proy_l))
        if pts_v_show == pts_l_show:
            if prob_l >= prob_v:
                pts_l_show += 1
            else:
                pts_v_show += 1

        half_v = int(round(pts_v_show * 0.505))
        half_l = int(round(pts_l_show * 0.505))

        margenes.sort()
        p25 = margenes[int(SIMULACIONES * 0.25)]
        p75 = margenes[int(SIMULACIONES * 0.75)]

        if prob_l >= prob_v:
            fav_sigla, fav_nombre, conf_pct = l_sigla, l_nombre, prob_l
            rango_txt = f"Gana {l_sigla} por {max(1, int(round(abs(p25))))} a {max(2, int(round(abs(p75))))} pts"
        else:
            fav_sigla, fav_nombre, conf_pct = v_sigla, v_nombre, prob_v
            rango_txt = f"Gana {v_sigla} por {max(1, int(round(abs(p75))))} a {max(2, int(round(abs(p25))))} pts"

        etiqueta_conf, clase_conf = nivel_confianza(conf_pct)
        es_alta = "true" if conf_pct >= 62.0 else "false"
        if conf_pct >= 62.0:
            alta_conf_count += 1

        candidatos_parlay.append({
            "prob": conf_pct,
            "texto": f"{v_sigla} @ {l_sigla} · Ganador: <strong>{fav_sigla}</strong>",
            "cuota": max(1.22, round(100.0 / max(conf_pct, 52.0) * 0.93, 2))
        })

        # Hándicap con explicación clara
        if spread_mercado is not None:
            sp = float(spread_mercado)
            if dif_proy + sp >= 0:
                hc_eq = l_sigla
                hc_val = sp
            else:
                hc_eq = v_sigla
                hc_val = -sp
        else:
            if dif_proy >= 0:
                hc_eq = l_sigla
                hc_val = -max(1.5, round((dif_proy - 2.5) * 2) / 2)
            else:
                hc_eq = v_sigla
                hc_val = -max(1.5, round((abs(dif_proy) - 2.5) * 2) / 2)

        hc_pick = f"{hc_eq} {hc_val:+.1f}"
        if hc_val > 0:
            max_derrota = int(math.floor(hc_val))
            hc_sub = f"{hc_eq} gana o pierde máx. {max_derrota} pts"
            hc_nota = f"💡 <strong>Hándicap ({hc_pick}):</strong> Ganas si {hc_eq} gana el partido o si pierde por {max_derrota} puntos o menos."
        else:
            min_victoria = int(math.floor(abs(hc_val))) + 1
            hc_sub = f"{hc_eq} debe ganar por {min_victoria}+ pts"
            hc_nota = f"💡 <strong>Hándicap ({hc_pick}):</strong> El modelo ve ventaja clara de {hc_eq}; ganas si vence por {min_victoria} puntos o más."

        # Over / Under
        if ou_mercado is not None:
            ref_ou = float(ou_mercado)
            p_over = (sum(1 for t in totales if t > ref_ou) / SIMULACIONES) * 100.0
            if p_over >= 50.0:
                ou_pick = f"OVER {ref_ou:.1f}"
                conf_ou = p_over
            else:
                ou_pick = f"UNDER {ref_ou:.1f}"
                conf_ou = 100.0 - p_over
            ou_razon = f"Proy. {total_proy:.1f} pts ({conf_ou:.0f}% sim)"
        else:
            if total_proy >= 226.0:
                ref_ou = round((total_proy - 3.5) * 2) / 2
                ou_pick = f"OVER {ref_ou:.1f}"
            else:
                ref_ou = round((total_proy + 3.5) * 2) / 2
                ou_pick = f"UNDER {ref_ou:.1f}"
            conf_ou = 60.0
            ou_razon = f"Total simulado {total_proy:.1f} pts"

        if conf_ou >= 62.0:
            candidatos_parlay.append({
                "prob": conf_ou,
                "texto": f"{v_sigla} @ {l_sigla} · <strong>{ou_pick}</strong>",
                "cuota": 1.85
            })

  # Props de jugadores (PTS, REB, AST, PRA)
        props_html = []
        nombres_busqueda = [l_sigla_raw.lower(), v_sigla_raw.lower(), l_nombre.lower(), v_nombre.lower()]
        f_def_l = max(0.94, min(1.06, l_st["pa"] / 114.0))
        f_def_v = max(0.94, min(1.06, v_st["pa"] / 114.0))

        for eq_id, eq_abbr_raw, eq_sigla, f_rival, pa_rival in [
            (v_id, v_sigla_raw, v_sigla, f_def_l, l_st["pa"]),
            (l_id, l_sigla_raw, l_sigla, f_def_v, v_st["pa"]),
        ]:
            lista_raw = jugadores_por_id.get(eq_id) or jugadores_por_abbr.get(eq_abbr_raw) or []
            plantilla = [j for j in lista_raw if j["nombre"].lower() not in nombres_out]
            if not plantilla:
                continue

            top_pts = max(plantilla, key=lambda x: x["pts"])
            if top_pts["pts"] >= 11.0:
                nombres_busqueda.append(top_pts["nombre"].lower())
                proy_p = top_pts["pts"] * f_rival
                linea_p = max(9.5, round((proy_p - 1.5) * 2) / 2)
                prob_p = (1.0 - prob_normal(linea_p, proy_p, 6.2)) * 100.0
                props_html.append(
                    f'<div class="prop-row"><div class="prop-info"><span class="prop-player">{html.escape(top_pts["nombre"])} <small>({eq_sigla})</small></span>'
                    f'<span class="prop-trend">Prom: {top_pts["pts"]:.1f} pts · Proy: {proy_p:.1f} (Rival permite {pa_rival:.0f})</span></div>'
                    f'<div class="prop-pick"><span class="prop-line">Over {linea_p:.1f} PTS</span><span class="prop-prob">{prob_p:.0f}%</span></div></div>'
                )
                if prob_p >= 64.0:
                    candidatos_parlay.append({
                        "prob": prob_p,
                        "texto": f"{html.escape(top_pts['nombre'])} ({eq_sigla}) · <strong>Over {linea_p:.1f} PTS</strong>",
                        "cuota": 1.80
                    })

            candidatos_sec = [j for j in plantilla if j["nombre"] != top_pts["nombre"]] or plantilla
            top_reb = max(candidatos_sec, key=lambda x: x["reb"])
            top_ast = max(candidatos_sec, key=lambda x: x["ast"])

            if top_reb["reb"] >= top_ast["ast"] and top_reb["reb"] >= 4.5:
                nombres_busqueda.append(top_reb["nombre"].lower())
                proy_r = top_reb["reb"] * f_rival
                linea_r = max(4.5, round((proy_r - 1.0) * 2) / 2)
                prob_r = (1.0 - prob_normal(linea_r, proy_r, 2.7)) * 100.0
                props_html.append(
                    f'<div class="prop-row"><div class="prop-info"><span class="prop-player">{html.escape(top_reb["nombre"])} <small>({eq_sigla})</small></span>'
                    f'<span class="prop-trend">Prom: {top_reb["reb"]:.1f} reb · Proy: {proy_r:.1f} reb/j</span></div>'
                    f'<div class="prop-pick"><span class="prop-line">Over {linea_r:.1f} REB</span><span class="prop-prob">{prob_r:.0f}%</span></div></div>'
                )
            elif top_ast["ast"] >= 3.8:
                nombres_busqueda.append(top_ast["nombre"].lower())
                proy_a = top_ast["ast"] * f_rival
                linea_a = max(3.5, round((proy_a - 1.0) * 2) / 2)
                prob_a = (1.0 - prob_normal(linea_a, proy_a, 2.4)) * 100.0
                props_html.append(
                    f'<div class="prop-row"><div class="prop-info"><span class="prop-player">{html.escape(top_ast["nombre"])} <small>({eq_sigla})</small></span>'
                    f'<span class="prop-trend">Prom: {top_ast["ast"]:.1f} ast · Proy: {proy_a:.1f} ast/j</span></div>'
                    f'<div class="prop-pick"><span class="prop-line">Over {linea_a:.1f} AST</span><span class="prop-prob">{prob_a:.0f}%</span></div></div>'
                )

            # Prop combinado PRA (Puntos + Rebotes + Asistencias) de la estrella
            pra_base = top_pts["pts"] + top_pts["reb"] + top_pts["ast"]
            if pra_base >= 22.0:
                proy_pra = pra_base * f_rival
                linea_pra = max(19.5, round((proy_pra - 2.0) * 2) / 2)
                prob_pra = (1.0 - prob_normal(linea_pra, proy_pra, 7.5)) * 100.0
                props_html.append(
                    f'<div class="prop-row"><div class="prop-info"><span class="prop-player">{html.escape(top_pts["nombre"])} <small>({eq_sigla})</small></span>'
                    f'<span class="prop-trend">Combo PRA Prom: {pra_base:.1f} · Proy: {proy_pra:.1f}</span></div>'
                    f'<div class="prop-pick"><span class="prop-line">Over {linea_pra:.1f} PRA</span><span class="prop-prob">{prob_pra:.0f}%</span></div></div>'
                )

        bajas_bloque = ""
        if bajas_l or bajas_v:
            bl_txt = ", ".join(bajas_l[:3]) if bajas_l else "Sin bajas"
            bv_txt = ", ".join(bajas_v[:3]) if bajas_v else "Sin bajas"
            bajas_bloque = f'<div class="injuries-box"><span>🏥 <strong>Bajas:</strong> {v_sigla}: {bv_txt} · {l_sigla}: {bl_txt}</span></div>'

        props_bloque = ""
        if props_html:
            props_bloque = (
                f'<div class="props-section">'
                f'<div class="props-match-header">🏀 {v_sigla} @ {l_sigla}</div>'
                f'<div class="section-label">🎯 PROPS DE JUGADORES PROYECTADOS</div>'
                f'{"".join(props_html)}</div>'
            )

        nota_fatiga = ""
        if l_b2b or v_b2b:
            cansados = []
            if v_b2b:
                cansados.append(v_sigla)
            if l_b2b:
                cansados.append(l_sigla)
            nota_fatiga = f" · <strong>Fatiga B2B:</strong> {', '.join(cansados)} jugó anoche (-2.2 pts ajuste)."

        search_attr = html.escape(" ".join(set(nombres_busqueda)))

        tarjeta = f'''<article class="card" data-high="{es_alta}" data-search="{search_attr}">
  <div class="card-top"><span class="sim-badge">2,500 SIMULACIONES</span><span class="conf-badge {clase_conf}">{etiqueta_conf} · {conf_pct:.1f}%</span></div>
  <div class="matchup">
    <div class="team"><img src="{v_logo}" alt="{v_sigla}" loading="lazy" onerror="this.style.display='none'"><div class="team-name">{v_nombre}</div><div class="team-rec">{v_st['w']}-{v_st['l']} (Vis: {v_fuera})</div>{b2b_tag_v}</div>
    <div class="sim-score-box"><div class="sim-label">MARCADOR SIMULADO</div><div class="sim-numbers">{pts_v_show} <span>-</span> {pts_l_show}</div><div class="sim-range">{rango_txt}</div><div class="sim-half">1ra Mitad: {half_v} - {half_l}</div></div>
    <div class="team"><img src="{l_logo}" alt="{l_sigla}" loading="lazy" onerror="this.style.display='none'"><div class="team-name">{l_nombre}</div><div class="team-rec">{l_st['w']}-{l_st['l']} (Loc: {l_casa})</div>{b2b_tag_l}</div>
  </div>
  <div class="prob-bar-wrap">
    <div class="prob-labels"><span>{v_sigla} {prob_v:.1f}%</span><span>{l_sigla} {prob_l:.1f}%</span></div>
    <div class="prob-bar"><div class="prob-fill-v" style="width:{prob_v:.1f}%"></div><div class="prob-fill-l" style="width:{prob_l:.1f}%"></div></div>
  </div>
  <div class="picks-grid">
    <div class="pick-box"><div class="pick-title">GANADOR</div><div class="pick-val accent-green">{fav_sigla}</div><div class="pick-sub">{fav_nombre}</div></div>
    <div class="pick-box"><div class="pick-title">HÁNDICAP</div><div class="pick-val accent-cyan">{hc_pick}</div><div class="pick-sub">{hc_sub}</div></div>
    <div class="pick-box"><div class="pick-title">TOTAL PUNTOS</div><div class="pick-val accent-amber">{ou_pick}</div><div class="pick-sub">{ou_razon}</div></div>
  </div>
  <div class="trend-box">
    <div class="section-label">📊 TENDENCIA Y ESTADÍSTICAS DEL PICK</div>
    <p><strong>{l_sigla}</strong> (Racha: {html.escape(str(l_st['streak']))}, Dif: {l_st['diff']:+.1f}) anota <strong>{l_st['pf']:.1f}</strong> y permite <strong>{l_st['pa']:.1f}</strong>. <strong>{v_sigla}</strong> (Racha: {html.escape(str(v_st['streak']))}, Dif: {v_st['diff']:+.1f}) anota <strong>{v_st['pf']:.1f}</strong> y permite <strong>{v_st['pa']:.1f}</strong> pts/j.{nota_fatiga}</p>
    <p class="hc-explain">{hc_nota}</p>
    {bajas_bloque}
  </div>
  {props_bloque}
</article>'''
        tarjetas_html.append(tarjeta)

    # Construir Combinada Sugerida del Día (Top 3 picks más sólidos)
    parlay_html = ""
    if candidatos_parlay:
        candidatos_parlay.sort(key=lambda x: x["prob"], reverse=True)
        top3 = []
        usados = set()
        for c in candidatos_parlay:
            clave = c["texto"].split("·")[0].strip()
            if clave not in usados:
                top3.append(c)
                usados.add(clave)
            if len(top3) == 3:
                break

        if top3:
            cuota_total = 1.0
            items_p = []
            for it in top3:
                cuota_total *= it["cuota"]
                items_p.append(f'<div class="parlay-item"><span>{it["texto"]}</span><span>{it["prob"]:.0f}%</span></div>')
            cuota_total = round(cuota_total, 2)
            retorno_ini = int(round(10000 * cuota_total))
            parlay_html = f'''<section class="parlay-box">
  <div class="parlay-head">
    <span class="parlay-title">⚡ COMBINADA SUGERIDA DEL DÍA (TOP {len(top3)})</span>
    <span class="parlay-prob">Cuota Est. ~{cuota_total:.2f}</span>
  </div>
  <div class="parlay-list">{"".join(items_p)}</div>
  <div class="stake-bar">
    <span>Simular apuesta: <input type="number" class="stake-input" value="10000" min="1000" step="1000" oninput="calcStake(this.value)"></span>
    <span>Retorno est.: <span id="stake-retorno" class="stake-out" data-cuota="{cuota_total:.2f}">${retorno_ini:,}</span></span>
  </div>
</section>'''.replace(",", ".")

    contenido = "".join(tarjetas_html) if tarjetas_html else '<div class="empty-state">🏀 No hay partidos oficiales de la NBA programados para hoy.</div>'

    pagina = (
        HTML_TEMPLATE
        .replace("{{TOTAL_JUEGOS}}", str(len(partidos)))
        .replace("{{ALTA_CONF}}", str(alta_conf_count))
        .replace("{{HORA}}", hora_col)
        .replace("{{PARLAY_HTML}}", parlay_html)
        .replace("{{CONTENIDO}}", contenido)
    )

    with open("index.html", "w", encoding="utf-8") as f:
        f.write(pagina)


if __name__ == "__main__":
    main()

# FIN DEL ARCHIVO
