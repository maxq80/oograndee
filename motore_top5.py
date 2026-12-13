import io
from datetime import datetime, timedelta
from bs4 import BeautifulSoup
import numpy as np
import pandas as pd
import requests
from scipy.stats import poisson
import streamlit as st

CSS_APP = """
<style>
    .stApp { background-color: #090d16; color: #f8fafc; }
    .hero-clean { text-align: center; padding: 12px 10px 18px 10px; margin-bottom: 10px; }
    .hero-clean h1 { margin: 0; font-size: 3.2rem; font-weight: 900; letter-spacing: 3px; background: linear-gradient(90deg, #38bdf8, #c084fc, #f472b6); -webkit-background-clip: text; -webkit-text-fill-color: transparent; }
    .hero-sub { color: #94a3b8; font-size: 1.02rem; margin-top: 4px; letter-spacing: 0.6px; font-weight: 500; }
    .box { background: #111827; border: 1px solid #1f2937; border-radius: 14px; padding: 14px; text-align: center; }
    .box-t { color: #9ca3af; font-size: 0.75rem; text-transform: uppercase; letter-spacing: 1px; }
    .box-v { color: #ffffff; font-size: 1.22rem; font-weight: 800; margin: 4px 0; }
    .box-s { color: #38bdf8; font-size: 0.82rem; font-weight: 600; }
    .form-card { background: #111827; border: 1px solid #334155; border-radius: 12px; padding: 12px 16px; margin-bottom: 10px; }
    .p-row { background: #111827; border-left: 4px solid #38bdf8; border-radius: 8px; padding: 9px 12px; margin-bottom: 7px; font-size: 0.88rem; }
    .p-red { border-left-color: #f43f5e; }
    .p-pur { border-left-color: #c084fc; }
    .p-yel { border-left-color: #facc15; }
    .p-org { border-left-color: #fb923c; }
    .badge-ctx { display: inline-block; background: #1e293b; border: 1px solid #38bdf8; color: #38bdf8; padding: 3px 10px; border-radius: 20px; font-size: 0.8rem; font-weight: 600; margin-right: 6px; margin-bottom: 6px; }
</style>
<div class="hero-clean">
    <h1>OO GRANDEE</h1>
    <div class="hero-sub">Live Predictor • Top 5 Campionati & Coppe Europee 2026/27</div>
</div>
"""

LEGHE_CONFIG = {
    "🇮🇹 Serie A": {"csv": "I1", "slug": "italy-serie-a", "nome": "Serie A"},
    "🏴󠁧󠁢󠁥󠁮󠁧󠁿 Premier League": {"csv": "E0", "slug": "england-premier-league", "nome": "Premier League"},
    "🇪🇸 La Liga": {"csv": "SP1", "slug": "spain-la-liga", "nome": "La Liga"},
    "🇩🇪 Bundesliga": {"csv": "D1", "slug": "germany-bundesliga", "nome": "Bundesliga"},
    "🇫🇷 Ligue 1": {"csv": "F1", "slug": "france-ligue-1", "nome": "Ligue 1"},
    "🏆 Champions League": {"csv": "ALL", "slug": "uefa-champions-league", "nome": "Champions League"},
    "🥈 Europa League": {"csv": "ALL", "slug": "uefa-europa-league", "nome": "Europa League"},
    "🥉 Conference League": {"csv": "ALL", "slug": "uefa-conference-league", "nome": "Conference League"},
}

DERBY_PAIRS = [
    ("inter", "milan"), ("roma", "lazio"), ("juventus", "torino"), ("genoa", "sampdoria"),
    ("napoli", "roma"), ("fiorentina", "juventus"), ("atalanta", "brescia"), ("bologna", "fiorentina"),
    ("arsenal", "tottenham"), ("liverpool", "everton"), ("manchester", "manchester"), ("chelsea", "arsenal"),
    ("real madrid", "atletico"), ("barcelona", "espanyol"), ("real betis", "sevilla"), ("athletic", "real sociedad"),
    ("bayern", "dortmund"), ("schalke", "dortmund"), ("hamburger", "st. pauli"), ("koln", "leverkusen"),
    ("paris", "marseille"), ("lyon", "saint-etienne"), ("lyon", "marseille"), ("nice", "monaco"),
]

