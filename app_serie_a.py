import io
import json
import os
import random
import re
from PIL import Image
from motore_top5 import CSS_APP, LEGHE_CONFIG, calcola_pronostico, ottieni_rosa_e_formazione_garantita, scarica_lega_e_calendario
import numpy as np
import pandas as pd
from scipy.stats import poisson
import streamlit as st

st.set_page_config(page_title="OO GRANDEE...PA$$ ALLA CA$$!!!", page_icon="🏆", layout="wide")
st.markdown(CSS_APP, unsafe_allow_html=True)

@st.cache_resource
def carica_lettore_ocr():
    try:
        import easyocr
        return easyocr.Reader(["it", "en"], gpu=False), ""
    except Exception as e:
        return None, str(e)

def estrai_righe_da_screenshot(img_bytes):
    righe_estratte = []
    reader, err_msg = carica_lettore_ocr()
    if reader is None:
        st.warning(f"⚠️ Motore OCR non attivo ({err_msg}).")
        return righe_estratte
    try:
        img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
        w, h = img.size
        img = img.crop((0, int(h * 0.10), w, int(h * 0.93)))
        w, h = img.size
        if w < 1000:
            img = img.resize((w * 2, h * 2), Image.Resampling.LANCZOS)

        risultati = reader.readtext(np.array(img), detail=1)
        if not risultati:
            return righe_estratte

        risultati.sort(key=lambda item: (item[0][0][1], item[0][0][0]))

        righe_visive = []
        for bbox, testo, conf in risultati:
            testo = testo.strip()
            if len(testo) < 2:
                continue
            y_c = (bbox[0][1] + bbox[2][1]) / 2.0
            x_s = bbox[0][0]
            inserito = False
            for rv in righe_visive:
                if abs(rv["y"] - y_c) <= 20:
                    rv["elementi"].append((x_s, testo))
                    inserito = True
                    break
            if not inserito:
                righe_visive.append({"y": y_c, "elementi": [(x_s, testo)]})

        linee = []
        for rv in righe_visive:
            rv["elementi"].sort(key=lambda el: el[0])
            linee.append(" | ".join(el[1] for el in rv["elementi"]))

        mesi_it = ("gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic")
        squadre_buf = []
        partita_corr, giocata_corr, quota_corr = "", "", ""

        for l in linee:
            l_low = l.lower()
            if "vai all" in l_low or any(f"-{m}-" in l_low for m in mesi_it) or re.search(r"\b\d{2}:\d{2}\b", l):
                squadre_buf = []
                continue
            if any(sw in l_low for sw in ["dettaglio prenotazione", "rigioca", "quota totale", "puntata", "vincita", "bonus", "goldbet"]):
                continue

            quota_m = re.search(r"(?:^|\|\s*|\s)([1-9]\d?[.,]\d{2})(?:\s*\||$|\s)", l)
            if quota_m:
                quota_corr = quota_m.group(1).replace(",", ".")
                nome_gioc = l.replace(quota_m.group(1), "").replace("|", " ").strip(" -:|•@")
                if nome_gioc:
                    giocata_corr = nome_gioc
                if len(squadre_buf) >= 2:
                    partita_corr = f"{squadre_buf[-2]} - {squadre_buf[-1]}"
                    squadre_buf = []
                elif len(squadre_buf) == 1:
                    partita_corr = squadre_buf[0]
                    squadre_buf = []
            elif ":" in l and any(k in l_low for k in ["marcatore", "esito", "under", "over", "gol", "tiri", "falli", "ammonito", "cartellino", "1x2", "doppia"]):
                mercato = l.replace("|", " ").strip()
                if quota_corr:
                    righe_estratte.append({"Partita": partita_corr or "Evento", "Giocata / Esito": f"{giocata_corr} ({mercato})" if giocata_corr else mercato, "Quota": quota_corr})
                    giocata_corr, quota_corr = "", ""
            else:
                if quota_corr:
                    righe_estratte.append({"Partita": partita_corr or "Evento", "Giocata / Esito": giocata_corr or "Esito", "Quota": quota_corr})
                    giocata_corr, quota_corr = "", ""
                squadre_buf.append(l.replace("|", " ").strip())

        if quota_corr:
            righe_estratte.append({"Partita": partita_corr or "Evento", "Giocata / Esito": giocata_corr or "Esito", "Quota": quota_corr})
    except Exception as e:
        st.warning(f"⚠️ Errore lettura immagine: {e}")
    return righe_estratte

tab_bacheca, tab_predictor = st.tabs(["📸 Bacheca Schedine", "📊 Live Predictor & Generatori"])

