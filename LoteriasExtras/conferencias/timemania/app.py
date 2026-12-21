from flask import Flask, render_template, jsonify, request, send_file, Response
import os
import threading
import subprocess

import sqlite3
import pandas as pd
import io
import xlsxwriter
from config import FLASK_PORT, DB_PATH, TEAMS
from data_processor import DataProcessor

app = Flask(__name__)

import sys as _sys
_CONF_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _CONF_ROOT not in _sys.path:
    _sys.path.insert(0, _CONF_ROOT)
from remote_wsgi import apply_proxy
apply_proxy(app)
processor = DataProcessor()

def _ensure_cols(cursor, table, specs):
    cursor.execute(f"PRAGMA table_info({table})")
    have = {row[1] for row in cursor.fetchall()}
    for name, decl in specs:
        if name not in have:
            cursor.execute(f"ALTER TABLE {table} ADD COLUMN {name} {decl}")


def init_db():
    if not os.path.exists(os.path.dirname(DB_PATH)):
        os.makedirs(os.path.dirname(DB_PATH))
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS elite_bets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            numeros TEXT,
            time_coracao TEXT,
            hits_label TEXT,
            total_ganho REAL,
            data_salvamento TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    _ensure_cols(cursor, "elite_bets", (
        ("acertos_6", "INTEGER DEFAULT 0"),
        ("acertos_7", "INTEGER DEFAULT 0"),
    ))
    conn.commit()
    conn.close()

init_db()


def persist_elite(numeros, time_coracao, acertos_6, acertos_7, total_ganho):
    """Uma linha por dezenas + time. Atualiza as contagens de 6 e de 7."""
    if not numeros:
        return False
    numeros_str = ",".join(str(int(n)) for n in sorted(int(n) for n in numeros))
    time_coracao = str(time_coracao or "").strip()
    acertos_6 = int(acertos_6 or 0)
    acertos_7 = int(acertos_7 or 0)
    label = f"6: {acertos_6} · 7: {acertos_7}"
    conn = sqlite3.connect(DB_PATH, timeout=5)
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id FROM elite_bets WHERE numeros = ? AND time_coracao = ?",
            (numeros_str, time_coracao),
        )
        row = cursor.fetchone()
        if row:
            cursor.execute(
                """UPDATE elite_bets
                   SET acertos_6 = ?, acertos_7 = ?, hits_label = ?, total_ganho = ?
                   WHERE id = ?""",
                (acertos_6, acertos_7, label, total_ganho, row[0]),
            )
        else:
            cursor.execute(
                """INSERT INTO elite_bets
                   (numeros, time_coracao, hits_label, total_ganho, acertos_6, acertos_7)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (numeros_str, time_coracao, label, total_ganho, acertos_6, acertos_7),
            )
        conn.commit()
        return True
    finally:
        conn.close()


def run_sync():
    try:
        script_path = os.path.join(os.path.dirname(__file__), 'sync_timemania.py')
        if os.path.exists(script_path):
            subprocess.run(['python', script_path], check=False)
    except Exception as e:
        print(f"Erro na sincronização em background: {e}")

@app.route('/')
def index():
    threading.Thread(target=run_sync, daemon=True).start()
    return render_template('index.html', teams=TEAMS)

@app.route('/api/status')
def status():
    return jsonify({"status": "online", "game": "Timemania"})

@app.route('/api/conferir', methods=['POST'])
def conferir():
    data = request.json
    numeros = data.get('numeros', [])
    time_aposta = data.get('time', '')
    
    if len(numeros) != 10: # Timemania seleciona 10 números
        return jsonify({"erro": "Selecione exatamente 10 números."}), 400
        
    processor.load_data()
    results = processor.conferir_aposta(numeros, time_aposta)
    dist = (results.get("estatisticas") or {}).get("distribuicao") or {}
    acertos_6 = int(dist.get("6") or dist.get(6) or 0)
    acertos_7 = int(dist.get("7") or dist.get(7) or 0)
    if acertos_6 or acertos_7:
        try:
            ganho = (results.get("estatisticas") or {}).get("total_ganho", 0)
            results["eliteSaved"] = persist_elite(numeros, time_aposta, acertos_6, acertos_7, ganho)
        except Exception as save_err:
            print(f"Erro ao gravar elite no conferir: {save_err}")
            results["eliteSaved"] = False
    else:
        results["eliteSaved"] = False
    processados = (results.get("estatisticas") or {}).get("total_sorteios", 0)
    print(f"Conferir Timemania: processados={processados} eliteSaved={results['eliteSaved']} 6={acertos_6} 7={acertos_7}")
    return jsonify(results)

@app.route('/api/salvar_elite', methods=['POST'])
def salvar_elite():
    data = request.json or {}
    dist = data.get("acertos") or {}
    acertos_6 = data.get("acertos_6", dist.get("6", 0))
    acertos_7 = data.get("acertos_7", dist.get("7", 0))
    ok = persist_elite(
        data.get("numeros") or [],
        data.get("time", ""),
        acertos_6,
        acertos_7,
        data.get("total_ganho", 0.0),
    )
    if not ok:
        return jsonify({"status": "erro"}), 400
    return jsonify({"status": "sucesso"})

@app.route('/api/historico_elite')
def historico_elite():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT * FROM elite_bets ORDER BY id DESC").fetchall()
    conn.close()
    history = []
    for row in rows:
        nums = [int(n) for n in str(row["numeros"] or "").split(",") if str(n).strip()]
        time_nome = row["time_coracao"] or ""
        history.append({
            "id": row["id"],
            "numeros": nums,
            "time_coracao": time_nome,
            "mes": time_nome,
            "hits_label": row["hits_label"],
            "acertos_6": int(row["acertos_6"] or 0),
            "acertos_7": int(row["acertos_7"] or 0),
            "total_ganho": row["total_ganho"],
        })
    return jsonify(history)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=FLASK_PORT, debug=False, use_reloader=False, threaded=True)
