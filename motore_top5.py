import io
from bs4 import BeautifulSoup
import numpy as np
import pandas as pd
import requests
from scipy.stats import poisson
import streamlit as st

CSS_APP = """
<style>
    .stApp { background-color: #090d16; color: #f8fafc; }
    .hero-clean { text-align: center; padding: 14px 10px 22px 10px; margin-bottom: 10px; }
    .hero-clean h1 { margin: 0; font-size: 3.1rem; font-weight: 900; letter-spacing: 2px; background: linear-gradient(90deg, #38bdf8, #c084fc, #f472b6); -webkit-background-clip: text; -webkit-text-fill-color: transparent; }
    .hero-sub { color: #94a3b8; font-size: 1.08rem; margin-top: 6px; letter-spacing: 0.6px; font-weight: 500; }
    .box { background: #111827; border: 1px solid #1f2937; border-radius: 14px; padding: 15px; text-align: center; }
    .box-t { color: #9ca3af; font-size: 0.76rem; text-transform: uppercase; letter-spacing: 1px; }
    .box-v { color: #ffffff; font-size: 1.25rem; font-weight: 800; margin: 4px 0; }
    .box-s { color: #38bdf8; font-size: 0.84rem; font-weight: 600; }
    .form-card { background: #111827; border: 1px solid #334155; border-radius: 12px; padding: 14px 18px; margin-bottom: 10px; }
    .p-row { background: #111827; border-left: 4px solid #38bdf8; border-radius: 8px; padding: 9px 12px; margin-bottom: 7px; font-size: 0.90rem; }
    .p-red { border-left-color: #f43f5e; }
    .p-pur { border-left-color: #c084fc; }
    .p-yel { border-left-color: #facc15; }
    .p-org { border-left-color: #fb923c; }
    .combo-card { background: #111827; border: 1px solid #38bdf8; border-radius: 14px; padding: 16px; margin-top: 10px; }
</style>
<div class="hero-clean">
    <h1>OO GRANDEE...PA$$ ALLA CA$$!!!</h1>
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
            esito = "🟢 V" if gf > gs else ("🟡 P" if gf == gs else "🔴 S")
            lista_m.append((idx, f"{esito} {gf}-{gs} vs {avv} ({dove})", gf, gs))
        lista_m.sort(key=lambda x: x[0])
        ultime3[sq] = [x[1] for x in lista_m[-3:]]
        u5 = lista_m[-5:]
        stats[sq] = {
            "GF_C": float(np.clip(c["FTHG"].mean() if len(c) else 1.3, 0.7, 2.5)),
            "GS_C": float(np.clip(c["FTAG"].mean() if len(c) else 1.1, 0.6, 2.3)),
            "GF_T": float(np.clip(t["FTAG"].mean() if len(t) else 1.1, 0.6, 2.2)),
            "GS_T": float(np.clip(t["FTHG"].mean() if len(t) else 1.3, 0.7, 2.4)),
            "GF_U5": float(np.clip(np.mean([x[2] for x in u5]), 0.6, 2.6)),
            "GS_U5": float(np.clip(np.mean([x[3] for x in u5]), 0.6, 2.5)),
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
                partite_live.append({
                    "data": data_corrente,
                    "ora": ora.get_text(strip=True) if ora else "",
                    "stato": btn.get_text(strip=True),
                    "casa": teams[0].get_text(strip=True),
                    "trasf": teams[1].get_text(strip=True),
                    "slug": slug_lega,
                    "lega": nome_lega,
                    "match_id": btn.get("id"),
                })

    return stats, ultime3, partite_live[:25]
@st.cache_data(ttl=600)
def scarica_fantacalcio_serie_a():
    """Scarica le probabili formazioni aggiornate della Serie A da Fantacalcio.it."""
    url_fc = "https://fantacalcio.it" + "/probabili-formazioni-serie-a"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    formazioni_fc = {}
    try:
        resp = requests.get(url_fc, headers=headers, timeout=15)
        if resp.status_code != 200:
            return formazioni_fc
        soup = BeautifulSoup(resp.text, "html.parser")

        for match_box in soup.find_all(["div", "section", "article"], class_=lambda c: c and any(k in c.lower() for k in ["match", "lineup", "formation", "probabili"])):
            nomi_sq = match_box.find_all(["span", "div", "a", "h3", "h4"], class_=lambda c: c and "team" in c.lower())
            if len(nomi_sq) < 2:
                continue
            sq_c = nomi_sq[0].get_text(strip=True).lower()
            sq_t = nomi_sq[1].get_text(strip=True).lower()
            if not sq_c or not sq_t or sq_c == sq_t:
                continue

            cols_sq = match_box.find_all(["ul", "div"], class_=lambda c: c and any(k in c.lower() for k in ["home", "away", "team-list", "lineup-list", "players"]))
            if len(cols_sq) >= 2:
                def estrai_fc(blocco_sq):
                    lista_p = []
                    for item in blocco_sq.find_all(["li", "div"], class_=lambda c: c and "player" in c.lower()):
                        nome_el = item.find(["a", "span"], class_=lambda c: c and "name" in c.lower()) or item.find("a")
                        ruolo_el = item.find(["span", "div"], class_=lambda c: c and "role" in c.lower())
                        nome_txt = nome_el.get_text(strip=True) if nome_el else ""
                        ruolo_raw = ruolo_el.get_text(strip=True).upper() if ruolo_el else ""
                        if not nome_txt or len(nome_txt) < 2:
                            continue
                        r_map = {"P": "POR", "D": "DIF", "C": "CEN", "T": "TRQ", "A": "ATT"}.get(ruolo_raw[:1], "CEN")
                        if not any(x[0] == nome_txt for x in lista_p):
                            lista_p.append((nome_txt, r_map))
                        if len(lista_p) == 11:
                            break
                    ris_tuple = []
                    att_list = [x for x in lista_p if x[1] == "ATT"]
                    dif_list = [x for x in lista_p if x[1] == "DIF"]
                    for nome_p, r_p in lista_p:
                        is_est, is_cent = False, False
                        if r_p == "DIF" and dif_list:
                            idx_d = [x[0] for x in dif_list].index(nome_p)
                            is_est = (idx_d == 0 or idx_d == len(dif_list) - 1) and len(dif_list) >= 3
                        elif r_p == "ATT" and att_list:
                            idx_a = [x[0] for x in att_list].index(nome_p)
                            is_est = (idx_a == 0 or idx_a == len(att_list) - 1) and len(att_list) >= 3
                            is_cent = (len(att_list) <= 2) or (0 < idx_a < len(att_list) - 1)
                        ris_tuple.append((nome_p, r_p, is_est, is_cent))
                    return ris_tuple

                xi_c_fc = estrai_fc(cols_sq[0])
                xi_t_fc = estrai_fc(cols_sq[1])
                if len(xi_c_fc) >= 10 and len(xi_t_fc) >= 10:
                    formazioni_fc[(sq_c, sq_t)] = (xi_c_fc, xi_t_fc)
    except Exception:
        pass
    return formazioni_fc

@st.cache_data(ttl=900)
def scarica_ajax_lineup_by_id(slug_lega, match_id, casa_nome="", trasf_nome=""):
    if slug_lega == "italy-serie-a" and casa_nome and trasf_nome:
        fc_data = scarica_fantacalcio_serie_a()
        c_low, t_low = casa_nome.lower()[:5], trasf_nome.lower()[:5]
        for (sq1, sq2), (xi_c_fc, xi_t_fc) in fc_data.items():
            if c_low in sq1 and t_low in sq2:
                return xi_c_fc, xi_t_fc, "Fantacalcio.it", "Fantacalcio.it"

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

        def estrai_11_con_ruoli(div_sq):
            if not div_sq:
                return []
            linee = div_sq.find_all("div", class_="players-line")
            if "reverse" in (div_sq.get("class") or []):
                linee = list(reversed(linee))

            out = []
            tot_linee = len(linee)
            for idx_l, linea in enumerate(linee):
                if "goalie" in (linea.get("class") or []) or idx_l == 0:
                    ruolo_l = "POR"
                elif idx_l == 1:
                    ruolo_l = "DIF"
                elif idx_l == tot_linee - 1:
                    ruolo_l = "ATT"
                else:
                    ruolo_l = "TRQ" if (tot_linee >= 4 and idx_l == tot_linee - 2) else "CEN"

                giocatori_linea = [sp.get_text(strip=True) for sp in linea.find_all("span", class_="player-name") if sp.get_text(strip=True)]
                n_linea = len(giocatori_linea)
                for idx_g, nome in enumerate(giocatori_linea):
                    if not any(x[0] == nome for x in out):
                        is_esterno = (idx_g == 0 or idx_g == n_linea - 1) and n_linea >= 3
                        is_centrale = (n_linea <= 2) or (0 < idx_g < n_linea - 1)
                        out.append((nome, ruolo_l, is_esterno, is_centrale))
            return out[:11]

        return estrai_11_con_ruoli(s_lu.find("div", class_="lineups-home")), estrai_11_con_ruoli(s_lu.find("div", class_="lineups-away")), mod_c, mod_t
    except Exception:
        return [], [], "", ""

def ottieni_rosa_e_formazione_garantita(slug_lega, match_id, stat_c, stat_t, casa_nome="", trasf_nome=""):
    xi_c_raw, xi_t_raw, mod_c, mod_t = scarica_ajax_lineup_by_id(slug_lega, match_id, casa_nome, trasf_nome)

    def costruisci(lista_tuple, stat_sq, stat_avv, is_casa):
        gf_sq = stat_sq["GF_C"] * 1.06 if is_casa else stat_sq["GF_T"] * 0.98
        tt_sq = stat_sq.get("TiriTot", 12.2)
        tp_sq = stat_sq.get("TiriP", 4.2)
        fl_sq = stat_sq.get("Falli", 12.2)
        fl_sub_sq = stat_avv.get("Falli", 12.2)
        gl_sq = stat_sq.get("Gialli", 2.1) * 0.55 + 2.15 * 0.45

        corner_sq = stat_sq.get("Corner", 4.8)
        indice_cp = np.clip((corner_sq / 5.0) * 0.55 + (fl_sub_sq / 12.2) * 0.45, 0.90, 1.25)
        pressione_avv = np.clip((stat_avv["GF_C"] + stat_avv["GF_T"]) / 2.4, 0.98, 1.25)

        out = []
        nomi_puliti = []
        for nome, ruolo_raw, is_esterno, is_centrale in lista_tuple:
            if ruolo_raw == "POR":
                continue
            nomi_puliti.append(nome)
            ruolo = "CEN" if ruolo_raw == "TRQ" else ruolo_raw
            is_trq = (ruolo_raw == "TRQ")
            is_dif_centrale = (ruolo == "DIF" and not is_esterno)

            seed = sum(ord(ch) for ch in nome) % 7
            var = 0.90 + (seed * 0.03)

            pg = {"DIF": 0.04, "CEN": 0.16 if is_trq else 0.08, "ATT": 0.35 if is_centrale else 0.25}[ruolo]
            pt_tot = {"DIF": 0.04, "CEN": 0.17 if is_trq else 0.09, "ATT": 0.22}[ruolo]
            pt_porta = {"DIF": 0.04, "CEN": 0.18 if is_trq else 0.09, "ATT": 0.24}[ruolo]

            pf_comm = {"DIF": 0.15 if is_dif_centrale else 0.12, "CEN": 0.17 if not is_trq else 0.10, "ATT": 0.09}[ruolo]
            p_gialli = {"DIF": 0.19 if is_dif_centrale else 0.14, "CEN": 0.17 if not is_trq else 0.11, "ATT": 0.08}[ruolo]

            cp_mult = 1.0
            specialista_cp = ""
            if ruolo == "ATT":
                cp_mult = 1.0 + (indice_cp - 0.90) * 0.45
                specialista_cp = "🎯 Rigori/CP"
            elif is_trq:
                cp_mult = 1.0 + (indice_cp - 0.90) * 0.35
                specialista_cp = "🎯 Piazzati"
            elif is_dif_centrale:
                cp_mult = 1.0 + (indice_cp - 0.90) * 0.35
                specialista_cp = "✈️ Torre CP"

            gol_90 = round(np.clip(gf_sq * pg * var * cp_mult, 0.0, 0.62), 2)
            tt_90 = round(np.clip(tt_sq * pt_tot * var * cp_mult, 0.0, 3.30), 2)
            tp_90 = round(np.clip(tp_sq * pt_porta * var * cp_mult, 0.0, 1.55), 2)
            fl_90 = round(np.clip(fl_sq * pf_comm * (1.10 - seed * 0.025), 0.1, 2.65), 2)
            gl_90 = round(np.clip(gl_sq * p_gialli * pressione_avv * (1.12 - seed * 0.025), 0.02, 0.52), 2)

            mvp_score = round(min(6.0 + (gol_90 * 2.4) + (tp_90 * 0.75) + (0.25 if specialista_cp else 0.0), 8.9), 2)

            out.append({
                "Titolare": nome,
                "Ruolo": "TRQ" if is_trq else ruolo,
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
