from flask import Flask, render_template, jsonify, request
import os
import threading
import subprocess

import sqlite3
import pandas as pd
from config import FLASK_PORT, DB_PATH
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


def init_elite():
    if not os.path.exists(os.path.dirname(DB_PATH)):
        os.makedirs(os.path.dirname(DB_PATH))
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS elite_bets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            numeros TEXT,
            hits_s1 TEXT,
            hits_s2 TEXT,
            total_ganho REAL,
            data_salvamento TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    _ensure_cols(cursor, "elite_bets", (
        ("acertos_5_s1", "INTEGER DEFAULT 0"),
        ("acertos_6_s1", "INTEGER DEFAULT 0"),
        ("acertos_5_s2", "INTEGER DEFAULT 0"),
        ("acertos_6_s2", "INTEGER DEFAULT 0"),
    ))
    conn.commit()
    conn.close()


def _faixa_txt(acertos_5, acertos_6):
    return f"5: {int(acertos_5 or 0)} · 6: {int(acertos_6 or 0)}"


def persist_elite(numeros, sorteio, acertos_5, acertos_6, total_ganho):
    """Uma linha por dezenas. Cada sorteio guarda a própria contagem de 5 e de 6."""
    if not numeros:
        return False
    numeros_str = ",".join(str(int(n)) for n in sorted(int(n) for n in numeros))
    sorteio = 2 if int(sorteio or 1) == 2 else 1
    acertos_5 = int(acertos_5 or 0)
    acertos_6 = int(acertos_6 or 0)
    conn = sqlite3.connect(DB_PATH, timeout=5)
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT id, acertos_5_s1, acertos_6_s1, acertos_5_s2, acertos_6_s2 FROM elite_bets WHERE numeros = ?", (numeros_str,))
        row = cursor.fetchone()
        if row:
            s1_5, s1_6, s2_5, s2_6 = [int(v or 0) for v in row[1:]]
            if sorteio == 1:
                s1_5, s1_6 = acertos_5, acertos_6
            else:
                s2_5, s2_6 = acertos_5, acertos_6
            cursor.execute(
                """UPDATE elite_bets
                   SET acertos_5_s1 = ?, acertos_6_s1 = ?, acertos_5_s2 = ?, acertos_6_s2 = ?,
                       hits_s1 = ?, hits_s2 = ?, total_ganho = ?
                   WHERE id = ?""",
                (s1_5, s1_6, s2_5, s2_6, _faixa_txt(s1_5, s1_6), _faixa_txt(s2_5, s2_6), total_ganho, row[0]),
            )
        else:
            s1_5 = acertos_5 if sorteio == 1 else 0
            s1_6 = acertos_6 if sorteio == 1 else 0
            s2_5 = acertos_5 if sorteio == 2 else 0
            s2_6 = acertos_6 if sorteio == 2 else 0
            cursor.execute(
                """INSERT INTO elite_bets
                   (numeros, hits_s1, hits_s2, total_ganho,
                    acertos_5_s1, acertos_6_s1, acertos_5_s2, acertos_6_s2)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (numeros_str, _faixa_txt(s1_5, s1_6), _faixa_txt(s2_5, s2_6), total_ganho,
                 s1_5, s1_6, s2_5, s2_6),
            )
        conn.commit()
        return True
    finally:
        conn.close()

init_elite()


def run_sync():
    try:
        script_path = os.path.join(os.path.dirname(__file__), 'sync_duplasena.py')
        if os.path.exists(script_path):
            subprocess.run(['python', script_path], check=False)
    except Exception as e:
        print(f"Erro na sincronização em background: {e}")

@app.route('/')
def index():
    threading.Thread(target=run_sync, daemon=True).start()
    return render_template('index.html')

@app.route('/api/status')
def status():
    return jsonify({"status": "online", "game": "Dupla Sena"})

@app.route('/api/conferir', methods=['POST'])
def conferir():
    data = request.json
    numeros = data.get('numeros', [])
    sorteio = data.get('sorteio', 1) # 1 ou 2
    
    if len(numeros) < 6:
        return jsonify({"erro": "Selecione pelo menos 6 números."}), 400
        
    processor.load_data()
    results = processor.check_bets(numeros, sorteio)
    dist = (results.get("estatisticas") or {}).get("distribuicao") or {}
    acertos_5 = int(dist.get("5") or dist.get(5) or 0)
    acertos_6 = int(dist.get("6") or dist.get(6) or 0)
    if acertos_5 or acertos_6:
        try:
            ganho = (results.get("estatisticas") or {}).get("total_ganho", 0)
            results["eliteSaved"] = persist_elite(numeros, sorteio, acertos_5, acertos_6, ganho)
        except Exception as save_err:
            print(f"Erro ao gravar elite no conferir: {save_err}")
            results["eliteSaved"] = False
    else:
        results["eliteSaved"] = False
    processados = (results.get("estatisticas") or {}).get("total_sorteios", 0)
    print(f"Conferir DuplaSena: processados={processados} eliteSaved={results['eliteSaved']} 5={acertos_5} 6={acertos_6}")
    return jsonify(results)

@app.route('/api/elite/salvar', methods=['POST'])
def salvar_elite():
    data = request.json or {}
    ok = persist_elite(
        data.get("numeros") or [],
        data.get("sorteio", 1),
        data.get("acertos_5", 0),
        data.get("acertos_6", 0),
        data.get("total", data.get("total_ganho", 0.0)),
    )
    if not ok:
        return jsonify({"status": "erro"}), 400
    return jsonify({"status": "ok"})

@app.route('/api/elite/historico')
def historico_elite():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT * FROM elite_bets ORDER BY id DESC").fetchall()
    conn.close()
    history = []
    for row in rows:
        nums = [int(n) for n in str(row["numeros"] or "").split(",") if str(n).strip()]
        s1_5 = int(row["acertos_5_s1"] or 0)
        s1_6 = int(row["acertos_6_s1"] or 0)
        s2_5 = int(row["acertos_5_s2"] or 0)
        s2_6 = int(row["acertos_6_s2"] or 0)
        history.append({
            "id": row["id"],
            "numeros": nums,
            "acertos_5_s1": s1_5,
            "acertos_6_s1": s1_6,
            "acertos_5_s2": s2_5,
            "acertos_6_s2": s2_6,
            "hits_s1": row["hits_s1"] or _faixa_txt(s1_5, s1_6),
            "hits_s2": row["hits_s2"] or _faixa_txt(s2_5, s2_6),
            "total_ganho": row["total_ganho"],
        })
    return jsonify(history)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=FLASK_PORT, debug=False, use_reloader=False, threaded=True)
