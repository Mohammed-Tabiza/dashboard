import sys
import sqlite3
import json
import os
from datetime import datetime, date
from flask import Flask, render_template_string, request, jsonify, g

app = Flask(__name__)
DB_PATH = os.path.join(os.path.dirname(__file__), "innovation.db")

# ---------------------------------------------------------------------------
# DATABASE
# ---------------------------------------------------------------------------

def get_db():
    db = getattr(g, "_database", None)
    if db is None:
        db = g._database = sqlite3.connect(DB_PATH)
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_db(exc):
    db = getattr(g, "_database", None)
    if db is not None:
        db.close()

def init_db():
    with sqlite3.connect(DB_PATH) as con:
        cur = con.cursor()
        cur.executescript("""
        CREATE TABLE IF NOT EXISTS signaux (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            titre TEXT NOT NULL,
            source TEXT,
            thematique TEXT,
            description TEXT,
            date_capture TEXT,
            partage INTEGER DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS ateliers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            titre TEXT NOT NULL,
            direction TEXT,
            date_atelier TEXT,
            nb_participants INTEGER DEFAULT 0,
            satisfaction REAL DEFAULT 0,
            statut TEXT DEFAULT 'planifie',
            notes TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS projets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nom TEXT NOT NULL,
            sponsor TEXT,
            direction TEXT,
            phase TEXT,
            statut TEXT DEFAULT 'en_cours',
            equipe_nb INTEGER DEFAULT 1,
            description TEXT,
            date_debut TEXT,
            date_fin_prevue TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        );
        """)
        # Seed data if empty
        cur.execute("SELECT COUNT(*) FROM signaux")
        if cur.fetchone()[0] == 0:
            cur.executemany("INSERT INTO signaux (titre,source,thematique,description,date_capture,partage) VALUES (?,?,?,?,?,?)", [
                ("IA générative dans les ERP", "Gartner", "IA & ML", "Impact des LLMs sur les ERP métier.", "2025-03-12", 1),
                ("Souveraineté des données cloud", "ANSSI", "Cloud & Infra", "Nouvelles exigences NIS2 pour le cloud souverain.", "2025-03-11", 1),
                ("Low-code et citizen dev", "Forrester", "Low-code", "Montée en puissance du développement citoyen.", "2025-03-09", 0),
                ("AIOps et observabilité", "InfoQ", "Cloud & Infra", "Automatisation de l'observabilité via IA.", "2025-03-08", 0),
                ("RAG et mémoire long terme LLMs", "Hugging Face", "IA & ML", "Architecture RAG pour la mémoire persistante.", "2025-03-05", 1),
            ])
            cur.executemany("INSERT INTO ateliers (titre,direction,date_atelier,nb_participants,satisfaction,statut) VALUES (?,?,?,?,?,?)", [
                ("Découverte GenAI — Finance", "Finance", "2025-03-18", 15, 0, "planifie"),
                ("LLMs & cas d'usage RH", "RH", "2025-03-06", 22, 4.4, "termine"),
                ("Prompt engineering — DOSI", "DOSI", "2025-02-21", 18, 4.2, "termine"),
                ("Data literacy — Ops", "Opérations", "2025-02-08", 31, 4.5, "termine"),
                ("Comité Innovation Q1", "Direction", "2025-03-22", 12, 0, "planifie"),
            ])
            cur.executemany("INSERT INTO projets (nom,sponsor,direction,phase,statut,equipe_nb,description) VALUES (?,?,?,?,?,?,?)", [
                ("Chatbot interne RH (GenAI)", "DRH", "RH", "POC", "en_cours", 3, "Chatbot RH basé sur LLM interne."),
                ("Automatisation compta fournisseurs", "DAF", "Finance", "Pilote", "en_cours", 4, "RPA + OCR sur factures fournisseurs."),
                ("Tableau de bord supply chain IA", "COO", "Opérations", "Cadrage", "alerte", 2, "Retard de 2 semaines sur le cadrage."),
                ("Refonte portail collaborateur", "DSI", "DSI", "Développement", "alerte", 5, "Budget complémentaire à valider."),
                ("Data catalog & gouvernance", "CDO", "Data", "POC", "alerte", 2, "Ressources data engineer manquantes."),
                ("Jumeaux numériques site prod.", "COO", "Opérations", "Étude", "planifie", 3, "Démarrage prévu avril 2025."),
                ("API marketplace interne", "DSI", "DSI", "Cadrage", "planifie", 4, "Démarrage mars 2025."),
                ("Détection anomalies facturation", "DAF", "Finance", "Production", "stable", 2, "En production, stable."),
                ("OCR & extraction contrats", "DAJ", "Juridique", "Terminé", "termine", 3, "Livré février 2025 avec succès."),
            ])
        con.commit()
    print("[DB] Base de données initialisée.")

# ---------------------------------------------------------------------------
# API ROUTES
# ---------------------------------------------------------------------------

@app.route("/api/stats")
def api_stats():
    db = get_db()
    signaux_total = db.execute("SELECT COUNT(*) as n FROM signaux").fetchone()["n"]
    signaux_partages = db.execute("SELECT COUNT(*) as n FROM signaux WHERE partage=1").fetchone()["n"]
    ateliers_total = db.execute("SELECT COUNT(*) as n FROM ateliers").fetchone()["n"]
    ateliers_planifies = db.execute("SELECT COUNT(*) as n FROM ateliers WHERE statut='planifie'").fetchone()["n"]
    participants = db.execute("SELECT SUM(nb_participants) as n FROM ateliers WHERE statut='termine'").fetchone()["n"] or 0
    satisfaction = db.execute("SELECT AVG(satisfaction) as n FROM ateliers WHERE statut='termine' AND satisfaction>0").fetchone()["n"] or 0
    projets_actifs = db.execute("SELECT COUNT(*) as n FROM projets WHERE statut NOT IN ('termine')").fetchone()["n"]
    projets_alerte = db.execute("SELECT COUNT(*) as n FROM projets WHERE statut='alerte'").fetchone()["n"]
    projets_termines = db.execute("SELECT COUNT(*) as n FROM projets WHERE statut='termine'").fetchone()["n"]
    return jsonify({
        "signaux_total": signaux_total,
        "signaux_partages": signaux_partages,
        "ateliers_total": ateliers_total,
        "ateliers_planifies": ateliers_planifies,
        "participants": participants,
        "satisfaction": round(satisfaction, 1),
        "projets_actifs": projets_actifs,
        "projets_alerte": projets_alerte,
        "projets_termines": projets_termines,
    })