with tab_bacheca:
    st.markdown("### 🏆 Bacheca Giocate & Schedine (Sincronizzata PC ↔ Telefono)")
    base_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bacheca_schedine")
    sezioni_bacheca = [
        ("🎩 LA MANDRAKATA", "mandrakata", "up_mandrakata"),
        ("🌙 SOGNO DI UNA NOTTE DI MEZZ'ESTATE", "sogno", "up_sogno"),
        ("🚀 SUPERMEGACOMBO", "supermegacombo", "up_supermega"),
        ("⚽ GOL e OVER", "gol_over", "up_golover"),
        ("⚰️ IL CIMITERO", "cimitero", "up_cimitero"),
        ("🎲 A SENTIMENTO", "sentimento", "up_sentimento"),
    ]

    for riga_idx in range(0, len(sezioni_bacheca), 3):
        cols_b = st.columns(3)
        for col_box, (titolo_sez, cartella_sez, key_up) in zip(cols_b, sezioni_bacheca[riga_idx:riga_idx + 3]):
            path_sez = os.path.join(base_dir, cartella_sez)
            os.makedirs(path_sez, exist_ok=True)
            json_tab_path = os.path.join(path_sez, "dati_tabella.json")

            with col_box:
                st.markdown(f"#### {titolo_sez}")
                files_up = st.file_uploader(f"Allega screen in {titolo_sez}:", type=["png", "jpg", "jpeg", "webp"], accept_multiple_files=True, key=key_up)
                dati_tab = []
                if os.path.exists(json_tab_path):
                    try:
                        with open(json_tab_path, "r", encoding="utf-8") as jf:
                            dati_tab = json.load(jf)
                    except Exception:
                        dati_tab = []

                if files_up:
                    nuovi = False
                    for f in files_up:
                        full_img = os.path.join(path_sez, f.name)
                        if not os.path.exists(full_img):
                            raw_b = f.getbuffer()
                            with open(full_img, "wb") as out_f:
                                out_f.write(raw_b)
                            righe_ocr = estrai_righe_da_screenshot(raw_b)
                            dati_tab.extend(righe_ocr if righe_ocr else [{"Partita": f.name, "Giocata / Esito": "Modifica qui...", "Quota": "1.00"}])
                            nuovi = True
                    if nuovi:
                        with open(json_tab_path, "w", encoding="utf-8") as jf:
                            json.dump(dati_tab, jf, ensure_ascii=False, indent=2)

                df_init = pd.DataFrame(dati_tab) if dati_tab else pd.DataFrame([{"Partita": "", "Giocata / Esito": "", "Quota": ""}] * 3)
                df_edit = st.data_editor(df_init, num_rows="dynamic", use_container_width=True, hide_index=True, height=180, key=f"ed_{cartella_sez}")
                c_sv, c_cl = st.columns(2)
                with c_sv:
                    if st.button("💾 Salva", key=f"sv_{cartella_sez}", use_container_width=True):
                        pulite = [r for r in df_edit.to_dict(orient="records") if any(str(v).strip() for v in r.values() if v is not None)]
                        with open(json_tab_path, "w", encoding="utf-8") as jf:
                            json.dump(pulite, jf, ensure_ascii=False, indent=2)
                        st.toast("Tabella salvata!")
                with c_cl:
                    if st.button("🗑️ Svuota", key=f"cl_{cartella_sez}", use_container_width=True):
                        for fn in os.listdir(path_sez):
                            os.remove(os.path.join(path_sez, fn))
                        st.rerun()

                salvati_img = [fn for fn in sorted(os.listdir(path_sez)) if not fn.endswith(".json")]
                if salvati_img:
                    with st.expander(f"👁️ Screen ({len(salvati_img)})", expanded=False):
                        for nome_file in salvati_img:
                            st.image(os.path.join(path_sez, nome_file), caption=nome_file, width=240)
