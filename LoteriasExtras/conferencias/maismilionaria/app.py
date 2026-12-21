from flask import Flask, render_template, jsonify, request, send_file, Response
import os
import threading
import subprocess

import sqlite3
import pandas as pd
from datetime import datetime
import io
import xlsxwriter
from config import FLASK_PORT, DB_PATH, MILIONARIA_MIN, MILIONARIA_MAX, MILIONARIA_DRAWS, TREVO_MIN, TREVO_MAX, TREVO_DRAWS
from data_processor import DataProcessor

app = Flask(__name__)

import sys as _sys
_CONF_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _CONF_ROOT not in _sys.path:
    _sys.path.insert(0, _CONF_ROOT)
from remote_wsgi import apply_proxy
from export_format import format_dezenas, parse_numbers, xlsx_bytes, pad2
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
            trevos TEXT,
            hits_label TEXT,
            total_ganho REAL,
            data_salvamento TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    _ensure_cols(cursor, "elite_bets", (
        ("acertos_6mais1", "INTEGER DEFAULT 0"),
        ("acertos_6mais2", "INTEGER DEFAULT 0"),
    ))
    conn.commit()
    conn.close()


def _trevo_marca(trevos):
    return " ".join(str(int(t)).zfill(2) for t in sorted(int(t) for t in trevos))