@app.route("/api/signaux", methods=["GET"])
def api_signaux_get():
    db = get_db()
    rows = db.execute("SELECT * FROM signaux ORDER BY date_capture DESC").fetchall()
    return jsonify([dict(r) for r in rows])

@app.route("/api/signaux", methods=["POST"])
def api_signaux_post():
    d = request.json
    db = get_db()
    db.execute("INSERT INTO signaux (titre,source,thematique,description,date_capture,partage) VALUES (?,?,?,?,?,?)",
               (d["titre"], d.get("source",""), d.get("thematique",""), d.get("description",""),
                d.get("date_capture", date.today().isoformat()), d.get("partage",0)))
    db.commit()
    return jsonify({"ok": True})

@app.route("/api/signaux/<int:sid>", methods=["PUT"])
def api_signaux_put(sid):
    d = request.json
    db = get_db()
    db.execute("UPDATE signaux SET titre=?,source=?,thematique=?,description=?,date_capture=?,partage=? WHERE id=?",
               (d["titre"], d.get("source",""), d.get("thematique",""), d.get("description",""),
                d.get("date_capture",""), d.get("partage",0), sid))
    db.commit()
    return jsonify({"ok": True})

@app.route("/api/signaux/<int:sid>", methods=["DELETE"])
def api_signaux_delete(sid):
    db = get_db()
    db.execute("DELETE FROM signaux WHERE id=?", (sid,))
    db.commit()
    return jsonify({"ok": True})

@app.route("/api/ateliers", methods=["GET"])
def api_ateliers_get():
    db = get_db()
    rows = db.execute("SELECT * FROM ateliers ORDER BY date_atelier DESC").fetchall()
    return jsonify([dict(r) for r in rows])

@app.route("/api/ateliers", methods=["POST"])
def api_ateliers_post():
    d = request.json
    db = get_db()
    db.execute("INSERT INTO ateliers (titre,direction,date_atelier,nb_participants,satisfaction,statut,notes) VALUES (?,?,?,?,?,?,?)",
               (d["titre"], d.get("direction",""), d.get("date_atelier",""), d.get("nb_participants",0),
                d.get("satisfaction",0), d.get("statut","planifie"), d.get("notes","")))
    db.commit()
    return jsonify({"ok": True})

@app.route("/api/ateliers/<int:aid>", methods=["PUT"])
def api_ateliers_put(aid):
    d = request.json
    db = get_db()
    db.execute("UPDATE ateliers SET titre=?,direction=?,date_atelier=?,nb_participants=?,satisfaction=?,statut=?,notes=? WHERE id=?",
               (d["titre"], d.get("direction",""), d.get("date_atelier",""), d.get("nb_participants",0),
                d.get("satisfaction",0), d.get("statut","planifie"), d.get("notes",""), aid))
    db.commit()
    return jsonify({"ok": True})

@app.route("/api/ateliers/<int:aid>", methods=["DELETE"])
def api_ateliers_delete(aid):
    db = get_db()
    db.execute("DELETE FROM ateliers WHERE id=?", (aid,))
    db.commit()
    return jsonify({"ok": True})

@app.route("/api/projets", methods=["GET"])
def api_projets_get():
    db = get_db()
    rows = db.execute("SELECT * FROM projets ORDER BY created_at DESC").fetchall()
    return jsonify([dict(r) for r in rows])

@app.route("/api/projets", methods=["POST"])
def api_projets_post():
    d = request.json
    db = get_db()
    db.execute("INSERT INTO projets (nom,sponsor,direction,phase,statut,equipe_nb,description,date_debut,date_fin_prevue) VALUES (?,?,?,?,?,?,?,?,?)",
               (d["nom"], d.get("sponsor",""), d.get("direction",""), d.get("phase",""),
                d.get("statut","en_cours"), d.get("equipe_nb",1), d.get("description",""),
                d.get("date_debut",""), d.get("date_fin_prevue","")))
    db.commit()
    return jsonify({"ok": True})

@app.route("/api/projets/<int:pid>", methods=["PUT"])
def api_projets_put(pid):
    d = request.json
    db = get_db()
    db.execute("UPDATE projets SET nom=?,sponsor=?,direction=?,phase=?,statut=?,equipe_nb=?,description=?,date_debut=?,date_fin_prevue=? WHERE id=?",
               (d["nom"], d.get("sponsor",""), d.get("direction",""), d.get("phase",""),
                d.get("statut","en_cours"), d.get("equipe_nb",1), d.get("description",""),
                d.get("date_debut",""), d.get("date_fin_prevue",""), pid))
    db.commit()
    return jsonify({"ok": True})

@app.route("/api/projets/<int:pid>", methods=["DELETE"])
def api_projets_delete(pid):
    db = get_db()
    db.execute("DELETE FROM projets WHERE id=?", (pid,))
    db.commit()
    return jsonify({"ok": True})

@app.route("/api/charts/signaux_thematiques")
def chart_signaux():
    db = get_db()
    rows = db.execute("SELECT thematique, COUNT(*) as n FROM signaux GROUP BY thematique ORDER BY n DESC").fetchall()
    return jsonify({"labels": [r["thematique"] for r in rows], "values": [r["n"] for r in rows]})

@app.route("/api/charts/participants_par_direction")
def chart_participants():
    db = get_db()
    rows = db.execute("SELECT direction, SUM(nb_participants) as n FROM ateliers WHERE statut='termine' GROUP BY direction ORDER BY n DESC").fetchall()
    return jsonify({"labels": [r["direction"] for r in rows], "values": [r["n"] for r in rows]})

@app.route("/api/charts/projets_statuts")
def chart_projets():
    db = get_db()
    rows = db.execute("SELECT statut, COUNT(*) as n FROM projets GROUP BY statut").fetchall()
    labels_map = {"en_cours":"En cours","alerte":"En alerte","planifie":"Planifié","stable":"Stable","termine":"Terminé"}
    return jsonify({"labels": [labels_map.get(r["statut"],r["statut"]) for r in rows], "values": [r["n"] for r in rows]})

# ---------------------------------------------------------------------------
# MAIN HTML
# ---------------------------------------------------------------------------

