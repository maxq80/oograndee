import os
import random
from motore_top5 import CSS_APP, LEGHE_CONFIG, calcola_pronostico, ottieni_rosa_e_formazione_garantita, rileva_contesto_partita, scarica_lega_e_calendario
import numpy as np
import pandas as pd
from scipy.stats import poisson
import streamlit as st

st.set_page_config(page_title="OO GRANDEE", page_icon="🏆", layout="wide")
st.markdown(CSS_APP, unsafe_allow_html=True)

tab_predictor, tab_generatori = st.tabs(["📊 Live Predictor", "🎟️ Generatori e Schedine"])

with tab_predictor:
    c_data, c_lega, c_match, c_arb, c_btn = st.columns([1.1, 1.2, 2.3, 1.0, 0.6])

    with c_lega:
        opzioni_lega = ["🗓️ Tutti i Campionati"] + list(LEGHE_CONFIG.keys())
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

    date_disponibili = list(dict.fromkeys([p["data"] for p in partite_tutte])) + ["Tutte le date"]
    with c_data:
        data_scelta = st.selectbox("📆 1. Giorno:", date_disponibili)

    partite_filtrate = partite_tutte if data_scelta == "Tutte le date" else [p for p in partite_tutte if p["data"] == data_scelta]
    if not partite_filtrate:
        partite_filtrate = partite_tutte

    with c_match:
        et = [f"{p['ora']} • [{p['lega']}] {p['casa']} vs {p['trasf']} ({p['stato']})" for p in partite_filtrate]
        idx = st.selectbox("📅 2. Partita in Programma (Ora Italiana):", range(len(et)), format_func=lambda i: et[i])

    m_sel = partite_filtrate[idx]
    casa, trasf = m_sel["casa"], m_sel["trasf"]
    stato = f"{m_sel['data']} • {m_sel['ora']} • {m_sel['stato']}"
    lega_corrente = m_sel["lega"]

    mappa_nomi = {
        "Internazionale": "Inter", "Inter Milan": "Inter", "AC Milan": "Milan", "AS Roma": "Roma",
        "Atletico Madrid": "Ath Madrid", "Athletic Club": "Ath Bilbao", "Real Betis": "Betis",
        "Bayern München": "Bayern Munich", "Borussia Dortmund": "Dortmund", "Bayer 04 Leverkusen": "Leverkusen",
        "Paris Saint-Germain": "Paris SG", "Olympique de Marseille": "Marseille",
    }
    nc_csv = mappa_nomi.get(casa, casa)
    nt_csv = mappa_nomi.get(trasf, trasf)

    fb = {"GF_C": 1.35, "GS_C": 1.15, "GF_T": 1.10, "GS_T": 1.35, "GF_U5": 1.25, "GS_U5": 1.25, "PT_U5": 7, "G_1T": 0.55, "TiriTot": 12.2, "TiriP": 4.2, "Corner": 4.8, "Falli": 12.2, "Gialli": 2.1}
    rc, rt = stats_globali.get(nc_csv, fb), stats_globali.get(nt_csv, fb)
    mc = np.mean([v["GF_C"] for v in stats_globali.values()]) if stats_globali else 1.35
    mt = np.mean([v["GF_T"] for v in stats_globali.values()]) if stats_globali else 1.15

    res = calcola_pronostico(rc, rt, mc, mt)
    ctx_match = rileva_contesto_partita(casa, trasf, rc, rt)

    st.markdown(f"### 🏟️ {casa.upper()} vs {trasf.upper()} — *{lega_corrente} ({stato})*")
    if ctx_match["tags"]:
        badges_html = "".join([f'<span class="badge-ctx">{tg}</span>' for tg in ctx_match["tags"]])
        st.markdown(badges_html, unsafe_allow_html=True)

    k1, k2, k3, k4 = st.columns(4)
    k1.markdown(f'<div class="box"><div class="box-t">1X2 Finale</div><div class="box-v">1: {res["p1"]:.0f}% • X: {res["px"]:.0f}% • 2: {res["p2"]:.0f}%</div><div class="box-s">Gol Attesi: {res["lc"]:.2f} - {res["lt"]:.2f}</div></div>', unsafe_allow_html=True)
    k2.markdown(f'<div class="box"><div class="box-t">Gol / NoGol</div><div class="box-v">GG {res["gg"]:.1f}% | NG {100-res["gg"]:.1f}%</div><div class="box-s">Segno Top: {"GOL" if res["gg"]>=50 else "NO GOL"}</div></div>', unsafe_allow_html=True)
    k3.markdown(f'<div class="box"><div class="box-t">Under / Over</div><div class="box-v">O2.5: {res["o25"]:.1f}% | O0.5 1T: {res["o05_1t"]:.1f}%</div><div class="box-s">O1.5 FT: {res["o15"]:.1f}% • O1.5 1T: {res["o15_1t"]:.1f}%</div></div>', unsafe_allow_html=True)
    r = res["ris"]
    k4.markdown(f'<div class="box"><div class="box-t">Risultati Esatti</div><div class="box-v">{r[0][0]} ({r[0][1]:.1f}%)</div><div class="box-s">2°: {r[1][0]} ({r[1][1]:.1f}%) • 3°: {r[2][0]} ({r[2][1]:.1f}%)</div></div>', unsafe_allow_html=True)

    rosa_c_list, rosa_t_list, def_c, def_t, mod_c, mod_t = ottieni_rosa_e_formazione_garantita(m_sel["slug"], m_sel["match_id"], rc, rt, casa, trasf, ctx_match)
    nomi_c = [p["Titolare"] for p in rosa_c_list]
    nomi_t = [p["Titolare"] for p in rosa_t_list]

    st.write("")
    with st.expander(f"📋 Probabili Formazioni & Ultimi 3 Risultati — {casa} ({mod_c or 'N/D'}) vs {trasf} ({mod_t or 'N/D'})", expanded=False):
        col_f1, col_f2 = st.columns(2)
        with col_f1:
            u3_c = "  |  ".join(ultime3_globali.get(nc_csv, ["Dati in aggiornamento"]))
            st.markdown(f'<div class="form-card"><b>🏠 {casa} — Ultimi 3 risultati:</b><br><span style="color:#38bdf8;font-size:0.86rem">{u3_c}</span></div>', unsafe_allow_html=True)
            scelti_c = st.multiselect(f"✅ Titolari {casa} ({len(def_c)}):", options=nomi_c, default=def_c)

        with col_f2:
            u3_t = "  |  ".join(ultime3_globali.get(nt_csv, ["Dati in aggiornamento"]))
            st.markdown(f'<div class="form-card"><b>✈️ {trasf} — Ultimi 3 risultati:</b><br><span style="color:#f472b6;font-size:0.86rem">{u3_t}</span></div>', unsafe_allow_html=True)
            scelti_t = st.multiselect(f"✅ Titolari {trasf} ({len(def_t)}):", options=nomi_t, default=def_t)

        tutti_scelti_tmp = scelti_c + scelti_t
        c_boost1, c_boost2 = st.columns(2)
        with c_boost1:
            boost_off = st.multiselect("🔥 Giocatori Chiave / Cambio Modulo / Sostituti Punta:", options=tutti_scelti_tmp, default=[])
        with c_boost2:
            boost_diff = st.multiselect("⚠️ Diffidati / Rischio Squalifica:", options=tutti_scelti_tmp, default=[])
    with st.expander("🧠 Criteri Tattici, Pressione Falli & Analisi Approfondita del Match", expanded=False):
        st.write(f"• **Squilibrio Attacco/Difesa & Ultima Spiaggia:** {casa} segna **{rc['GF_C']:.2f}** gol in casa (forma U5: **{rc['GF_U5']:.2f}**, punti U5: **{rc['PT_U5']}/15**); {trasf} segna **{rt['GF_T']:.2f}** gol fuori (forma U5: **{rt['GF_U5']:.2f}**, punti U5: **{rt['PT_U5']}/15**).")
        st.write("• **Criteri Falli (2+):** Oltre alla media falli/90m del giocatore, il modello aumenta il rischio per difensori centrali e mediani quando affrontano un attacco nettamente superiore (assedio), nei derby/partite sentite, e contro esterni veloci/trequartisti che puntano l'uomo.")
        st.write(f"• **Calci Piazzati & Ritmo:** {casa} batte **{rc.get('Corner', 4.8):.1f}** corner/gara vs **{rt.get('Corner', 4.8):.1f}** di {trasf} • Over 1.5 1T al **{res['o15_1t']:.1f}%** • Media cartellini: **{rc['Gialli']+rt['Gialli']:.1f}**/gara.")

    fdc, fdt = np.clip(rt["GS_T"] / mc, 0.75, 1.35), np.clip(rc["GS_C"] / mt, 0.75, 1.35)
    ff, fg = ((rc["Falli"] + rt["Falli"]) / 24.5) * arb, ((rc["Gialli"] + rt["Gialli"]) / 4.2) * arb

    def elabora_lista(rosa_list, nomi_scelti, sq, fd, b_off=None, b_diff=None):
        b_off = b_off or []
        b_diff = b_diff or []
        out = []
        fm = 82 / 90.0
        for p in rosa_list:
            if p["Titolare"] in nomi_scelti and p["Ruolo"] != "POR":
                m_off = 1.32 if p["Titolare"] in b_off else 1.0
                m_diff = 1.40 if p["Titolare"] in b_diff else 1.0
                out.append({
                    "Titolare": p["Titolare"],
                    "Squadra": sq,
                    "Ruolo": p["Ruolo"],
                    "Piazzati": p["CP"],
                    "MVP_Rating": p.get("MVP_Rating", 6.5),
                    "Falli_90": p["Falli_90"],
                    "2+Falli_Comm_%": round(min(poisson.sf(1, mu=p["Falli_90"] * fm * ff * (1.15 if p["Titolare"] in b_diff else 1.0)) * 100, 88.0), 1),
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
        st.warning("⏳ Formazione non ancora pubblicata o partita già terminata. Seleziona un'altra gara dal menu Partita.")
    else:
        for x in ev_all:
            bonus_forma = (rc["GF_U5"] / max(mc, 0.8)) if x["Squadra"] == casa else (rt["GF_U5"] / max(mt, 0.8))
            bonus_mvp = x.get("MVP_Rating", 6.5) / 6.8
            x["Score_Marcatore"] = x["Gol_%"] * np.clip(bonus_forma, 0.88, 1.25) * np.clip(bonus_mvp, 0.95, 1.18)

        # 1. Top 2 Marcatori (mai difensori centrali)
        cand_marc = [r for r in ev_all if r["Ruolo"] != "DIF"] or ev_all
        top_marcatori = sorted(cand_marc, key=lambda r: r["Score_Marcatore"], reverse=True)[:2]
        usati_tiro = {m["Titolare"] for m in top_marcatori}

        # 2. Top 2 Tiri in Porta (esclusi Marcatori)
        top_tp = sorted([r for r in ev_all if r["Titolare"] not in usati_tiro and r["Ruolo"] != "DIF"], key=lambda r: r["1+TiroPorta_%"], reverse=True)[:2]
        usati_tiro.update(t["Titolare"] for t in top_tp)

        # 3. Top 2 Tiri Totali (SOLO Centrocampisti, Ali e Trequartisti — NO Attaccanti né Difensori)
        cand_tt_non_att = [r for r in ev_all if r["Titolare"] not in usati_tiro and r["Ruolo"] in ("CEN", "ALA", "TRQ")]
        top_tt = sorted(cand_tt_non_att, key=lambda r: r["2+TiriTotali_%"], reverse=True)[:2]

        # 4. Top 2 Quasi Ammoniti (2+ Falli Commessi)
        top_falli = sorted(ev_all, key=lambda r: r["2+Falli_Comm_%"], reverse=True)[:2]
        usati_falli = {f["Titolare"] for f in top_falli}

        # 5. Top 2 Cartellini
        top_gialli = sorted([r for r in ev_all if r["Titolare"] not in usati_falli], key=lambda r: r["Rischio_Cartellino_%"], reverse=True)[:2]

        with st.expander(f"🎯 Eventi Calciatori & Indice Completo — {casa} vs {trasf}", expanded=True):
            g1, g2, g3, g4, g5 = st.columns(5)
            with g1:
                st.markdown("##### ⚽ Marcatori")
                for idx_m, x in enumerate(top_marcatori):
                    cp_tag = f" • {x['Piazzati']}" if x["Piazzati"] else ""
                    top_badge = " 🔥" if idx_m == 0 else ""
                    st.markdown(f'<div class="p-row"><b>{x["Titolare"]}</b> ({x["Ruolo"]}){top_badge}<br><span style="color:#94a3b8;font-size:0.78rem">{x["Squadra"]}</span><br><span style="color:#38bdf8;font-weight:bold">Gol: {x["Gol_%"]}%</span>{cp_tag}</div>', unsafe_allow_html=True)
            with g2:
                st.markdown("##### 🥅 Tiri Porta")
                for x in top_tp:
                    soglia_tp = "2.5+" if x["Ruolo"] == "ATT" else "1.5+"
                    st.markdown(f'<div class="p-row p-red"><b>{x["Titolare"]}</b> ({x["Ruolo"]})<br><span style="color:#94a3b8;font-size:0.78rem">{x["Squadra"]}</span><br><span style="color:#fb7185;font-weight:bold">TP Over {soglia_tp}: {x["1+TiroPorta_%"]}%</span></div>', unsafe_allow_html=True)
            with g3:
                st.markdown("##### 👟 Tiri Totali (No ATT)")
                for x in top_tt:
                    st.markdown(f'<div class="p-row p-pur"><b>{x["Titolare"]}</b> ({x["Ruolo"]})<br><span style="color:#94a3b8;font-size:0.78rem">{x["Squadra"]}</span><br><span style="color:#c084fc;font-weight:bold">2+ T.Tot: {x["2+TiriTotali_%"]}%</span></div>', unsafe_allow_html=True)
            with g4:
                st.markdown("##### 🛑 Quasi Ammoniti (2+ Falli)")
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

with tab_generatori:
    st.markdown("## 🎟️ Generatori Automatici & Schedine")

    # 3 Sezioni Upload Pulite in alto (solo immagini cliccabili, senza tabelle né OCR)
    st.markdown("### 📸 Archivio Schedine")
    base_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bacheca_schedine")
    sezioni_upload = [
        ("🎩 Schedine Pronte #1", "slot_1", "up_s1"),
        ("🌙 Schedine Pronte #2", "slot_2", "up_s2"),
        ("🚀 Schedine Pronte #3", "slot_3", "up_s3"),
    ]
    cols_up = st.columns(3)
    for col_u, (tit_u, dir_u, key_u) in zip(cols_up, sezioni_upload):
        path_u = os.path.join(base_dir, dir_u)
        os.makedirs(path_u, exist_ok=True)
        with col_u:
            with st.expander(tit_u, expanded=False):
                f_ups = st.file_uploader("Carica foto:", type=["png", "jpg", "jpeg", "webp"], accept_multiple_files=True, key=key_u)
                if f_ups:
                    for fu in f_ups:
                        with open(os.path.join(path_u, fu.name), "wb") as out_f:
                            out_f.write(fu.getbuffer())
                imgs_salvate = sorted(os.listdir(path_u))
                for im_name in imgs_salvate:
                    full_im = os.path.join(path_u, im_name)
                    st.image(full_im, caption=im_name, width=240)
                    if st.button("🗑️ Elimina", key=f"del_{dir_u}_{im_name}"):
                        os.remove(full_im)
                        st.rerun()

    st.markdown("---")
    st.markdown(f"### 🎯 Generatori Partita Singola — **{casa} vs {trasf}**")

    if ev_all:
        def formatta_soglia_tiri(p_obj, tipo_mercato):
            ruolo_p = p_obj["Ruolo"]
            sq_p = p_obj["Squadra"]
            is_fav = (sq_p == casa and res["p1"] >= 52) or (sq_p == trasf and res["p2"] >= 52)
            if tipo_mercato == "TP":
                if ruolo_p == "ATT":
                    soglia = "Over 3.5" if is_fav else "Over 2.5"
                else:
                    soglia = "Over 1.5"
                return f"Tiri in Porta {soglia}"
            else:
                return "Tiri Totali Over 1.5 / 2.5"

        # 1° GENERATORE SINGOLA PARTITA: SUPERMEGACOMBO DA 5 ESITI
        with st.expander(f"1° 🚀 SUPERMEGACOMBO DA 5 ESITI — {casa} vs {trasf}", expanded=True):
            if "smc5_data" not in st.session_state or st.session_state.get("smc5_id") != m_sel["match_id"]:
                st.session_state["smc5_id"] = m_sel["match_id"]
                st.session_state["smc5_data"] = {}

            c_g1, c_r1 = st.columns(2)
            btn_gen_smc = c_g1.button("⚡ Genera SUPERMEGACOMBO (5 Esiti)", type="primary", use_container_width=True)
            btn_rig_smc = c_r1.button("🔄 Rigenera solo i mancanti", key="rig_smc5", use_container_width=True)

            slots_smc = [
                ("Marcatore Plus", "Gol_%", "Score_Marcatore"),
                ("Quasi Ammonito Plus #1", "2+Falli_Comm_%", "2+Falli_Comm_%"),
                ("Quasi Ammonito Plus #2", "2+Falli_Comm_%", "2+Falli_Comm_%"),
                ("Quasi Ammonito Plus #3", "2+Falli_Comm_%", "2+Falli_Comm_%"),
                ("Tiri Plus (Porta)", "1+TiroPorta_%", "1+TiroPorta_%"),
            ]

            if btn_gen_smc or btn_rig_smc:
                old_d = st.session_state["smc5_data"] if btn_rig_smc else {}
                new_d = {}
                if btn_rig_smc:
                    for sk, _, _ in slots_smc:
                        if sk in old_d and st.session_state.get(f"lock_smc_{sk}_{old_d[sk]['Titolare']}", False):
                            new_d[sk] = old_d[sk]

                usati_n = {v["Titolare"] for v in new_d.values()}
                for sk, _, sort_col in slots_smc:
                    if sk not in new_d:
                        if sk == "Marcatore Plus":
                            pool_c = [r for r in sorted(ev_all, key=lambda x: x[sort_col], reverse=True) if r["Ruolo"] != "DIF" and r["Titolare"] not in usati_n]
                        elif "Quasi Ammonito" in sk:
                            pool_c = [r for r in sorted(ev_all, key=lambda x: x[sort_col], reverse=True) if r["Titolare"] not in usati_n]
                        else:
                            pool_c = [r for r in sorted(ev_all, key=lambda x: x["1+TiroPorta_%"], reverse=True) if r["Ruolo"] != "DIF" and r["Titolare"] not in usati_n]

                        if pool_c:
                            scelto = random.choice(pool_c[:min(3, len(pool_c))]) if btn_rig_smc else pool_c[0]
                            new_d[sk] = scelto
                            usati_n.add(scelto["Titolare"])
                st.session_state["smc5_data"] = new_d

            if st.session_state["smc5_data"]:
                st.caption("Spunta **🔒 Tieni** sui pronostici che vuoi bloccare prima di premere **🔄 Rigenera solo i mancanti**:")
                for sk, p_col, _ in slots_smc:
                    if sk in st.session_state["smc5_data"]:
                        po = st.session_state["smc5_data"][sk]
                        lbl_show = formatta_soglia_tiri(po, "TP").upper() if "Tiri Plus" in sk else sk.upper()
                        ck1, ck2 = st.columns([0.22, 0.78])
                        with ck1:
                            st.checkbox("🔒 Tieni", key=f"lock_smc_{sk}_{po['Titolare']}")
                        with ck2:
                            st.markdown(f"**{lbl_show}:** {po['Titolare']} ({po['Squadra']} - {po['Ruolo']}) — *Prob. {po[p_col]}%*")

        # 2° GENERATORE SINGOLA PARTITA: QUASI AMMONITI PLUS + TIRI TOTALI
        with st.expander(f"2° ⚡ QUASI AMMONITI PLUS + TIRI TOTALI — {casa} vs {trasf}", expanded=True):
            if "qat_data" not in st.session_state or st.session_state.get("qat_id") != m_sel["match_id"]:
                st.session_state["qat_id"] = m_sel["match_id"]
                st.session_state["qat_data"] = {}

            c_g2, c_r2 = st.columns(2)
            btn_gen_qat = c_g2.button("⚡ Genera QUASI AMMONITI + TIRI TOTALI", type="primary", use_container_width=True)
            btn_rig_qat = c_r2.button("🔄 Rigenera solo i mancanti", key="rig_qat", use_container_width=True)

            slots_qat = [
                ("Quasi Ammonito Plus #1", "2+Falli_Comm_%"),
                ("Quasi Ammonito Plus #2", "2+Falli_Comm_%"),
                ("Quasi Ammonito Plus #3", "2+Falli_Comm_%"),
                ("Tiri Totali Plus (No ATT)", "2+TiriTotali_%"),
            ]

            if btn_gen_qat or btn_rig_qat:
                old_q = st.session_state["qat_data"] if btn_rig_qat else {}
                new_q = {}
                if btn_rig_qat:
                    for sk, _ in slots_qat:
                        if sk in old_q and st.session_state.get(f"lock_qat_{sk}_{old_q[sk]['Titolare']}", False):
                            new_q[sk] = old_q[sk]

                # Evita di creare una copia identica alla Supermegacombo pur tenendo candidati forti
                gia_in_smc = [v["Titolare"] for k, v in st.session_state.get("smc5_data", {}).items() if "Quasi Ammonito" in k]
                usati_q = {v["Titolare"] for v in new_q.values()}

                for idx_s, (sk, sort_col) in enumerate(slots_qat):
                    if sk not in new_q:
                        if "Quasi Ammonito" in sk:
                            pool_q = [r for r in sorted(ev_all, key=lambda x: x[sort_col], reverse=True) if r["Titolare"] not in usati_q]
                            # Sul 3° slot varia rispetto alla Supermegacombo per non avere 3 nomi identici
                            if idx_s == 2 and len(pool_q) > 1:
                                alt_q = [r for r in pool_q if r["Titolare"] not in gia_in_smc]
                                if alt_q:
                                    pool_q = alt_q
                        else:
                            # Tiri Totali: SOLO Centrocampisti, Ali e Trequartisti (esclusi ATT e DIF)
                            pool_q = [r for r in sorted(ev_all, key=lambda x: x["2+TiriTotali_%"], reverse=True) if r["Ruolo"] in ("CEN", "ALA", "TRQ") and r["Titolare"] not in usati_q]

                        if pool_q:
                            scelto = random.choice(pool_q[:min(3, len(pool_q))]) if btn_rig_qat else pool_q[0]
                            new_q[sk] = scelto
                            usati_q.add(scelto["Titolare"])
                st.session_state["qat_data"] = new_q

            if st.session_state["qat_data"]:
                st.caption("Spunta **🔒 Tieni** sui pronostici che vuoi bloccare prima di premere **🔄 Rigenera solo i mancanti**:")
                for sk, p_col in slots_qat:
                    if sk in st.session_state["qat_data"]:
                        po = st.session_state["qat_data"][sk]
                        lbl_show = formatta_soglia_tiri(po, "TT").upper() if "Tiri Totali" in sk else sk.upper()
                        ck1, ck2 = st.columns([0.22, 0.78])
                        with ck1:
                            st.checkbox("🔒 Tieni", key=f"lock_qat_{sk}_{po['Titolare']}")
                        with ck2:
                            st.markdown(f"**{lbl_show}:** {po['Titolare']} ({po['Squadra']} - {po['Ruolo']}) — *Prob. {po[p_col]}%*")
    st.markdown("---")
    st.markdown("### 🌍 Generatori Multi-Partita per Giorno & Fascia Oraria")

    giorno_multi = st.selectbox("📆 Seleziona Giorno per le Multiple:", date_disponibili, index=0, key="day_multi")
    partite_g = partite_tutte if giorno_multi == "Tutte le date" else [p for p in partite_tutte if p["data"] == giorno_multi]
    fasce_g = sorted(list({p["ora"] for p in partite_g if p["ora"]}))

    if fasce_g:
        def ora_in_min(o_str):
            try:
                h, m = map(int, o_str.split(":"))
                return h * 60 + m
            except Exception:
                return 900

        def min_in_ora(tot_m):
            return f"{tot_m // 60:02d}:{tot_m % 60:02d}"

        min_m = min(ora_in_min(o) for o in fasce_g)
        max_m = max(ora_in_min(o) for o in fasce_g)
        start_g = (min_m // 30) * 30
        end_g = max(((max_m + 29) // 30) * 30, start_g + 30)
        griglia_o = list(range(start_g, end_g + 1, 30))
        def_e = min(start_g + 120, end_g)

        range_o = st.select_slider(
            f"⏰ Fascia Oraria del giorno **{giorno_multi}** (Ora Italiana):",
            options=griglia_o,
            value=(start_g, def_e),
            format_func=min_in_ora,
        )

        partite_fascia = [p for p in partite_g if p["ora"] and range_o[0] <= ora_in_min(p["ora"]) <= range_o[1]]
        lbl_f = f"{min_in_ora(range_o[0])} – {min_in_ora(range_o[1])}"

        # Mostra subito le partite presenti nella fascia oraria selezionata
        with st.expander(f"📋 Partite disponibili nella fascia {lbl_f} ({len(partite_fascia)} gare)", expanded=True):
            if not partite_fascia:
                st.info("Nessuna partita in questa fascia oraria. Allarga lo slider qui sopra.")
            else:
                for pf in partite_fascia:
                    st.write(f"• **{pf['ora']}** [{pf['lega']}] — **{pf['casa']} vs {pf['trasf']}** *({pf['stato']})*")

        # Prepara i pool statistici + contestuali per i 3 generatori multi-partita
        pool_marc_multi = []
        pool_gol_over = []

        for pf in partite_fascia:
            c_f, t_f = pf["casa"], pf["trasf"]
            nc_f, nt_f = mappa_nomi.get(c_f, c_f), mappa_nomi.get(t_f, t_f)
            rc_f, rt_f = stats_globali.get(nc_f, fb), stats_globali.get(nt_f, fb)
            res_f = calcola_pronostico(rc_f, rt_f, mc, mt)
            ctx_f = rileva_contesto_partita(c_f, t_f, rc_f, rt_f)
            match_lbl = f"[{pf['lega']}] {c_f} vs {t_f} ({pf['ora']})"

            # Candidati GOL / OVER 2.5
            if res_f["gg"] >= res_f["o25"]:
                pool_gol_over.append({"Match": match_lbl, "Esito": "GOL (GG)", "Prob": round(res_f["gg"], 1)})
            else:
                pool_gol_over.append({"Match": match_lbl, "Esito": "OVER 2.5", "Prob": round(res_f["o25"], 1)})

            # Candidati MARCATORI (stato forma, legni/tiri recenti, forza squadre, MVP rating)
            r_c_l, r_t_l, x_c_l, x_t_l, _, _ = ottieni_rosa_e_formazione_garantita(pf["slug"], pf["match_id"], rc_f, rt_f, c_f, t_f, ctx_f)
            if x_c_l and x_t_l:
                fdc_f, fdt_f = np.clip(rt_f["GS_T"] / mc, 0.75, 1.35), np.clip(rc_f["GS_C"] / mt, 0.75, 1.35)
                ev_m = elabora_lista(r_c_l, x_c_l, c_f, fdc_f) + elabora_lista(r_t_l, x_t_l, t_f, fdt_f)
                cand_off = [r for r in ev_m if r["Ruolo"] != "DIF"]
                for item in cand_off:
                    sq_item = item["Squadra"]
                    bf = (rc_f["GF_U5"] / max(mc, 0.8)) if sq_item == c_f else (rt_f["GF_U5"] / max(mt, 0.8))
                    # Indice tiri/legni & pressione offensiva della squadra
                    pressione_tiri = ((rc_f["TiriTot"] / 12.2) if sq_item == c_f else (rt_f["TiriTot"] / 12.2))
                    bonus_mvp = item.get("MVP_Rating", 6.5) / 6.7
                    item["Score_Multi"] = item["Gol_%"] * np.clip(bf, 0.88, 1.28) * np.clip(pressione_tiri, 0.90, 1.22) * np.clip(bonus_mvp, 0.95, 1.20)
                    item["Match"] = match_lbl
                if cand_off:
                    best_p = sorted(cand_off, key=lambda r: r["Score_Multi"], reverse=True)[0]
                    pool_marc_multi.append(best_p)

        # 3° GENERATORE: MARCATORI (Multi-Partita)
        with st.expander(f"3° 🔥 MARCATORI (4 Selezioni Multi-Partita — Fascia {lbl_f})", expanded=True):
            if "gen_marc_multi" not in st.session_state:
                st.session_state["gen_marc_multi"] = []

            cm1, cm2 = st.columns(2)
            btn_gm = cm1.button("🔥 Genera 4 MARCATORI", type="primary", use_container_width=True)
            btn_rm = cm2.button("🔄 Rigenera solo i mancanti", key="rig_marc_multi", use_container_width=True)

            if btn_gm or btn_rm:
                tenuti = [x for x in st.session_state["gen_marc_multi"] if st.session_state.get(f"lock_mm_{x['Titolare']}", False)] if btn_rm else []
                gare_u = {x["Match"] for x in tenuti}
                nomi_u = {x["Titolare"] for x in tenuti}
                cands = sorted(pool_marc_multi, key=lambda r: r["Score_Multi"], reverse=True)
                if btn_rm:
                    rim = [c for c in cands if c["Match"] not in gare_u and c["Titolare"] not in nomi_u]
                    random.shuffle(rim)
                    cands = rim
                for c in cands:
                    if len(tenuti) >= 4:
                        break
                    if c["Match"] not in gare_u and c["Titolare"] not in nomi_u:
                        tenuti.append(c)
                        gare_u.add(c["Match"])
                        nomi_u.add(c["Titolare"])
                st.session_state["gen_marc_multi"] = tenuti

            if st.session_state["gen_marc_multi"]:
                st.caption("Spunta **🔒 Tieni** accanto ai marcatori graditi prima di premere **🔄 Rigenera solo i mancanti**:")
                for m_item in st.session_state["gen_marc_multi"]:
                    c1, c2 = st.columns([0.22, 0.78])
                    with c1:
                        st.checkbox("🔒 Tieni", key=f"lock_mm_{m_item['Titolare']}")
                    with c2:
                        st.markdown(f"⚽ **{m_item['Titolare']}** ({m_item['Squadra']} - {m_item['Ruolo']}) — Gol: **{m_item['Gol_%']}%** • *{m_item['Match']}*")

        # 4° GENERATORE: GOL/OVER (6 Esiti)
        with st.expander(f"4° ⚽ GOL/OVER (6 Esiti Multi-Partita — Fascia {lbl_f})", expanded=True):
            if "gen_go_multi" not in st.session_state:
                st.session_state["gen_go_multi"] = []

            cg1, cg2 = st.columns(2)
            btn_ggo = cg1.button("⚡ Genera 6 GOL / OVER 2.5", type="primary", use_container_width=True)
            btn_rgo = cg2.button("🔄 Rigenera solo i mancanti", key="rig_go_multi", use_container_width=True)

            if btn_ggo or btn_rgo:
                tenuti_go = [x for x in st.session_state["gen_go_multi"] if st.session_state.get(f"lock_go_{x['Match']}", False)] if btn_rgo else []
                gare_go = {x["Match"] for x in tenuti_go}
                cands_go = sorted(pool_gol_over, key=lambda r: r["Prob"], reverse=True)
                if btn_rgo:
                    rim_go = [c for c in cands_go if c["Match"] not in gare_go]
                    random.shuffle(rim_go)
                    cands_go = rim_go
                for c in cands_go:
                    if len(tenuti_go) >= 6:
                        break
                    if c["Match"] not in gare_go:
                        tenuti_go.append(c)
                        gare_go.add(c["Match"])
                st.session_state["gen_go_multi"] = tenuti_go

            if st.session_state["gen_go_multi"]:
                st.caption("Spunta **🔒 Tieni** sugli esiti graditi prima di premere **🔄 Rigenera solo i mancanti**:")
                for go_item in st.session_state["gen_go_multi"]:
                    c1, c2 = st.columns([0.22, 0.78])
                    with c1:
                        st.checkbox("🔒 Tieni", key=f"lock_go_{go_item['Match']}")
                    with c2:
                        st.markdown(f"⚽ **{go_item['Esito']}** — *{go_item['Match']}* (**{go_item['Prob']}%**)")

        # 5° GENERATORE: CIMITERO (4 Partite da X nella Giornata)
        with st.expander(f"5° ⚰️ CIMITERO (4 Pareggi 'X' — Giorno {giorno_multi})", expanded=True):
            pool_x = []
            for pg_item in partite_g:
                cx, tx = pg_item["casa"], pg_item["trasf"]
                rc_x, rt_x = stats_globali.get(mappa_nomi.get(cx, cx), fb), stats_globali.get(mappa_nomi.get(tx, tx), fb)
                res_x = calcola_pronostico(rc_x, rt_x, mc, mt)
                pool_x.append({
                    "Match": f"[{pg_item['lega']}] {cx} vs {tx} ({pg_item['ora']})",
                    "Prob_X": round(res_x["px"], 1),
                    "Ris_Top": res_x["ris"][0][0],
                })

            if "gen_cim_multi" not in st.session_state:
                st.session_state["gen_cim_multi"] = []

            cc1, cc2 = st.columns(2)
            btn_gcim = cc1.button("⚰️ Genera 4 PAREGGI (X)", type="primary", use_container_width=True)
            btn_rcim = cc2.button("🔄 Rigenera solo i mancanti", key="rig_cim_multi", use_container_width=True)

            if btn_gcim or btn_rcim:
                tenuti_x = [x for x in st.session_state["gen_cim_multi"] if st.session_state.get(f"lock_cim_{x['Match']}", False)] if btn_rcim else []
                gare_x = {x["Match"] for x in tenuti_x}
                cands_x = sorted(pool_x, key=lambda r: r["Prob_X"], reverse=True)
                if btn_rcim:
                    rim_x = [c for c in cands_x if c["Match"] not in gare_x]
                    random.shuffle(rim_x)
                    cands_x = rim_x
                for c in cands_x:
                    if len(tenuti_x) >= 4:
                        break
                    if c["Match"] not in gare_x:
                        tenuti_x.append(c)
                        gare_x.add(c["Match"])
                st.session_state["gen_cim_multi"] = tenuti_x

            if st.session_state["gen_cim_multi"]:
                st.caption("Spunta **🔒 Tieni** sui pareggi graditi prima di premere **🔄 Rigenera solo i mancanti**:")
                for x_item in st.session_state["gen_cim_multi"]:
                    c1, c2 = st.columns([0.22, 0.78])
                    with c1:
                        st.checkbox("🔒 Tieni", key=f"lock_cim_{x_item['Match']}")
                    with c2:
                        st.markdown(f"🤝 **Segno X** — *{x_item['Match']}* (**Prob. X: {x_item['Prob_X']}%** • Esatto top: {x_item['Ris_Top']})")