with tab_predictor:
    opzioni_lega = ["🗓️ Tutti i Campionati (Per Data)"] + list(LEGHE_CONFIG.keys())
    c_lega, c_data, c_match, c_arb, c_btn = st.columns([1.2, 1.1, 2.3, 1.0, 0.6])

    with c_lega:
        scelta_lega = st.selectbox("🌍 Campionato:", opzioni_lega)

    with c_arb:
        arb = st.select_slider("🟨 Arbitro:", [0.85, 1.0, 1.15, 1.3], value=1.0, format_func=lambda x: {0.85: "Permissivo", 1.0: "Media", 1.15: "Severo", 1.3: "Molto Severo"}[x])

    with c_btn:
        st.write("")
        st.write("")
        if st.button("🔄 Aggiorna", use_container_width=True):
            st.cache_data.clear()
            st.rerun()

    stats_globali, ultime3_globali, partite_tutte = {}, {}, []
    leghe_da_caricare = list(LEGHE_CONFIG.keys()) if scelta_lega.startswith("🗓️") else [scelta_lega]

    for lg in leghe_da_caricare:
        cfg = LEGHE_CONFIG[lg]
        try:
            st_sq, u3_sq, part_lg = scarica_lega_e_calendario(cfg["csv"], cfg["slug"], cfg["nome"])
            stats_globali.update(st_sq)
            ultime3_globali.update(u3_sq)
            partite_tutte.extend(part_lg)
        except Exception:
            pass

    if not partite_tutte:
        st.error("Nessuna partita disponibile al momento. Clicca su Aggiorna.")
        st.stop()

    date_disponibili = ["Tutte le date"] + list(dict.fromkeys([p["data"] for p in partite_tutte]))
    with c_data:
        data_scelta = st.selectbox("📆 Giorno:", date_disponibili)

    partite_filtrate = partite_tutte if data_scelta == "Tutte le date" else [p for p in partite_tutte if p["data"] == data_scelta]

    with c_match:
        et = [f"{p['data']} • {p['ora']} [{p['lega']}]  |  {p['casa']} vs {p['trasf']} ({p['stato']})" for p in partite_filtrate]
        idx = st.selectbox("📅 Partita in Programma:", range(len(et)), format_func=lambda i: et[i])

    m_sel = partite_filtrate[idx]
    casa, trasf, stato = m_sel["casa"], m_sel["trasf"], f"{m_sel['data']} • {m_sel['ora']} • {m_sel['stato']}"
    lega_corrente = m_sel["lega"]

    mappa_nomi = {
        "Internazionale": "Inter", "Inter Milan": "Inter", "AC Milan": "Milan", "AS Roma": "Roma",
        "Atletico Madrid": "Ath Madrid", "Athletic Club": "Ath Bilbao", "Real Betis": "Betis",
        "Bayern München": "Bayern Munich", "Borussia Dortmund": "Dortmund", "Bayer 04 Leverkusen": "Leverkusen",
        "Paris Saint-Germain": "Paris SG", "Olympique de Marseille": "Marseille",
    }
    nc_csv = mappa_nomi.get(casa, casa)
    nt_csv = mappa_nomi.get(trasf, trasf)

    fb = {"GF_C": 1.35, "GS_C": 1.15, "GF_T": 1.10, "GS_T": 1.35, "GF_U5": 1.25, "GS_U5": 1.25, "G_1T": 0.55, "TiriTot": 12.2, "TiriP": 4.2, "Corner": 4.8, "Falli": 12.2, "Gialli": 2.1}
    rc, rt = stats_globali.get(nc_csv, fb), stats_globali.get(nt_csv, fb)
    mc = np.mean([v["GF_C"] for v in stats_globali.values()]) if stats_globali else 1.35
    mt = np.mean([v["GF_T"] for v in stats_globali.values()]) if stats_globali else 1.15
    res = calcola_pronostico(rc, rt, mc, mt)

    st.markdown(f"### 🏟️ {casa.upper()} vs {trasf.upper()} — *{lega_corrente} ({stato})*")
    k1, k2, k3, k4 = st.columns(4)
    k1.markdown(f'<div class="box"><div class="box-t">1X2 Finale</div><div class="box-v">1: {res["p1"]:.0f}% • X: {res["px"]:.0f}% • 2: {res["p2"]:.0f}%</div><div class="box-s">Gol Attesi: {res["lc"]:.2f} - {res["lt"]:.2f}</div></div>', unsafe_allow_html=True)
    k2.markdown(f'<div class="box"><div class="box-t">Gol / NoGol</div><div class="box-v">GG {res["gg"]:.1f}% | NG {100-res["gg"]:.1f}%</div><div class="box-s">Segno Top: {"GOL" if res["gg"]>=50 else "NO GOL"}</div></div>', unsafe_allow_html=True)
    k3.markdown(f'<div class="box"><div class="box-t">Under / Over</div><div class="box-v">O2.5: {res["o25"]:.1f}% | O0.5 1T: {res["o05_1t"]:.1f}%</div><div class="box-s">O1.5 FT: {res["o15"]:.1f}% • O1.5 1T: {res["o15_1t"]:.1f}%</div></div>', unsafe_allow_html=True)
    r = res["ris"]
    k4.markdown(f'<div class="box"><div class="box-t">Risultati Esatti</div><div class="box-v">{r[0][0]} ({r[0][1]:.1f}%)</div><div class="box-s">2°: {r[1][0]} ({r[1][1]:.1f}%) • 3°: {r[2][0]} ({r[2][1]:.1f}%)</div></div>', unsafe_allow_html=True)

    rosa_c_list, rosa_t_list, def_c, def_t, mod_c, mod_t = ottieni_rosa_e_formazione_garantita(m_sel["slug"], m_sel["match_id"], rc, rt)
    nomi_c = [p["Titolare"] for p in rosa_c_list]
    nomi_t = [p["Titolare"] for p in rosa_t_list]

    st.write("")
    with st.expander(f"📋 Probabili Formazioni & Ultimi 3 Risultati — {casa} ({mod_c or 'N/D'}) vs {trasf} ({mod_t or 'N/D'})", expanded=False):
        col_f1, col_f2 = st.columns(2)
        with col_f1:
            u3_c = "  |  ".join(ultime3_globali.get(nc_csv, ["Dati in aggiornamento"]))
            st.markdown(f'<div class="form-card"><b>🏠 {casa} — Ultimi 3 risultati:</b><br><span style="color:#38bdf8;font-size:0.86rem">{u3_c}</span></div>', unsafe_allow_html=True)
            scelti_c = st.multiselect(f"✅ Formazione {casa} ({len(def_c)}):", options=nomi_c, default=def_c)

        with col_f2:
            u3_t = "  |  ".join(ultime3_globali.get(nt_csv, ["Dati in aggiornamento"]))
            st.markdown(f'<div class="form-card"><b>✈️ {trasf} — Ultimi 3 risultati:</b><br><span style="color:#f472b6;font-size:0.86rem">{u3_t}</span></div>', unsafe_allow_html=True)
            scelti_t = st.multiselect(f"✅ Formazione {trasf} ({len(def_t)}):", options=nomi_t, default=def_t)

        tutti_scelti_tmp = scelti_c + scelti_t
        c_boost1, c_boost2 = st.columns(2)
        with c_boost1:
            boost_off = st.multiselect("🔥 Giocatori Chiave / Cambio Modulo / Sostituti Punta (es. Zaniolo):", options=tutti_scelti_tmp, default=[])
        with c_boost2:
            boost_diff = st.multiselect("⚠️ Diffidati / Rischio Squalifica (es. Monterisi):", options=tutti_scelti_tmp, default=[])

    with st.expander("🧠 Approfondimento Tattico, Calci Piazzati & Chiavi del Match", expanded=False):
        st.write(f"• **Potenziale Offensivo:** {casa} segna in media **{rc['GF_C']:.2f}** gol in casa (forma ultime 5: **{rc['GF_U5']:.2f}**), mentre {trasf} subisce **{rt['GS_T']:.2f}** gol in trasferta.")
        st.write(f"• **Calci Piazzati & Corner:** {casa} batte **{rc.get('Corner', 4.8):.1f}** corner a gara contro i **{rt['Falli']:.1f}** falli commessi da {trasf} (e viceversa **{rt.get('Corner', 4.8):.1f}** corner vs **{rc['Falli']:.1f}** falli).")
        st.write(f"• **Ritmo Primo Tempo & Cartellini:** Over 1.5 1T al **{res['o15_1t']:.1f}%** • Media ammonizioni combinata di **{rc['Gialli']+rt['Gialli']:.1f}** a gara.")

    fdc, fdt = np.clip(rt["GS_T"] / mc, 0.75, 1.35), np.clip(rc["GS_C"] / mt, 0.75, 1.35)
    ff, fg = ((rc["Falli"] + rt["Falli"]) / 24.5) * arb, ((rc["Gialli"] + rt["Gialli"]) / 4.2) * arb

    def elabora_lista(rosa_list, nomi_scelti, sq, fd, b_off=None, b_diff=None):
        b_off = b_off or []
        b_diff = b_diff or []
        out = []
        fm = 80 / 90.0
        for p in rosa_list:
         if p["Titolare"] in nomi_scelti and p["Ruolo"] != "POR":

                m_off = 1.35 if p["Titolare"] in b_off else 1.0
                m_diff = 1.45 if p["Titolare"] in b_diff else 1.0
                out.append({
                 "Titolare": p["Titolare"],
                 "Squadra": sq,
                 "Ruolo": p["Ruolo"],
                 "MVP_Rating": p.get("MVP_Rating", 6.5),
                 "Piazzati": p["CP"],

                    "2+Falli_Comm_%": round(min(poisson.sf(1, mu=p["Falli_90"] * fm * ff * (1.15 if p["Titolare"] in b_diff else 1.0)) * 100, 88.0), 1),
                    "2+Falli_Sub_%": 0.0 if p.get("FalliSub_90", 0.0) == 0 else round(min(poisson.sf(1, mu=p["FalliSub_90"] * fm * ff * m_off) * 100, 86.0), 1),
                    "Rischio_Cartellino_%": round(min(poisson.sf(0, mu=p["Gialli_90"] * fm * fg * m_diff) * 100, 78.0), 1),
                    "2+TiriTotali_%": round(min(poisson.sf(1, mu=p["TiriTot_90"] * fm * fd * m_off) * 100, 86.0), 1),
                    "1+TiroPorta_%": round(min(poisson.sf(0, mu=p["TP_90"] * fm * fd * m_off) * 100, 84.0), 1),
                    "Gol_%": round(min(poisson.sf(0, mu=p["Gol_90"] * fm * fd * m_off) * 100, 68.0), 1),
                })
        return out

    ev_c = elabora_lista(rosa_c_list, scelti_c, casa, fdc, boost_off, boost_diff)
    ev_t = elabora_lista(rosa_t_list, scelti_t, trasf, fdt, boost_off, boost_diff)
    ev_all = ev_c + ev_t
    if not ev_all:
        st.warning("⏳ Formazione non ancora pubblicata o partita già terminata. Seleziona un'altra gara dal menu Partita in Programma.")
    else:
        for x in ev_all:
            bonus_forma = (rc["GF_U5"] / max(mc, 0.8)) if x["Squadra"] == casa else (rt["GF_U5"] / max(mt, 0.8))
            bonus_mvp = x.get("MVP_Rating", 6.5) / 6.8
            x["Score_Marcatore"] = x["Gol_%"] * np.clip(bonus_forma, 0.88, 1.25) * np.clip(bonus_mvp, 0.95, 1.18)

        top_marcatori = sorted(ev_all, key=lambda r: r["Score_Marcatore"], reverse=True)[:2]
        usati_tiro = {m["Titolare"] for m in top_marcatori}

        top_tp = sorted([r for r in ev_all if r["Titolare"] not in usati_tiro], key=lambda r: r["1+TiroPorta_%"], reverse=True)[:2]
        usati_tiro.update(t["Titolare"] for t in top_tp)

        top_tt = sorted([r for r in ev_all if r["Titolare"] not in usati_tiro], key=lambda r: r["2+TiriTotali_%"], reverse=True)[:2]

        top_falli = sorted(ev_all, key=lambda r: r["2+Falli_Comm_%"], reverse=True)[:2]
        usati_falli = {f["Titolare"] for f in top_falli}

        top_gialli = sorted([r for r in ev_all if r["Titolare"] not in usati_falli], key=lambda r: r["Rischio_Cartellino_%"], reverse=True)[:2]

        top_subiti = sorted(ev_all, key=lambda r: r["2+Falli_Sub_%"], reverse=True)[:2]

        with st.expander(f"🎯 Eventi Calciatori & Indice Completo (Senza Doppioni) — {casa} vs {trasf}", expanded=True):
            g1, g2, g3, g4, g5 = st.columns(5)
            with g1:
                st.markdown("##### ⚽ Marcatori")
                for idx_m, x in enumerate(top_marcatori):
                    cp_tag = f" • {x['Piazzati']}" if x["Piazzati"] else ""
                    top_badge = " 🔥" if idx_m == 0 else ""
                    st.markdown(f'<div class="p-row"><b>{x["Titolare"]}</b>{top_badge}<br><span style="color:#94a3b8;font-size:0.78rem">{x["Squadra"]}</span><br><span style="color:#38bdf8;font-weight:bold">Gol: {x["Gol_%"]}%</span>{cp_tag}</div>', unsafe_allow_html=True)
            with g2:
                st.markdown("##### 🥅 Tiri Porta")
                for x in top_tp:
                    cp_tag = f" • {x['Piazzati']}" if x["Piazzati"] else ""
                    st.markdown(f'<div class="p-row p-red"><b>{x["Titolare"]}</b> ({x["Ruolo"]})<br><span style="color:#94a3b8;font-size:0.78rem">{x["Squadra"]}</span><br><span style="color:#fb7185;font-weight:bold">1+ TP: {x["1+TiroPorta_%"]}%</span>{cp_tag}</div>', unsafe_allow_html=True)
            with g3:
                st.markdown("##### 👟 Tiri Totali")
                for x in top_tt:
                    cp_tag = f" • {x['Piazzati']}" if x["Piazzati"] else ""
                    st.markdown(f'<div class="p-row p-pur"><b>{x["Titolare"]}</b> ({x["Ruolo"]})<br><span style="color:#94a3b8;font-size:0.78rem">{x["Squadra"]}</span><br><span style="color:#c084fc;font-weight:bold">2+ TT: {x["2+TiriTotali_%"]}%</span>{cp_tag}</div>', unsafe_allow_html=True)
            with g4:
                st.markdown("##### 🛑 2+ Falli")
                for x in top_falli:
                    st.markdown(f'<div class="p-row p-org"><b>{x["Titolare"]}</b> ({x["Ruolo"]})<br><span style="color:#94a3b8;font-size:0.78rem">{x["Squadra"]}</span><br><span style="color:#fb923c;font-weight:bold">2+ Falli: {x["2+Falli_Comm_%"]}%</span></div>', unsafe_allow_html=True)
            with g5:
                st.markdown("##### 🟨 Cartellini")
                for x in top_gialli:
                    st.markdown(f'<div class="p-row p-yel"><b>{x["Titolare"]}</b> ({x["Ruolo"]})<br><span style="color:#94a3b8;font-size:0.78rem">{x["Squadra"]}</span><br><span style="color:#facc15;font-weight:bold">Giallo: {x["Rischio_Cartellino_%"]}%</span></div>', unsafe_allow_html=True)

            st.markdown("##### 📋 Tabella Completa sugli 11 Titolari")
            col_tab_ok = ["Titolare", "Squadra", "Ruolo", "MVP_Rating", "Piazzati", "Gol_%", "1+TiroPorta_%", "2+TiriTotali_%", "2+Falli_Comm_%", "Rischio_Cartellino_%"]
            t1, t2 = st.columns(2)
            with t1:
                st.caption(f"🏠 **Titolari {casa}**")
                df_c_view = pd.DataFrame(sorted(ev_c, key=lambda r: r["Gol_%"], reverse=True))
                st.dataframe(df_c_view[[c for c in col_tab_ok if c in df_c_view.columns]], use_container_width=True, hide_index=True)
            with t2:
                st.caption(f"✈️ **Titolari {trasf}**")
                df_t_view = pd.DataFrame(sorted(ev_t, key=lambda r: r["Gol_%"], reverse=True))
                st.dataframe(df_t_view[[c for c in col_tab_ok if c in df_t_view.columns]], use_container_width=True, hide_index=True)

        with st.expander(f"🚀 Generatore Automatico SUPERCOMBO (5 Esiti) — {casa} vs {trasf}", expanded=True):
            if "sc_combo" not in st.session_state:
                st.session_state["sc_combo"] = {}
            if "sc_match_id" not in st.session_state or st.session_state["sc_match_id"] != m_sel["match_id"]:
                st.session_state["sc_match_id"] = m_sel["match_id"]
                st.session_state["sc_combo"] = {}

            def pesca_candidato(lista_ord, esclusi_nomi, evita_top=False):
                validi = [r for r in lista_ord if r["Titolare"] not in esclusi_nomi]
                if not validi:
                    return None
                if evita_top and len(validi) > 1:
                    return random.choice(validi[:min(4, len(validi))])
                return validi[0]

            c_b1, c_b2 = st.columns(2)
            genera_sc = c_b1.button("⚡ Genera SUPERCOMBO (5 Esiti)", type="primary", use_container_width=True)
            rigenera_sc = c_b2.button("🔄 Rigenera solo i mancanti", key="btn_rig_sc", use_container_width=True)

            mappa_chiavi = [
                ("Marcatore Plus", "Gol_%", "Score_Marcatore"),
                ("Tiri in Porta Plus", "1+TiroPorta_%", "1+TiroPorta_%"),
                ("Tiri Totali Plus", "2+TiriTotali_%", "2+TiriTotali_%"),
                ("Quasi Ammonito Plus #1", "Rischio_Cartellino_%", "Rischio_Cartellino_%"),
                ("Quasi Ammonito Plus #2", "Rischio_Cartellino_%", "Rischio_Cartellino_%"),
            ]

            if genera_sc or rigenera_sc:
                attuale = st.session_state["sc_combo"] if rigenera_sc else {}
                nuova_sc = {}
                if rigenera_sc:
                    for lbl_k, _, _ in mappa_chiavi:
                        if st.session_state.get(f"chk_sc_{lbl_k}", False) and lbl_k in attuale:
                            nuova_sc[lbl_k] = attuale[lbl_k]

                usati = {v["Titolare"] for v in nuova_sc.values() if v}
                for lbl_k, _, sort_k in mappa_chiavi:
                    if lbl_k not in nuova_sc:
                        lista_ord = sorted(ev_all, key=lambda r: r[sort_k], reverse=True)
                        if lbl_k == "Quasi Ammonito Plus #1":
                            lista_sq = [r for r in lista_ord if r["Squadra"] == casa]
                            c = pesca_candidato(lista_sq or lista_ord, usati, rigenera_sc)
                        elif lbl_k == "Quasi Ammonito Plus #2":
                            lista_sq = [r for r in lista_ord if r["Squadra"] == trasf]
                            c = pesca_candidato(lista_sq or lista_ord, usati, rigenera_sc)
                        else:
                            c = pesca_candidato(lista_ord, usati, rigenera_sc)
                        if c:
                            nuova_sc[lbl_k] = c
                            usati.add(c["Titolare"])

                st.session_state["sc_combo"] = nuova_sc

            if st.session_state["sc_combo"]:
                st.caption("Spunta **🔒 Tieni** accanto ai pronostici che ti piacciono e premi **🔄 Rigenera solo i mancanti**:")
                sc_d = st.session_state["sc_combo"]
                for lbl_k, col_p, _ in mappa_chiavi:
                    if lbl_k in sc_d and sc_d[lbl_k]:
                        p_obj = sc_d[lbl_k]
                        titolo_mercato = lbl_k.upper()
                        if lbl_k == "Tiri in Porta Plus":
                            soglia_tp = "2+" if p_obj["Ruolo"] == "ATT" else "1+"
                            titolo_mercato = f"{soglia_tp} TIRI IN PORTA PLUS"
                        elif lbl_k == "Tiri Totali Plus":
                            soglia_tt = "3+" if p_obj["Ruolo"] == "ATT" else "2+"
                            titolo_mercato = f"{soglia_tt} TIRI TOTALI PLUS"

                        col_chk, col_txt = st.columns([0.22, 0.78])
                        with col_chk:
                            st.checkbox("🔒 Tieni", key=f"chk_sc_{lbl_k}")
                        with col_txt:
                            st.markdown(f"**{titolo_mercato}:** {p_obj['Titolare']} ({p_obj['Squadra']} - {p_obj['Ruolo']}) — *Prob. {p_obj[col_p]}%*")
        with st.expander("🎟️ Costruttore & Generatore Multi-Partita (Stesso Giorno & Range Orario)", expanded=True):
            giorno_target = m_sel["data"] if data_scelta == "Tutte le date" else data_scelta
            partite_giorno = [p for p in partite_tutte if p["data"] == giorno_target]
            fasce_orarie = sorted(list({p["ora"] for p in partite_giorno if p["ora"]}))

            if fasce_orarie:
                def ora_in_minuti(o_str):
                    try:
                        h, m = map(int, o_str.split(":"))
                        return h * 60 + m
                    except Exception:
                        return 900

                def minuti_in_ora(tot_m):
                    return f"{tot_m // 60:02d}:{tot_m % 60:02d}"

                min_m = min(ora_in_minuti(o) for o in fasce_orarie)
                max_m = max(ora_in_minuti(o) for o in fasce_orarie)
                start_grid = (min_m // 30) * 30
                end_grid = max(((max_m + 29) // 30) * 30, start_grid + 30)
                griglia_oraria = list(range(start_grid, end_grid + 1, 30))

                def_end = min(start_grid + 90, end_grid)
                range_m = st.select_slider(
                    f"⏰ Seleziona Range Temporale del giorno **{giorno_target}** (scatti da 30 min):",
                    options=griglia_oraria,
                    value=(start_grid, def_end),
                    format_func=minuti_in_ora,
                )

                partite_fascia = [p for p in partite_giorno if p["ora"] and range_m[0] <= ora_in_minuti(p["ora"]) <= range_m[1]]
                lbl_fascia = f"{minuti_in_ora(range_m[0])}-{minuti_in_ora(range_m[1])}"
                st.caption(f"📌 Partite incluse nella fascia **{lbl_fascia}**: **{len(partite_fascia)} gare**")

                pool_marcatori = []
                migliori_per_gara = []
                pool_eventi = []

                for pf in partite_fascia:
                    c_f, t_f = pf["casa"], pf["trasf"]
                    nc_f, nt_f = mappa_nomi.get(c_f, c_f), mappa_nomi.get(t_f, t_f)
                    rc_f, rt_f = stats_globali.get(nc_f, fb), stats_globali.get(nt_f, fb)
                    r_c_l, r_t_l, x_c_l, x_t_l, _, _ = ottieni_rosa_e_formazione_garantita(pf["slug"], pf["match_id"], rc_f, rt_f)
                    if not x_c_l or not x_t_l:
                        continue

                    fdc_f, fdt_f = np.clip(rt_f["GS_T"] / mc, 0.75, 1.35), np.clip(rc_f["GS_C"] / mt, 0.75, 1.35)
                    ev_match = elabora_lista(r_c_l, x_c_l, c_f, fdc_f) + elabora_lista(r_t_l, x_t_l, t_f, fdt_f)
                    for item in ev_match:
                        bf = (rc_f["GF_U5"] / max(mc, 0.8)) if item["Squadra"] == c_f else (rt_f["GF_U5"] / max(mt, 0.8))
                        bonus_mvp_f = item.get("MVP_Rating", 6.5) / 6.8
                        item["Score_M"] = item["Gol_%"] * np.clip(bf, 0.88, 1.25) * np.clip(bonus_mvp_f, 0.95, 1.18)
                        item["Match_Label"] = f"[{pf['lega']}] {c_f} vs {t_f}"

                    top2_m = sorted(ev_match, key=lambda r: r["Score_M"], reverse=True)[:2]
                    if top2_m:
                        migliori_per_gara.append(top2_m[0])
                    usati_m = {m["Titolare"] for m in top2_m}
                    for m in top2_m:
                        pool_marcatori.append(f"⚽ {m['Titolare']} ({m['Squadra']}) — Gol {m['Gol_%']}% | {m['Match_Label']}")

                    top2_tp = sorted([r for r in ev_match if r["Titolare"] not in usati_m], key=lambda r: r["1+TiroPorta_%"], reverse=True)[:2]
                    usati_m.update(tp["Titolare"] for tp in top2_tp)
                    for tp in top2_tp:
                        pool_eventi.append(f"🥅 {tp['Titolare']} ({tp['Squadra']}) — 1+ Tiro Porta {tp['1+TiroPorta_%']}% | {tp['Match_Label']}")

                    top2_tt = sorted([r for r in ev_match if r["Titolare"] not in usati_m], key=lambda r: r["2+TiriTotali_%"], reverse=True)[:2]
                    for tt in top2_tt:
                        pool_eventi.append(f"👟 {tt['Titolare']} ({tt['Squadra']}) — 2+ Tiri Totali {tt['2+TiriTotali_%']}% | {tt['Match_Label']}")

                    top2_fl = sorted(ev_match, key=lambda r: r["2+Falli_Comm_%"], reverse=True)[:2]
                    usati_fl = {fl["Titolare"] for fl in top2_fl}
                    for fl in top2_fl:
                        pool_eventi.append(f"🛑 {fl['Titolare']} ({fl['Squadra']}) — 2+ Falli {fl['2+Falli_Comm_%']}% | {fl['Match_Label']}")

                    top2_gl = sorted([r for r in ev_match if r["Titolare"] not in usati_fl], key=lambda r: r["Rischio_Cartellino_%"], reverse=True)[:2]
                    for gl in top2_gl:
                        pool_eventi.append(f"🟨 {gl['Titolare']} ({gl['Squadra']}) — Cartellino {gl['Rischio_Cartellino_%']}% | {gl['Match_Label']}")

                if "multi_4m" not in st.session_state:
                    st.session_state["multi_4m"] = []

                cm1, cm2 = st.columns(2)
                gen_4m = cm1.button("🔥 Genera 4 MARCATORI Multi-Partita", type="primary", use_container_width=True)
                rig_4m = cm2.button("🔄 Rigenera solo i mancanti (4 Marcatori)", key="btn_rig_4m", use_container_width=True)

                if gen_4m or rig_4m:
                    tenuti = []
                    if rig_4m:
                        for i_old, m_old in enumerate(st.session_state["multi_4m"]):
                            if st.session_state.get(f"chk_4m_{i_old}", False):
                                tenuti.append(m_old)

                    gare_usate = {m["Match_Label"] for m in tenuti}
                    nomi_usati = {m["Titolare"] for m in tenuti}
                    candidati_ord = sorted(migliori_per_gara, key=lambda r: r["Score_M"], reverse=True)
                    if rig_4m:
                        rimasti = [c for c in candidati_ord if c["Match_Label"] not in gare_usate and c["Titolare"] not in nomi_usati]
                        random.shuffle(rimasti)
                        candidati_ord = rimasti

                    for cand in candidati_ord:
                        if len(tenuti) >= 4:
                            break
                        if cand["Match_Label"] not in gare_usate and cand["Titolare"] not in nomi_usati:
                            tenuti.append(cand)
                            gare_usate.add(cand["Match_Label"])
                            nomi_usati.add(cand["Titolare"])

                    st.session_state["multi_4m"] = tenuti

                if st.session_state["multi_4m"]:
                    st.caption("Spunta **🔒 Tieni** accanto ai marcatori graditi e premi **🔄 Rigenera solo i mancanti**:")
                    for idx4, m4 in enumerate(st.session_state["multi_4m"]):
                        c_chk4, c_txt4 = st.columns([0.22, 0.78])
                        with c_chk4:
                            st.checkbox("🔒 Tieni", key=f"chk_4m_{idx4}")
                        with c_txt4:
                            st.markdown(f"⚽ **{m4['Titolare']}** ({m4['Squadra']}) — Gol: **{m4['Gol_%']}%** • *{m4['Match_Label']}*")

                tab_m, tab_e = st.tabs(["⚽ Sezione 1: Multipla Marcatori", "🎯 Sezione 2: Tiri Porta/Totali, 2+ Falli & Cartellini"])

                with tab_m:
                    scelte_m = st.multiselect(
                        f"Seleziona i Marcatori dalle partite delle {lbl_fascia} ({giorno_target}):",
                        options=pool_marcatori,
                    )
                    if scelte_m:
                        st.success(f"✅ **Schedina Marcatori ({len(scelte_m)} selezioni):**")
                        for s in scelte_m:
                            st.write(f"• {s}")

                with tab_e:
                    filtro_cat = st.radio(
                        "Filtra mercato:",
                        ["Tutti", "🥅 1+ Tiro Porta", "👟 2+ Tiri Totali", "🛑 2+ Falli", "🟨 Cartellino"],
                        horizontal=True,
                    )
                    opzioni_filtrate = pool_eventi if filtro_cat == "Tutti" else [e for e in pool_eventi if e.startswith(filtro_cat.split()[0])]
                    scelte_e = st.multiselect(
                        f"Seleziona Eventi dalle partite delle {lbl_fascia} ({giorno_target}):",
                        options=opzioni_filtrate,
                    )
                    if scelte_e:
                        st.success(f"✅ **Schedina Multi-Evento ({len(scelte_e)} selezioni):**")
                        for s in scelte_e:
                            st.write(f"• {s}")