HTML = r"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Dashboard Innovation — DSI</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@300;400;500&family=DM+Mono:wght@400;500&display=swap" rel="stylesheet">
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.3/dist/chart.umd.min.js"></script>
<style>
:root {
  --bg: #f4f3ef;
  --surface: #ffffff;
  --surface2: #f0efe9;
  --border: rgba(0,0,0,0.09);
  --text: #1a1916;
  --text2: #6b6a65;
  --text3: #a09f9a;
  --accent: #1a6b4a;
  --accent2: #e8f4ef;
  --amber: #b87515;
  --amber2: #fdf0db;
  --blue: #185fa5;
  --blue2: #e6f1fb;
  --coral: #c0391e;
  --coral2: #faeae6;
  --purple: #5340b5;
  --purple2: #eeedfe;
  --radius: 10px;
  --radius-sm: 6px;
}
[data-theme="dark"] {
  --bg: #141412;
  --surface: #1e1d1a;
  --surface2: #252421;
  --border: rgba(255,255,255,0.08);
  --text: #f0efe9;
  --text2: #9a9890;
  --text3: #5a5955;
  --accent: #3db87a;
  --accent2: #0d2e1f;
  --amber: #e09030;
  --amber2: #2a1e06;
  --blue: #5a9fe0;
  --blue2: #0d1e30;
  --coral: #e8604a;
  --coral2: #2a0e08;
  --purple: #9080e0;
  --purple2: #1a1540;
}
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:'DM Sans',sans-serif;background:var(--bg);color:var(--text);font-size:14px;line-height:1.6;transition:background .2s,color .2s}
a{color:inherit;text-decoration:none}
button{font-family:inherit;cursor:pointer}
input,select,textarea{font-family:inherit}

/* LAYOUT */
.layout{display:flex;min-height:100vh}
.sidebar{width:220px;background:var(--surface);border-right:1px solid var(--border);display:flex;flex-direction:column;flex-shrink:0;position:fixed;top:0;left:0;height:100vh;z-index:100}
.main{margin-left:220px;flex:1;padding:28px 32px;min-height:100vh}

/* SIDEBAR */
.sb-logo{padding:24px 20px 16px;border-bottom:1px solid var(--border)}
.sb-logo-mark{font-size:11px;font-weight:500;color:var(--text3);letter-spacing:.1em;text-transform:uppercase}
.sb-logo-name{font-size:15px;font-weight:500;color:var(--text);margin-top:2px}
.sb-nav{padding:12px 10px;flex:1}
.sb-section{font-size:10px;font-weight:500;color:var(--text3);letter-spacing:.1em;text-transform:uppercase;padding:10px 10px 4px}
.nav-item{display:flex;align-items:center;gap:10px;padding:8px 10px;border-radius:var(--radius-sm);color:var(--text2);font-size:13px;cursor:pointer;transition:all .15s;margin-bottom:1px}
.nav-item:hover{background:var(--surface2);color:var(--text)}
.nav-item.active{background:var(--accent2);color:var(--accent);font-weight:500}
[data-theme="dark"] .nav-item.active{color:var(--accent)}
.nav-icon{width:16px;height:16px;opacity:.7;flex-shrink:0}
.nav-item.active .nav-icon{opacity:1}
.sb-footer{padding:14px;border-top:1px solid var(--border)}
.theme-btn{width:100%;padding:8px 12px;border:1px solid var(--border);border-radius:var(--radius-sm);background:var(--surface2);color:var(--text2);font-size:12px;display:flex;align-items:center;gap:8px;transition:all .15s}
.theme-btn:hover{color:var(--text)}

/* HEADER */
.page-header{display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:24px;flex-wrap:wrap;gap:12px}
.page-title{font-size:22px;font-weight:500;color:var(--text)}
.page-sub{font-size:13px;color:var(--text2);margin-top:2px}
.btn{padding:8px 16px;border-radius:var(--radius-sm);font-size:13px;border:1px solid var(--border);background:var(--surface);color:var(--text);transition:all .15s;display:inline-flex;align-items:center;gap:6px}
.btn:hover{background:var(--surface2)}
.btn-primary{background:var(--accent);color:#fff;border-color:var(--accent)}
.btn-primary:hover{opacity:.88}

/* KPI */
.kpi-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-bottom:24px}
.kpi{background:var(--surface);border:1px solid var(--border);border-radius:var(--radius);padding:16px 18px}
.kpi-label{font-size:11px;font-weight:500;color:var(--text3);text-transform:uppercase;letter-spacing:.07em;margin-bottom:6px}
.kpi-value{font-size:28px;font-weight:300;color:var(--text);font-family:'DM Mono',monospace;letter-spacing:-.02em}
.kpi-sub{font-size:11px;color:var(--text3);margin-top:3px}
.badge{display:inline-block;font-size:11px;padding:2px 8px;border-radius:20px;margin-top:5px;font-weight:500}
.badge-green{background:var(--accent2);color:var(--accent)}
.badge-amber{background:var(--amber2);color:var(--amber)}
.badge-blue{background:var(--blue2);color:var(--blue)}
.badge-coral{background:var(--coral2);color:var(--coral)}
.badge-purple{background:var(--purple2);color:var(--purple)}
.badge-gray{background:var(--surface2);color:var(--text2)}

/* GRID */
.grid-2{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:16px}
.grid-3{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin-bottom:16px}
@media(max-width:800px){.grid-2,.grid-3{grid-template-columns:1fr}}

/* CARD */
.card{background:var(--surface);border:1px solid var(--border);border-radius:var(--radius);padding:18px 20px;margin-bottom:16px}
.card-header{display:flex;justify-content:space-between;align-items:center;margin-bottom:14px}
.card-title{font-size:11px;font-weight:500;color:var(--text3);text-transform:uppercase;letter-spacing:.08em}

/* TABLE */
.tbl{width:100%;border-collapse:collapse}
.tbl th{font-size:11px;font-weight:500;color:var(--text3);text-transform:uppercase;letter-spacing:.06em;padding:8px 10px;text-align:left;border-bottom:1px solid var(--border)}
.tbl td{padding:10px 10px;font-size:13px;border-bottom:1px solid var(--border);color:var(--text);vertical-align:middle}
.tbl tr:last-child td{border-bottom:none}
.tbl tr:hover td{background:var(--surface2)}
.tbl .actions{display:flex;gap:6px;opacity:0;transition:opacity .15s}
.tbl tr:hover .actions{opacity:1}
.icon-btn{width:28px;height:28px;border:1px solid var(--border);border-radius:var(--radius-sm);background:var(--surface);color:var(--text2);display:flex;align-items:center;justify-content:center;font-size:13px;transition:all .15s}
.icon-btn:hover{background:var(--surface2);color:var(--text)}
.icon-btn.del:hover{background:var(--coral2);color:var(--coral);border-color:var(--coral2)}