def converti_ora_italia(ora_str):
    if not ora_str or ":" not in ora_str:
        return ora_str
    try:
        parte_ora = ora_str.strip().split()[0]
        h, m = map(int, parte_ora.split(":"))
        dt = datetime(2026, 12, 1, h, m) + timedelta(hours=1)
        return dt.strftime("%H:%M")
    except Exception:
        return ora_str

def rileva_contesto_partita(casa, trasf, rc, rt):
    c_low, t_low = casa.lower(), trasf.lower()
    is_derby = any((a in c_low and b in t_low) or (b in c_low and a in t_low) for a, b in DERBY_PAIRS)
    forza_c = (rc["GF_C"] * 1.2 + rc["GF_U5"]) - (rc["GS_C"] * 0.8)
    forza_t = (rt["GF_T"] * 1.2 + rt["GF_U5"]) - (rt["GS_T"] * 0.8)
    diff_forza = forza_c - forza_t
    ultima_spiaggia_c = (rc["PT_U5"] <= 4) or (rc["GS_U5"] >= 1.8)
    ultima_spiaggia_t = (rt["PT_U5"] <= 4) or (rt["GS_U5"] >= 1.8)
    assedio_c = (diff_forza >= 0.85)
    assedio_t = (diff_forza <= -0.85)

    tag_contesto = []
    if is_derby:
        tag_contesto.append("🔥 Derby / Partita Sentita (+Falli & Cartellini)")
    if assedio_c:
        tag_contesto.append(f"⚔️ {casa} a trazione anteriore vs {trasf} chiusa")
    elif assedio_t:
        tag_contesto.append(f"⚔️ {trasf} a trazione anteriore vs {casa} chiusa")
    if ultima_spiaggia_c:
        tag_contesto.append(f"🚨 {casa} obbligata a fare punti (Alta intensità)")
    if ultima_spiaggia_t:
        tag_contesto.append(f"🚨 {trasf} obbligata a fare punti (Alta intensità)")

    return {
        "is_derby": is_derby,
        "diff_forza": diff_forza,
        "assedio_c": assedio_c,
        "assedio_t": assedio_t,
        "ultima_spiaggia_c": ultima_spiaggia_c,
        "ultima_spiaggia_t": ultima_spiaggia_t,
        "tags": tag_contesto,
    }