def persist_elite(numeros, trevos, acertos_6mais1, acertos_6mais2, total_ganho):
    """Uma linha por dezenas + trevos. Guarda quantas vezes fez 6+1 e quantas fez 6+2."""
    if not numeros or not trevos:
        return False
    numeros_str = ",".join(str(int(n)) for n in sorted(int(n) for n in numeros))
    trevos_str = ",".join(str(int(t)) for t in sorted(int(t) for t in trevos))
    acertos_6mais1 = int(acertos_6mais1 or 0)
    acertos_6mais2 = int(acertos_6mais2 or 0)
    label = f"6+1: {acertos_6mais1} · 6+2: {acertos_6mais2}"
    conn = sqlite3.connect(DB_PATH, timeout=5)
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id FROM elite_bets WHERE numeros = ? AND trevos = ?",
            (numeros_str, trevos_str),
        )
        row = cursor.fetchone()
        if row:
            cursor.execute(
                """UPDATE elite_bets
                   SET acertos_6mais1 = ?, acertos_6mais2 = ?, hits_label = ?, total_ganho = ?
                   WHERE id = ?""",
                (acertos_6mais1, acertos_6mais2, label, total_ganho, row[0]),
            )
        else:
            cursor.execute(
                """INSERT INTO elite_bets
                   (numeros, trevos, hits_label, total_ganho, acertos_6mais1, acertos_6mais2)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (numeros_str, trevos_str, label, total_ganho, acertos_6mais1, acertos_6mais2),
            )
        conn.commit()
        return True
    finally:
        conn.close()

init_db()


def run_sync():
    try:
        script_path = os.path.join(os.path.dirname(__file__), 'sync_maismilionaria.py')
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
    return jsonify({
        "status": "online",
        "game": "Mais Milionária",
        "config": {
            "numeros": MILIONARIA_DRAWS,
            "trevos": TREVO_DRAWS
        }
    })

@app.route('/api/conferir', methods=['POST'])
def conferir():
    data = request.json
    numeros = data.get('numeros', [])
    trevos = data.get('trevos', [])
    
    if len(numeros) != MILIONARIA_DRAWS or len(trevos) != TREVO_DRAWS:
        return jsonify({"erro": f"Selecione {MILIONARIA_DRAWS} números e {TREVO_DRAWS} trevos."}), 400
        
    processor.load_data()
    results = processor.conferir_aposta(numeros, trevos)
    dist = (results.get("estatisticas") or {}).get("distribuicao_acertos") or {}
    acertos_6mais1 = int(dist.get("6+1") or 0)
    acertos_6mais2 = int(dist.get("6+2") or 0)
    processados = (results.get("estatisticas") or {}).get("total_sorteios") or (results.get("estatisticas") or {}).get("total_concursos") or 0
    if acertos_6mais1 or acertos_6mais2:
        try:
            ganho = (results.get("estatisticas") or {}).get("total_ganho", 0)
            results["eliteSaved"] = persist_elite(numeros, trevos, acertos_6mais1, acertos_6mais2, ganho)
            print(f"Elite MaisMilionaria gravada 6+1={acertos_6mais1} 6+2={acertos_6mais2} ok={results['eliteSaved']}")
        except Exception as save_err:
            print(f"Erro ao gravar elite no conferir: {save_err}")
            results["eliteSaved"] = False
    else:
        results["eliteSaved"] = False
    print(f"Conferir MaisMilionaria: processados={processados} eliteSaved={results['eliteSaved']} 6+1={acertos_6mais1} 6+2={acertos_6mais2}")
    return jsonify(results)

@app.route('/api/salvar_elite', methods=['POST'])
def salvar_elite():
    data = request.json or {}
    ok = persist_elite(
        data.get("numeros") or [],
        data.get("trevos") or [],
        data.get("acertos_6mais1", 0),
        data.get("acertos_6mais2", 0),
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
        trevos = [int(t) for t in str(row["trevos"] or "").split(",") if str(t).strip()]
        c1 = int(row["acertos_6mais1"] or 0)
        c2 = int(row["acertos_6mais2"] or 0)
        history.append({
            "numeros": nums,
            "trevos": trevos,
            "mes": _trevo_marca(trevos) if trevos else "",
            "hits_label": row["hits_label"] or f"6+1: {c1} · 6+2: {c2}",
            "acertos_6+1": c1,
            "acertos_6+2": c2,
            "total_ganho": row["total_ganho"],
        })
    return jsonify(history)

@app.route('/api/elite/exportar')
def exportar():
    formato = request.args.get('formato', 'txt')
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query("SELECT numeros, trevos, hits_label, total_ganho FROM elite_bets", conn)
    conn.close()
    
    if formato == 'xlsx':
        pairs = []
        for _, row in df.iterrows():
            trevos = [pad2(n) for n in parse_numbers(row['trevos'])]
            while len(trevos) < 2:
                trevos.append("")
            pairs.append((
                parse_numbers(row['numeros']),
                trevos + [row['hits_label'], row['total_ganho']],
            ))
        output = xlsx_bytes(
            pairs,
            ["Trevo 1", "Trevo 2", "Faixa", "Total Ganho"],
            "#2E3192",
            sheet_name="Elite",
            currency_extra={3},
        )
        return send_file(output, as_attachment=True, download_name="mais-milionaria_elite.xlsx")
    elif formato == 'html':
        html_content = """
            <html><head><meta charset="UTF-8"><title>LotoCheck - Elite +Milionária</title>
            <style>body{font-family:sans-serif;padding:20px;} table{width:100%;border-collapse:collapse;margin-top:20px;}
            th,td{border:1px solid #ddd;padding:12px;text-align:left;} th{background-color:#2E3192;color:white;}
            .numbers{font-family:monospace;font-weight:bold;color:#2E3192;}</style></head>
            <body><h1>💎 LotoCheck - +Milionária Elite</h1>
            <table><thead><tr><th>Dezenas</th><th>Trevos</th><th>Faixa</th><th>Total Ganho</th></tr></thead><tbody>
            """
        for _, row in df.iterrows():
            nums = format_dezenas(row['numeros'])
            trevos = format_dezenas(row['trevos'])
            html_content += f"<tr><td class='numbers'>{nums}</td><td class='numbers'>{trevos}</td><td>{row['hits_label']}</td><td>R$ {row['total_ganho']:.2f}</td></tr>"
        html_content += "</tbody></table></body></html>"
        return Response(html_content, mimetype="text/html", headers={"Content-disposition": "attachment; filename=mais-milionaria_elite.html"})
    else:
        content = "MAIS MILIONÁRIA - JOGOS DE ELITE\n" + "="*40 + "\n"
        for _, row in df.iterrows():
            nums = format_dezenas(row['numeros'])
            trevos = format_dezenas(row['trevos'])
            content += f"Números: {nums} | Trevos: {trevos} | Faixa: {row['hits_label']} | Ganho: R$ {row['total_ganho']:,.2f}\n"
        return Response(content, mimetype="text/plain", headers={"Content-disposition": "attachment; filename=mais-milionaria_elite.txt"})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=FLASK_PORT, debug=False, use_reloader=False, threaded=True)