/* STATUS DOTS */
.dot{width:8px;height:8px;border-radius:50%;display:inline-block;flex-shrink:0}
.dot-green{background:var(--accent)}
.dot-amber{background:var(--amber)}
.dot-blue{background:var(--blue)}
.dot-coral{background:var(--coral)}
.dot-purple{background:var(--purple)}
.dot-gray{background:var(--text3)}

/* MODAL */
.overlay{display:none;position:fixed;inset:0;background:rgba(0,0,0,.45);z-index:200;align-items:center;justify-content:center}
.overlay.open{display:flex}
.modal{background:var(--surface);border-radius:var(--radius);width:480px;max-width:95vw;padding:24px;box-shadow:0 8px 40px rgba(0,0,0,.15)}
.modal-title{font-size:16px;font-weight:500;margin-bottom:18px}
.form-group{margin-bottom:14px}
.form-label{font-size:12px;font-weight:500;color:var(--text2);margin-bottom:5px;display:block}
.form-input{width:100%;padding:8px 12px;border:1px solid var(--border);border-radius:var(--radius-sm);background:var(--surface2);color:var(--text);font-size:13px;outline:none;transition:border .15s}
.form-input:focus{border-color:var(--accent)}
.form-row{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.modal-footer{display:flex;justify-content:flex-end;gap:8px;margin-top:20px}

/* CHART */
.chart-wrap{position:relative;height:220px}

/* SECTION */
.section{display:none}
.section.active{display:block}

/* PROGRESS */
.prog-row{margin-bottom:12px}
.prog-label{display:flex;justify-content:space-between;font-size:12px;color:var(--text2);margin-bottom:4px}
.prog-bar{height:5px;background:var(--border);border-radius:3px;overflow:hidden}
.prog-fill{height:100%;border-radius:3px;transition:width .6s ease}

/* SCROLLBAR */
::-webkit-scrollbar{width:5px}
::-webkit-scrollbar-track{background:transparent}
::-webkit-scrollbar-thumb{background:var(--border);border-radius:3px}
</style>
</head>
<body>
<div class="layout">

<!-- SIDEBAR -->
<aside class="sidebar">
  <div class="sb-logo">
    <div class="sb-logo-mark">Pôle Innovation</div>
    <div class="sb-logo-name">DSI Dashboard</div>
  </div>
  <nav class="sb-nav">
    <div class="sb-section">Navigation</div>
    <div class="nav-item active" onclick="goTo('vue')">
      <svg class="nav-icon" viewBox="0 0 16 16" fill="currentColor"><rect x="1" y="1" width="6" height="6" rx="1.5"/><rect x="9" y="1" width="6" height="6" rx="1.5"/><rect x="1" y="9" width="6" height="6" rx="1.5"/><rect x="9" y="9" width="6" height="6" rx="1.5"/></svg>
      Vue globale
    </div>
    <div class="nav-item" onclick="goTo('veille')">
      <svg class="nav-icon" viewBox="0 0 16 16" fill="currentColor"><path d="M8 1a5 5 0 100 10A5 5 0 008 1zM0 8a8 8 0 1116 0A8 8 0 010 8z"/><path d="M8 4v4l2.5 1.5-.75 1.3L7 9V4h1z"/></svg>
      Veille
    </div>
    <div class="nav-item" onclick="goTo('accu')">
      <svg class="nav-icon" viewBox="0 0 16 16" fill="currentColor"><path d="M8 8a3 3 0 100-6 3 3 0 000 6zm-5 6s-1 0-1-1 1-4 6-4 6 3 6 4-1 1-1 1H3z"/></svg>
      Acculturation
    </div>
    <div class="nav-item" onclick="goTo('projets')">
      <svg class="nav-icon" viewBox="0 0 16 16" fill="currentColor"><path d="M2 3h12v2H2V3zm0 4h8v2H2V7zm0 4h5v2H2v-2z"/></svg>
      Projets
    </div>
    <div class="nav-item" onclick="goTo('stats')">
      <svg class="nav-icon" viewBox="0 0 16 16" fill="currentColor"><path d="M1 12h3V7H1v5zm4 0h3V4H5v8zm4 0h3V1H9v11z"/></svg>
      Statistiques
    </div>
  </nav>
  <div class="sb-footer">
    <button class="theme-btn" onclick="toggleTheme()">
      <span id="theme-icon">☀️</span>
      <span id="theme-label">Mode clair</span>
    </button>
  </div>
</aside>

<!-- MAIN -->
<main class="main">

<!-- VUE GLOBALE -->
<div class="section active" id="sec-vue">
  <div class="page-header">
    <div><div class="page-title">Vue globale</div><div class="page-sub" id="today-date"></div></div>
  </div>
  <div class="kpi-grid" id="kpi-zone"></div>
  <div class="grid-2">
    <div class="card">
      <div class="card-header"><div class="card-title">Derniers signaux</div></div>
      <div id="last-signaux"></div>
    </div>
    <div class="card">
      <div class="card-header"><div class="card-title">Projets en alerte</div></div>
      <div id="alertes-projets"></div>
    </div>
  </div>
  <div class="card">
    <div class="card-header"><div class="card-title">Avancement T1 — indicateurs clés</div></div>
    <div id="prog-zone"></div>
  </div>
</div>

<!-- VEILLE -->
<div class="section" id="sec-veille">
  <div class="page-header">
    <div><div class="page-title">Veille technologique</div><div class="page-sub">Signaux captés et fiches produites</div></div>
    <button class="btn btn-primary" onclick="openModal('signal')">+ Nouveau signal</button>
  </div>
  <div class="card">
    <div class="card-header"><div class="card-title">Tous les signaux</div></div>
    <table class="tbl">
      <thead><tr><th></th><th>Titre</th><th>Thématique</th><th>Source</th><th>Date</th><th>Partagé</th><th></th></tr></thead>
      <tbody id="tbl-signaux"></tbody>
    </table>
  </div>
</div>

<!-- ACCULTURATION -->
<div class="section" id="sec-accu">
  <div class="page-header">
    <div><div class="page-title">Acculturation & Formation</div><div class="page-sub">Ateliers organisés et participants</div></div>
    <button class="btn btn-primary" onclick="openModal('atelier')">+ Nouvel atelier</button>
  </div>
  <div class="card">
    <div class="card-header"><div class="card-title">Ateliers</div></div>
    <table class="tbl">
      <thead><tr><th></th><th>Titre</th><th>Direction</th><th>Date</th><th>Participants</th><th>Satisfaction</th><th>Statut</th><th></th></tr></thead>
      <tbody id="tbl-ateliers"></tbody>
    </table>
  </div>
</div>

<!-- PROJETS -->
<div class="section" id="sec-projets">
  <div class="page-header">
    <div><div class="page-title">Projets accompagnés</div><div class="page-sub">Portefeuille et suivi d'avancement</div></div>
    <button class="btn btn-primary" onclick="openModal('projet')">+ Nouveau projet</button>
  </div>
  <div class="card">
    <div class="card-header"><div class="card-title">Portefeuille</div></div>
    <table class="tbl">
      <thead><tr><th></th><th>Nom</th><th>Direction</th><th>Phase</th><th>Sponsor</th><th>Équipe</th><th>Statut</th><th></th></tr></thead>
      <tbody id="tbl-projets"></tbody>
    </table>
  </div>
</div>

<!-- STATS -->
<div class="section" id="sec-stats">
  <div class="page-header">
    <div><div class="page-title">Statistiques</div><div class="page-sub">Visualisations des données</div></div>
  </div>
  <div class="grid-3">
    <div class="card"><div class="card-header"><div class="card-title">Signaux par thématique</div></div><div class="chart-wrap"><canvas id="chart-signaux"></canvas></div></div>
    <div class="card"><div class="card-header"><div class="card-title">Participants par direction</div></div><div class="chart-wrap"><canvas id="chart-participants"></canvas></div></div>
    <div class="card"><div class="card-header"><div class="card-title">Statuts des projets</div></div><div class="chart-wrap"><canvas id="chart-projets"></canvas></div></div>
  </div>
</div>

</main>
</div>

<!-- MODALS -->
<div class="overlay" id="overlay" onclick="if(event.target===this)closeModal()">

<!-- Signal modal -->
<div class="modal" id="modal-signal" style="display:none">
  <div class="modal-title" id="modal-signal-title">Nouveau signal</div>
  <input type="hidden" id="signal-id">
  <div class="form-group"><label class="form-label">Titre *</label><input class="form-input" id="signal-titre" placeholder="Ex: IA générative dans les ERP"></div>
  <div class="form-row">
    <div class="form-group"><label class="form-label">Thématique</label>
      <select class="form-input" id="signal-thematique">
        <option>IA & ML</option><option>Cloud & Infra</option><option>Low-code</option><option>Cybersécurité</option><option>Data</option><option>Autre</option>
      </select>
    </div>
    <div class="form-group"><label class="form-label">Source</label><input class="form-input" id="signal-source" placeholder="Ex: Gartner"></div>
  </div>
  <div class="form-group"><label class="form-label">Description</label><textarea class="form-input" id="signal-description" rows="3" placeholder="Résumé du signal..."></textarea></div>
  <div class="form-row">
    <div class="form-group"><label class="form-label">Date de capture</label><input class="form-input" type="date" id="signal-date"></div>
    <div class="form-group"><label class="form-label">Partagé en interne ?</label>
      <select class="form-input" id="signal-partage"><option value="0">Non</option><option value="1">Oui</option></select>
    </div>
  </div>
  <div class="modal-footer">
    <button class="btn" onclick="closeModal()">Annuler</button>
    <button class="btn btn-primary" onclick="saveSignal()">Enregistrer</button>
  </div>
</div>

<!-- Atelier modal -->
<div class="modal" id="modal-atelier" style="display:none">
  <div class="modal-title" id="modal-atelier-title">Nouvel atelier</div>
  <input type="hidden" id="atelier-id">
  <div class="form-group"><label class="form-label">Titre *</label><input class="form-input" id="atelier-titre" placeholder="Ex: Découverte GenAI — Finance"></div>
  <div class="form-row">
    <div class="form-group"><label class="form-label">Direction</label><input class="form-input" id="atelier-direction" placeholder="Ex: Finance"></div>
    <div class="form-group"><label class="form-label">Date</label><input class="form-input" type="date" id="atelier-date"></div>
  </div>
  <div class="form-row">
    <div class="form-group"><label class="form-label">Nb participants</label><input class="form-input" type="number" id="atelier-participants" min="0" value="0"></div>
    <div class="form-group"><label class="form-label">Satisfaction (0–5)</label><input class="form-input" type="number" id="atelier-satisfaction" min="0" max="5" step="0.1" value="0"></div>
  </div>
  <div class="form-row">
    <div class="form-group"><label class="form-label">Statut</label>
      <select class="form-input" id="atelier-statut">
        <option value="planifie">Planifié</option><option value="en_cours">En cours</option><option value="termine">Terminé</option>
      </select>
    </div>
  </div>
  <div class="form-group"><label class="form-label">Notes</label><textarea class="form-input" id="atelier-notes" rows="2" placeholder="Observations, retours..."></textarea></div>
  <div class="modal-footer">
    <button class="btn" onclick="closeModal()">Annuler</button>
    <button class="btn btn-primary" onclick="saveAtelier()">Enregistrer</button>
  </div>
</div>

<!-- Projet modal -->
<div class="modal" id="modal-projet" style="display:none">
  <div class="modal-title" id="modal-projet-title">Nouveau projet</div>
  <input type="hidden" id="projet-id">
  <div class="form-group"><label class="form-label">Nom *</label><input class="form-input" id="projet-nom" placeholder="Ex: Chatbot interne RH"></div>
  <div class="form-row">
    <div class="form-group"><label class="form-label">Direction</label><input class="form-input" id="projet-direction" placeholder="Ex: RH"></div>
    <div class="form-group"><label class="form-label">Sponsor</label><input class="form-input" id="projet-sponsor" placeholder="Ex: DRH"></div>
  </div>
  <div class="form-row">
    <div class="form-group"><label class="form-label">Phase</label><input class="form-input" id="projet-phase" placeholder="Ex: POC, Pilote..."></div>
    <div class="form-group"><label class="form-label">Taille équipe</label><input class="form-input" type="number" id="projet-equipe" min="1" value="1"></div>
  </div>
  <div class="form-row">
    <div class="form-group"><label class="form-label">Statut</label>
      <select class="form-input" id="projet-statut">
        <option value="en_cours">En cours</option><option value="planifie">Planifié</option><option value="alerte">En alerte</option><option value="stable">Stable</option><option value="termine">Terminé</option>
      </select>
    </div>
  </div>
  <div class="form-group"><label class="form-label">Description / points d'attention</label><textarea class="form-input" id="projet-description" rows="2" placeholder="Contexte, blocages, avancement..."></textarea></div>
  <div class="modal-footer">
    <button class="btn" onclick="closeModal()">Annuler</button>
    <button class="btn btn-primary" onclick="saveProjet()">Enregistrer</button>
  </div>
</div>

</div><!-- /overlay -->

<script>
// ---- THEME ----
let dark = localStorage.getItem('theme') === 'dark';
function applyTheme() {
  document.documentElement.setAttribute('data-theme', dark ? 'dark' : 'light');
  document.getElementById('theme-icon').textContent = dark ? '🌙' : '☀️';
  document.getElementById('theme-label').textContent = dark ? 'Mode sombre' : 'Mode clair';
}
function toggleTheme() { dark = !dark; localStorage.setItem('theme', dark ? 'dark' : 'light'); applyTheme(); updateCharts(); }
applyTheme();

// ---- DATE ----
document.getElementById('today-date').textContent = new Date().toLocaleDateString('fr-FR', {weekday:'long',day:'numeric',month:'long',year:'numeric'});

// ---- NAV ----
function goTo(sec) {
  document.querySelectorAll('.section').forEach(s => s.classList.remove('active'));
  document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
  document.getElementById('sec-' + sec).classList.add('active');
  event.currentTarget.classList.add('active');
  if (sec === 'stats') loadCharts();
}

// ---- MODAL ----
let currentModal = null;
function openModal(type, data) {
  document.querySelectorAll('.modal').forEach(m => m.style.display = 'none');
  const m = document.getElementById('modal-' + type);
  m.style.display = 'block';
  document.getElementById('overlay').classList.add('open');
  currentModal = type;
  const today = new Date().toISOString().split('T')[0];
  if (type === 'signal') {
    document.getElementById('modal-signal-title').textContent = data ? 'Modifier le signal' : 'Nouveau signal';
    document.getElementById('signal-id').value = data ? data.id : '';
    document.getElementById('signal-titre').value = data ? data.titre : '';
    document.getElementById('signal-thematique').value = data ? data.thematique : 'IA & ML';
    document.getElementById('signal-source').value = data ? data.source : '';
    document.getElementById('signal-description').value = data ? data.description : '';
    document.getElementById('signal-date').value = data ? data.date_capture : today;
    document.getElementById('signal-partage').value = data ? data.partage : '0';
  } else if (type === 'atelier') {
    document.getElementById('modal-atelier-title').textContent = data ? 'Modifier l\'atelier' : 'Nouvel atelier';
    document.getElementById('atelier-id').value = data ? data.id : '';
    document.getElementById('atelier-titre').value = data ? data.titre : '';
    document.getElementById('atelier-direction').value = data ? data.direction : '';
    document.getElementById('atelier-date').value = data ? data.date_atelier : today;
    document.getElementById('atelier-participants').value = data ? data.nb_participants : 0;
    document.getElementById('atelier-satisfaction').value = data ? data.satisfaction : 0;
    document.getElementById('atelier-statut').value = data ? data.statut : 'planifie';
    document.getElementById('atelier-notes').value = data ? data.notes : '';
  } else if (type === 'projet') {
    document.getElementById('modal-projet-title').textContent = data ? 'Modifier le projet' : 'Nouveau projet';
    document.getElementById('projet-id').value = data ? data.id : '';
    document.getElementById('projet-nom').value = data ? data.nom : '';
    document.getElementById('projet-direction').value = data ? data.direction : '';
    document.getElementById('projet-sponsor').value = data ? data.sponsor : '';
    document.getElementById('projet-phase').value = data ? data.phase : '';
    document.getElementById('projet-equipe').value = data ? data.equipe_nb : 1;
    document.getElementById('projet-statut').value = data ? data.statut : 'en_cours';
    document.getElementById('projet-description').value = data ? data.description : '';
  }
}
function closeModal() {
  document.getElementById('overlay').classList.remove('open');
  document.querySelectorAll('.modal').forEach(m => m.style.display = 'none');
}

// ---- BADGES ----
function badgeStatut(s) {
  const map = {en_cours:['green','En cours'],alerte:['amber','Alerte'],planifie:['blue','Planifié'],stable:['purple','Stable'],termine:['gray','Terminé'],planifie_atelier:['blue','Planifié'],termine_atelier:['gray','Terminé']};
  const b = map[s] || ['gray', s];
  return `<span class="badge badge-${b[0]}">${b[1]}</span>`;
}
function dotColor(s) {
  const m = {en_cours:'green',alerte:'amber',planifie:'blue',stable:'purple',termine:'gray'};
  return `<span class="dot dot-${m[s]||'gray'}"></span>`;
}
function themDot(t) {
  const m = {'IA & ML':'green','Cloud & Infra':'blue','Low-code':'purple','Cybersécurité':'amber','Data':'teal'};
  const c = m[t] || 'gray';
  return `<span class="dot dot-${c}"></span>`;
}
function tagBadge(t) {
  const m = {'IA & ML':'green','Cloud & Infra':'blue','Low-code':'purple','Cybersécurité':'amber','Data':'blue'};
  const c = m[t] || 'gray';
  return `<span class="badge badge-${c}">${t}</span>`;
}

// ---- LOAD DATA ----
async function loadAll() {
  const [stats, signaux, ateliers, projets] = await Promise.all([
    fetch('/api/stats').then(r=>r.json()),
    fetch('/api/signaux').then(r=>r.json()),
    fetch('/api/ateliers').then(r=>r.json()),
    fetch('/api/projets').then(r=>r.json()),
  ]);
  renderKPIs(stats);
  renderLastSignaux(signaux);
  renderAlertes(projets);
  renderProg(stats);
  renderSignauxTable(signaux);
  renderAteliersTable(ateliers);
  renderProjetsTable(projets);
}

function renderKPIs(s) {
  document.getElementById('kpi-zone').innerHTML = `
    <div class="kpi"><div class="kpi-label">Signaux captés</div><div class="kpi-value">${s.signaux_total}</div><div class="kpi-sub">ce trimestre</div><span class="badge badge-green">+${s.signaux_partages} partagés</span></div>
    <div class="kpi"><div class="kpi-label">Ateliers</div><div class="kpi-value">${s.ateliers_total}</div><div class="kpi-sub">organisés</div><span class="badge badge-blue">${s.ateliers_planifies} à venir</span></div>
    <div class="kpi"><div class="kpi-label">Participants</div><div class="kpi-value">${s.participants}</div><div class="kpi-sub">touchés YTD</div><span class="badge badge-green">satisfaction ${s.satisfaction}/5</span></div>
    <div class="kpi"><div class="kpi-label">Projets actifs</div><div class="kpi-value">${s.projets_actifs}</div><div class="kpi-sub">accompagnés</div><span class="badge badge-amber">${s.projets_alerte} en alerte</span></div>
  `;
}

function renderLastSignaux(signaux) {
  const last = signaux.slice(0,5);
  document.getElementById('last-signaux').innerHTML = last.map(s => `
    <div style="display:flex;align-items:center;gap:10px;padding:8px 0;border-bottom:1px solid var(--border)">
      ${themDot(s.thematique)}
      <div style="flex:1"><div style="font-size:13px;color:var(--text)">${s.titre}</div><div style="font-size:11px;color:var(--text3)">${s.source} · ${s.date_capture}</div></div>
      ${tagBadge(s.thematique)}
    </div>
  `).join('') + (last.length===0?'<div style="color:var(--text3);font-size:13px;padding:8px 0">Aucun signal.</div>':'');
}

function renderAlertes(projets) {
  const alertes = projets.filter(p=>p.statut==='alerte').slice(0,4);
  document.getElementById('alertes-projets').innerHTML = alertes.map(p => `
    <div style="display:flex;align-items:center;gap:10px;padding:8px 0;border-bottom:1px solid var(--border)">
      <span class="dot dot-amber"></span>
      <div style="flex:1"><div style="font-size:13px;color:var(--text)">${p.nom}</div><div style="font-size:11px;color:var(--text3)">${p.phase} · ${p.direction}</div></div>
      <span class="badge badge-amber">Alerte</span>
    </div>
  `).join('') + (alertes.length===0?'<div style="color:var(--text3);font-size:13px;padding:8px 0">Aucune alerte.</div>':'');
}

function renderProg(s) {
  const total = Math.max(s.projets_actifs + s.projets_termines, 1);
  const sigPct = Math.min(Math.round(s.signaux_total / 0.5), 100);
  const partPct = Math.min(Math.round(s.participants / 2), 100);
  const projPct = Math.round((s.projets_actifs - s.projets_alerte) / total * 100);
  document.getElementById('prog-zone').innerHTML = `
    <div class="prog-row"><div class="prog-label"><span>Signaux captés</span><span>${s.signaux_total}</span></div><div class="prog-bar"><div class="prog-fill" style="width:${sigPct}%;background:var(--accent)"></div></div></div>
    <div class="prog-row"><div class="prog-label"><span>Participants touchés (obj. 200)</span><span>${s.participants} / 200</span></div><div class="prog-bar"><div class="prog-fill" style="width:${partPct}%;background:var(--blue)"></div></div></div>
    <div class="prog-row"><div class="prog-label"><span>Projets sans alerte</span><span>${s.projets_actifs - s.projets_alerte} / ${s.projets_actifs}</span></div><div class="prog-bar"><div class="prog-fill" style="width:${Math.max(projPct,0)}%;background:var(--purple)"></div></div></div>
  `;
}

function renderSignauxTable(signaux) {
  document.getElementById('tbl-signaux').innerHTML = signaux.map(s => `
    <tr>
      <td>${themDot(s.thematique)}</td>
      <td><strong style="font-weight:500">${s.titre}</strong>${s.description?`<div style="font-size:11px;color:var(--text3);margin-top:1px">${s.description.substring(0,60)}…</div>`:''}</td>
      <td>${tagBadge(s.thematique)}</td>
      <td style="color:var(--text2)">${s.source||'—'}</td>
      <td style="color:var(--text2);font-size:12px">${s.date_capture||'—'}</td>
      <td>${s.partage?'<span class="badge badge-green">Oui</span>':'<span class="badge badge-gray">Non</span>'}</td>
      <td><div class="actions">
        <button class="icon-btn" onclick='openModal("signal",${JSON.stringify(s)})'>✏️</button>
        <button class="icon-btn del" onclick="delSignal(${s.id})">🗑</button>
      </div></td>
    </tr>
  `).join('') || '<tr><td colspan="7" style="color:var(--text3);padding:16px">Aucun signal.</td></tr>';
}

function renderAteliersTable(ateliers) {
  document.getElementById('tbl-ateliers').innerHTML = ateliers.map(a => {
    const sc = {planifie:'dot-blue',en_cours:'dot-green',termine:'dot-gray'};
    return `<tr>
      <td><span class="dot ${sc[a.statut]||'dot-gray'}"></span></td>
      <td style="font-weight:500">${a.titre}</td>
      <td style="color:var(--text2)">${a.direction||'—'}</td>
      <td style="color:var(--text2);font-size:12px">${a.date_atelier||'—'}</td>
      <td style="text-align:center">${a.nb_participants||0}</td>
      <td style="text-align:center">${a.satisfaction>0?a.satisfaction+'/5':'—'}</td>
      <td>${badgeStatut(a.statut)}</td>
      <td><div class="actions">
        <button class="icon-btn" onclick='openModal("atelier",${JSON.stringify(a)})'>✏️</button>
        <button class="icon-btn del" onclick="delAtelier(${a.id})">🗑</button>
      </div></td>
    </tr>`;
  }).join('') || '<tr><td colspan="8" style="color:var(--text3);padding:16px">Aucun atelier.</td></tr>';
}

function renderProjetsTable(projets) {
  document.getElementById('tbl-projets').innerHTML = projets.map(p => `
    <tr>
      <td>${dotColor(p.statut)}</td>
      <td><div style="font-weight:500">${p.nom}</div>${p.description?`<div style="font-size:11px;color:var(--text3)">${p.description.substring(0,55)}…</div>`:''}</td>
      <td style="color:var(--text2)">${p.direction||'—'}</td>
      <td><span class="badge badge-gray">${p.phase||'—'}</span></td>
      <td style="color:var(--text2)">${p.sponsor||'—'}</td>
      <td style="text-align:center;color:var(--text2)">${p.equipe_nb} pers.</td>
      <td>${badgeStatut(p.statut)}</td>
      <td><div class="actions">
        <button class="icon-btn" onclick='openModal("projet",${JSON.stringify(p)})'>✏️</button>
        <button class="icon-btn del" onclick="delProjet(${p.id})">🗑</button>
      </div></td>
    </tr>
  `).join('') || '<tr><td colspan="8" style="color:var(--text3);padding:16px">Aucun projet.</td></tr>';
}

// ---- SAVE / DELETE ----
async function saveSignal() {
  const id = document.getElementById('signal-id').value;
  const data = {
    titre: document.getElementById('signal-titre').value,
    thematique: document.getElementById('signal-thematique').value,
    source: document.getElementById('signal-source').value,
    description: document.getElementById('signal-description').value,
    date_capture: document.getElementById('signal-date').value,
    partage: parseInt(document.getElementById('signal-partage').value),
  };
  if (!data.titre) return alert('Le titre est requis.');
  await fetch(id ? `/api/signaux/${id}` : '/api/signaux', {method: id ? 'PUT' : 'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(data)});
  closeModal(); loadAll();
}
async function delSignal(id) {
  if (!confirm('Supprimer ce signal ?')) return;
  await fetch(`/api/signaux/${id}`, {method:'DELETE'});
  loadAll();
}
async function saveAtelier() {
  const id = document.getElementById('atelier-id').value;
  const data = {
    titre: document.getElementById('atelier-titre').value,
    direction: document.getElementById('atelier-direction').value,
    date_atelier: document.getElementById('atelier-date').value,
    nb_participants: parseInt(document.getElementById('atelier-participants').value)||0,
    satisfaction: parseFloat(document.getElementById('atelier-satisfaction').value)||0,
    statut: document.getElementById('atelier-statut').value,
    notes: document.getElementById('atelier-notes').value,
  };
  if (!data.titre) return alert('Le titre est requis.');
  await fetch(id ? `/api/ateliers/${id}` : '/api/ateliers', {method: id ? 'PUT' : 'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(data)});
  closeModal(); loadAll();
}
async function delAtelier(id) {
  if (!confirm('Supprimer cet atelier ?')) return;
  await fetch(`/api/ateliers/${id}`, {method:'DELETE'});
  loadAll();
}
async function saveProjet() {
  const id = document.getElementById('projet-id').value;
  const data = {
    nom: document.getElementById('projet-nom').value,
    direction: document.getElementById('projet-direction').value,
    sponsor: document.getElementById('projet-sponsor').value,
    phase: document.getElementById('projet-phase').value,
    equipe_nb: parseInt(document.getElementById('projet-equipe').value)||1,
    statut: document.getElementById('projet-statut').value,
    description: document.getElementById('projet-description').value,
  };
  if (!data.nom) return alert('Le nom est requis.');
  await fetch(id ? `/api/projets/${id}` : '/api/projets', {method: id ? 'PUT' : 'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(data)});
  closeModal(); loadAll();
}
async function delProjet(id) {
  if (!confirm('Supprimer ce projet ?')) return;
  await fetch(`/api/projets/${id}`, {method:'DELETE'});
  loadAll();
}

// ---- CHARTS ----
let charts = {};
const COLORS_LIGHT = ['#1D9E75','#378ADD','#7F77DD','#BA7517','#D85A30','#5F5E5A'];
const COLORS_DARK  = ['#3db87a','#5a9fe0','#9080e0','#e09030','#e8604a','#9a9890'];

async function loadCharts() {
  const colors = dark ? COLORS_DARK : COLORS_LIGHT;
  const gridColor = dark ? 'rgba(255,255,255,0.07)' : 'rgba(0,0,0,0.07)';
  const textColor = dark ? '#9a9890' : '#6b6a65';
  const defaults = { plugins:{legend:{labels:{color:textColor,font:{family:'DM Sans',size:12}}}}, scales:{x:{ticks:{color:textColor},grid:{color:gridColor}},y:{ticks:{color:textColor},grid:{color:gridColor}}}};

  // Signaux
  const ds = await fetch('/api/charts/signaux_thematiques').then(r=>r.json());
  if (charts.signaux) charts.signaux.destroy();
  charts.signaux = new Chart(document.getElementById('chart-signaux'), {
    type:'doughnut', data:{labels:ds.labels,datasets:[{data:ds.values,backgroundColor:colors,borderWidth:0}]},
    options:{plugins:{legend:{labels:{color:textColor,font:{family:'DM Sans',size:11}}}},cutout:'60%'}
  });

  // Participants
  const dp = await fetch('/api/charts/participants_par_direction').then(r=>r.json());
  if (charts.participants) charts.participants.destroy();
  charts.participants = new Chart(document.getElementById('chart-participants'), {
    type:'bar', data:{labels:dp.labels,datasets:[{data:dp.values,backgroundColor:colors[1],borderRadius:4,borderSkipped:false}]},
    options:{...defaults, plugins:{legend:{display:false}}}
  });

  // Projets
  const dpr = await fetch('/api/charts/projets_statuts').then(r=>r.json());
  if (charts.projets) charts.projets.destroy();
  charts.projets = new Chart(document.getElementById('chart-projets'), {
    type:'doughnut', data:{labels:dpr.labels,datasets:[{data:dpr.values,backgroundColor:colors,borderWidth:0}]},
    options:{plugins:{legend:{labels:{color:textColor,font:{family:'DM Sans',size:11}}}},cutout:'55%'}
  });
}

function updateCharts() {
  if (document.getElementById('sec-stats').classList.contains('active')) loadCharts();
}

// ---- INIT ----
loadAll();
</script>
</body>
</html>"""

@app.route("/")
def index():
    return render_template_string(HTML)

if __name__ == "__main__":
    if "--init-db" in sys.argv:
        init_db()
    else:
        init_db()
        app.run(debug=False, port=5000)