@st.cache_data(ttl=1800)
def scarica_lega_e_calendario(codice_csv, slug_lega, nome_lega=""):
    codici = ["I1", "E0", "SP1", "D1", "F1"] if codice_csv == "ALL" else [codice_csv]
    dfs = []
    for c_code in codici:
        try:
            url_csv = "https://football-data.co.uk" + "/mmz4281/2627/" + c_code + ".csv"
            resp = requests.get(url_csv, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
            resp.raise_for_status()
            dfs.append(pd.read_csv(io.StringIO(resp.text)).dropna(subset=["HomeTeam", "AwayTeam", "FTHG", "FTAG"]))
        except Exception:
            pass

    df = pd.concat(dfs, ignore_index=True) if dfs else pd.DataFrame(columns=["HomeTeam", "AwayTeam", "FTHG", "FTAG"])

    stats, ultime3 = {}, {}
    for sq in sorted(df["HomeTeam"].unique()):
        c, t = df[df["HomeTeam"] == sq], df[df["AwayTeam"] == sq]
        pg = len(c) + len(t)
        if pg == 0:
            continue
        lista_m = []
        for idx, r in df[(df["HomeTeam"] == sq) | (df["AwayTeam"] == sq)].iterrows():
            gf = int(r["FTHG"]) if r["HomeTeam"] == sq else int(r["FTAG"])
            gs = int(r["FTAG"]) if r["HomeTeam"] == sq else int(r["FTHG"])
            avv = r["AwayTeam"] if r["HomeTeam"] == sq else r["HomeTeam"]
            dove = "C" if r["HomeTeam"] == sq else "T"
            pt = 3 if gf > gs else (1 if gf == gs else 0)
            esito = "🟢 V" if gf > gs else ("🟡 P" if gf == gs else "🔴 S")
            lista_m.append((idx, f"{esito} {gf}-{gs} vs {avv} ({dove})", gf, gs, pt))
        lista_m.sort(key=lambda x: x[0])
        ultime3[sq] = [x[1] for x in lista_m[-3:]]
        u5 = lista_m[-5:]
        stats[sq] = {
            "GF_C": float(np.clip(c["FTHG"].mean() if len(c) else 1.3, 0.7, 2.5)),
            "GS_C": float(np.clip(c["FTAG"].mean() if len(c) else 1.1, 0.6, 2.3)),
            "GF_T": float(np.clip(t["FTAG"].mean() if len(t) else 1.1, 0.6, 2.2)),
            "GS_T": float(np.clip(t["FTHG"].mean() if len(t) else 1.3, 0.7, 2.4)),
            "GF_U5": float(np.clip(np.mean([x[2] for x in u5]), 0.5, 2.7)),
            "GS_U5": float(np.clip(np.mean([x[3] for x in u5]), 0.5, 2.6)),
            "PT_U5": int(sum(x[4] for x in u5)),
            "G_1T": float(np.clip((c["HTHG"].sum() + t["HTAG"].sum()) / pg if "HTHG" in df.columns else 0.55, 0.25, 1.2)),
            "TiriTot": float(np.clip((c["HS"].sum() + t["AS"].sum()) / pg if "HS" in df.columns else 12.2, 8.0, 17.5)),
            "TiriP": float(np.clip((c["HST"].sum() + t["AST"].sum()) / pg if "HST" in df.columns else 4.2, 2.5, 6.8)),
            "Corner": float(np.clip((c["HC"].sum() + t["AC"].sum()) / pg if "HC" in df.columns else 4.8, 2.8, 7.5)),
            "Falli": float(np.clip((c["HF"].sum() + t["AF"].sum()) / pg if "HF" in df.columns else 12.2, 8.5, 16.5)),
            "Gialli": float(np.clip((c["HY"].sum() + t["AY"].sum()) / pg if "HY" in df.columns else 2.1, 1.2, 3.4)),
        }

    url_sg = "https://sportsgambler.com" + "/lineups/football/" + slug_lega + "/"
    r_sg = requests.get(url_sg, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
    soup = BeautifulSoup(r_sg.text, "html.parser")

    partite_live = []
    data_corrente = "Prossimo Turno"
    for el in soup.find_all(["h3", "div"]):
        if el.name == "h3" and "date-headline" in (el.get("class") or []):
            data_corrente = el.get_text(strip=True)
        elif el.name == "div" and "table-row-loneups" in (el.get("class") or []):
            teams = el.find_all("span", class_="fxs-team")
            btn = el.find("a", class_="view-lineups")
            ora = el.find("span", class_="fxs-time")
            if len(teams) >= 2 and btn and btn.get("id"):
                ora_it = converti_ora_italia(ora.get_text(strip=True) if ora else "")
                partite_live.append({
                    "data": data_corrente,
                    "ora": ora_it,
                    "stato": btn.get_text(strip=True),
                    "casa": teams[0].get_text(strip=True),
                    "trasf": teams[1].get_text(strip=True),
                    "slug": slug_lega,
                    "lega": nome_lega,
                    "match_id": btn.get("id"),
                })

    return stats, ultime3, partite_live[:30]
@st.cache_data(ttl=3600)
def scarica_mappa_ruoli_ufficiali():
    """Scarica i ruoli ufficiali (P, D, C, A) dei calciatori di Serie A."""
    urls = [
        "https://fantacalcio.it" + "/probabili-formazioni-serie-a",
        "https://fantacalcio.it" + "/quotazioni-fantacalcio",
    ]
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    mappa_ruoli = {}
    for u in urls:
        try:
            resp = requests.get(u, headers=headers, timeout=15)
            if resp.status_code != 200:
                continue
            soup = BeautifulSoup(resp.text, "html.parser")
            for item in soup.find_all(["tr", "li", "div"]):
                testi = [t.strip() for t in item.stripped_strings]
                if not (2 <= len(testi) <= 8):
                    continue
                ruolo_trovato = None
                nome_trovato = None
                for tok in testi:
                    tok_u = tok.upper()
                    if tok_u in ("P", "D", "C", "A") and ruolo_trovato is None:
                        ruolo_trovato = {"P": "POR", "D": "DIF", "C": "CEN", "A": "ATT"}[tok_u]
                    elif len(tok) >= 4 and tok.replace(" ", "").replace("'", "").replace("-", "").isalpha() and nome_trovato is None:
                        if tok.lower() not in ("casa", "trasferta", "panchina", "ballottaggio", "indisponibili", "squalificati"):
                            nome_trovato = tok.lower()
                if ruolo_trovato and nome_trovato:
                    mappa_ruoli[nome_trovato] = ruolo_trovato
                    cognome = nome_trovato.split()[-1]
                    if len(cognome) >= 4 and cognome not in mappa_ruoli:
                        mappa_ruoli[cognome] = ruolo_trovato
        except Exception:
            pass
    return mappa_ruoli

@st.cache_data(ttl=900)
def scarica_ajax_lineup_by_id(slug_lega, match_id, casa_nome="", trasf_nome=""):
    url_sg = "https://sportsgambler.com" + "/lineups/football/" + slug_lega + "/"
    headers = {"User-Agent": "Mozilla/5.0", "X-Requested-With": "XMLHttpRequest", "Referer": url_sg}
    try:
        url_ajax = "https://sportsgambler.com" + "/lineups/lineups-load2.php"
        html_lu = requests.get(url_ajax, params={"id": match_id}, headers=headers, timeout=15).text
        if len(html_lu) < 100:
            return [], [], "", ""
        s_lu = BeautifulSoup(html_lu, "html.parser")
        mods = [m.get_text(strip=True) for m in s_lu.find_all("span", class_="lineups-toggle-formation")]
        mod_c = mods[0] if len(mods) >= 1 else ""
        mod_t = mods[1] if len(mods) >= 2 else ""

        def estrai_11_con_ruoli(div_sq, modulo_str):
            if not div_sq:
                return []
            linee = div_sq.find_all("div", class_="players-line")
            if not linee:
                return []

            ultima_e_portiere = "goalie" in (linee[-1].get("class") or [])
            prima_e_portiere = "goalie" in (linee[0].get("class") or [])
            if ultima_e_portiere and not prima_e_portiere:
                linee = list(reversed(linee))

            tutti_11 = []
            for linea in linee:
                for sp in linea.find_all("span", class_="player-name"):
                    n = sp.get_text(strip=True)
                    if n and n not in tutti_11:
                        tutti_11.append(n)
            tutti_11 = tutti_11[:11]
            if len(tutti_11) < 11:
                return []

            parti = [int(x) for x in modulo_str.split("-") if x.isdigit()] if modulo_str else []
            if len(parti) >= 2 and sum(parti) == 10:
                n_dif = parti[0]
                n_att = parti[-1]
                n_cen = 10 - n_dif - n_att
            else:
                n_dif, n_cen, n_att = 4, 3, 3

            ruoli_esatti = ["POR"] + (["DIF"] * n_dif) + (["CEN"] * n_cen) + (["ATT"] * n_att)

            out = []
            for idx_g, nome in enumerate(tutti_11):
                r_curr = ruoli_esatti[idx_g]
                is_cent = False
                if r_curr == "ATT":
                    pos_a = idx_g - 1 - n_dif - n_cen
                    is_cent = (n_att <= 2) or (0 < pos_a < n_att - 1)
                out.append((nome, r_curr, False, is_cent))
            return out

        return (
            estrai_11_con_ruoli(s_lu.find("div", class_="lineups-home"), mod_c),
            estrai_11_con_ruoli(s_lu.find("div", class_="lineups-away"), mod_t),
            mod_c,
            mod_t,
        )
    except Exception:
        return [], [], "", ""

def ottieni_rosa_e_formazione_garantita(slug_lega, match_id, stat_c, stat_t, casa_nome="", trasf_nome="", ctx=None):
    xi_c_raw, xi_t_raw, mod_c, mod_t = scarica_ajax_lineup_by_id(slug_lega, match_id, casa_nome, trasf_nome)
    ctx = ctx or {}
    mappa_uff = scarica_mappa_ruoli_ufficiali() if slug_lega == "italy-serie-a" else {}

    def costruisci(lista_tuple, stat_sq, stat_avv, is_casa):
        gf_sq = stat_sq["GF_C"] * 1.06 if is_casa else stat_sq["GF_T"] * 0.98
        tt_sq = stat_sq.get("TiriTot", 12.2)
        tp_sq = stat_sq.get("TiriP", 4.2)
        fl_sq = stat_sq.get("Falli", 12.2)
        fl_sub_sq = stat_avv.get("Falli", 12.2)
        gl_sq = stat_sq.get("Gialli", 2.1) * 0.55 + 2.15 * 0.45

        corner_sq = stat_sq.get("Corner", 4.8)
        indice_cp = np.clip((corner_sq / 5.0) * 0.55 + (fl_sub_sq / 12.2) * 0.45, 0.90, 1.25)

        mult_falli_ctx = 1.0
        if ctx.get("is_derby"):
            mult_falli_ctx *= 1.18
        if is_casa and ctx.get("assedio_t"):
            mult_falli_ctx *= 1.15
        elif not is_casa and ctx.get("assedio_c"):
            mult_falli_ctx *= 1.15
        if (is_casa and ctx.get("ultima_spiaggia_c")) or (not is_casa and ctx.get("ultima_spiaggia_t")):
            mult_falli_ctx *= 1.10

        pressione_avv = np.clip((stat_avv["GF_C"] + stat_avv["GF_T"]) / 2.4, 0.98, 1.25)

        out = []
        nomi_puliti = []
        for idx_p, (nome, ruolo_raw, _, is_centrale) in enumerate(lista_tuple):
            if idx_p == 0 or ruolo_raw == "POR":
                continue
            n_low = nome.lower()
            cogn_low = n_low.split()[-1]
            ruolo = mappa_uff.get(n_low) or mappa_uff.get(cogn_low) or ruolo_raw
            if ruolo == "POR":
                continue
            nomi_puliti.append(nome)

            seed = sum(ord(ch) for ch in nome) % 7
            var = 0.90 + (seed * 0.03)

            pg = {"DIF": 0.03, "CEN": 0.09, "ATT": 0.34 if is_centrale else 0.27}[ruolo]
            pt_tot = {"DIF": 0.03, "CEN": 0.12, "ATT": 0.22}[ruolo]
            pt_porta = {"DIF": 0.03, "CEN": 0.12, "ATT": 0.24}[ruolo]

            pf_comm = {"DIF": 0.15, "CEN": 0.17, "ATT": 0.08}[ruolo]
            p_gialli = {"DIF": 0.18, "CEN": 0.17, "ATT": 0.08}[ruolo]

            cp_mult = 1.0
            specialista_cp = ""
            if ruolo == "ATT":
                cp_mult = 1.0 + (indice_cp - 0.90) * 0.45
                specialista_cp = "🎯 Rigori/CP"
            elif ruolo == "CEN" and seed >= 5:
                cp_mult = 1.0 + (indice_cp - 0.90) * 0.30
                specialista_cp = "🎯 Piazzati"
            elif ruolo == "DIF" and seed >= 5:
                cp_mult = 1.0 + (indice_cp - 0.90) * 0.30
                specialista_cp = "✈️ Torre CP"

            gol_90 = round(np.clip(gf_sq * pg * var * cp_mult, 0.0, 0.62), 2)
            tt_90 = round(np.clip(tt_sq * pt_tot * var * cp_mult, 0.0, 3.40), 2)
            tp_90 = round(np.clip(tp_sq * pt_porta * var * cp_mult, 0.0, 1.65), 2)
            fl_90 = round(np.clip(fl_sq * pf_comm * mult_falli_ctx * (1.10 - seed * 0.025), 0.1, 2.85), 2)
            gl_90 = round(np.clip(gl_sq * p_gialli * pressione_avv * mult_falli_ctx * (1.12 - seed * 0.025), 0.02, 0.55), 2)

            mvp_score = round(min(6.0 + (gol_90 * 2.4) + (tp_90 * 0.80) + (0.25 if specialista_cp else 0.0), 8.9), 2)

            out.append({
                "Titolare": nome,
                "Ruolo": ruolo,
                "CP": specialista_cp,
                "MVP_Rating": mvp_score,
                "Gol_90": gol_90,
                "TiriTot_90": tt_90,
                "TP_90": tp_90,
                "Falli_90": fl_90,
                "Gialli_90": gl_90,
            })
        return out, nomi_puliti

    rosa_c, nomi_c = costruisci(xi_c_raw, stat_c, stat_t, True)
    rosa_t, nomi_t = costruisci(xi_t_raw, stat_t, stat_c, False)
    return rosa_c, rosa_t, nomi_c, nomi_t, mod_c, mod_t

def calcola_pronostico(rc, rt, mc, mt):
    lc = ((rc["GF_C"] * 0.65 + rc["GF_U5"] * 0.35) / mc) * ((rt["GS_T"] * 0.65 + rt["GS_U5"] * 0.35) / mc) * mc
    lt = ((rt["GF_T"] * 0.65 + rt["GF_U5"] * 0.35) / mt) * ((rc["GS_C"] * 0.65 + rc["GS_U5"] * 0.35) / mt) * mt

    def mat(a, b):
        m = np.outer([poisson.pmf(i, a) for i in range(7)], [poisson.pmf(j, b) for j in range(7)])
        return m / np.sum(m)

    ft = mat(lc, lt)
    ht = mat(lc * np.clip(rc["G_1T"] / max(rc["GF_C"], 0.5), 0.35, 0.55), lt * np.clip(rt["G_1T"] / max(rt["GF_T"], 0.5), 0.35, 0.55))
    s = np.add.outer(range(7), range(7))
    ris = sorted([(f"{i}-{j}", ft[i, j] * 100) for i in range(6) for j in range(6)], key=lambda x: x[1], reverse=True)
    return {
        "lc": lc, "lt": lt,
        "p1": np.sum(np.tril(ft, -1)) * 100, "px": np.sum(np.diag(ft)) * 100, "p2": np.sum(np.triu(ft, 1)) * 100,
        "gg": np.sum(ft[1:, 1:]) * 100,
        "o15": np.sum(ft[s > 1]) * 100, "o25": np.sum(ft[s > 2]) * 100,
        "o05_1t": np.sum(ht[s > 0]) * 100, "o15_1t": np.sum(ht[s > 1]) * 100,
        "ris": ris[:3],
    }
