from flask import Flask, render_template, request, jsonify, send_file
import sqlite3
import pandas as pd
import os
import threading
import subprocess

import json
from datetime import datetime
import io
import xlsxwriter
from config import FLASK_PORT, DB_PATH, LOTOMANIA_MIN, LOTOMANIA_MAX, LOTOMANIA_DRAWS, LOTOMANIA_BET_SIZE, DEFAULT_PRIZES
from data_processor import DataProcessor

app = Flask(__name__)

import sys as _sys
_CONF_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _CONF_ROOT not in _sys.path:
    _sys.path.insert(0, _CONF_ROOT)
from remote_wsgi import apply_proxy
from export_format import format_dezenas, parse_numbers, xlsx_bytes
apply_proxy(app)
processor = DataProcessor()

def init_db():
    if not os.path.exists(os.path.dirname(DB_PATH)):
        os.makedirs(os.path.dirname(DB_PATH))
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    # Tabela vencedoras (elite) para Lotomania (acertos 0, 19 e 20)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS vencedoras (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            numeros TEXT NOT NULL,
            acertos_19 INTEGER,
            acertos_20 INTEGER,
            acertos_0 INTEGER,
            total_ganho REAL,
            data TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

init_db()


def _dist_hits(dist, key):
    if not dist:
        return 0
    return int(dist.get(key) or dist.get(str(key)) or 0)


def persist_vencedora(numeros, acertos_19, acertos_20, acertos_0, total_ganho):
    """Grava 19/20 no conferir. Uma linha por combinação; atualiza se já existir."""
    if not numeros or len(numeros) != LOTOMANIA_BET_SIZE:
        return False
    numeros_str = json.dumps(sorted(int(n) for n in numeros))
    conn = sqlite3.connect(DB_PATH, timeout=5)
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM vencedoras WHERE numeros = ?", (numeros_str,))
        row = cursor.fetchone()
        if row:
            cursor.execute(
                "UPDATE vencedoras SET acertos_19 = ?, acertos_20 = ?, acertos_0 = ?, total_ganho = ? WHERE id = ?",
                (acertos_19, acertos_20, acertos_0, total_ganho, row[0]),
            )
            print(f"Elite Lotomania atualizada id={row[0]} 19={acertos_19} 20={acertos_20}")
        else:
            cursor.execute(
                "INSERT INTO vencedoras (numeros, acertos_19, acertos_20, acertos_0, total_ganho) VALUES (?, ?, ?, ?, ?)",
                (numeros_str, acertos_19, acertos_20, acertos_0, total_ganho),
            )
            print(f"Elite Lotomania gravada 19={acertos_19} 20={acertos_20}")
        conn.commit()
        return True
    finally:
        conn.close()


def run_sync():
    try:
        script_path = os.path.join(os.path.dirname(__file__), 'sync_lotomania.py')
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
        'status': 'online',
        'lotomania': {
            'min': LOTOMANIA_MIN,
            'max': LOTOMANIA_MAX,
            'numeros_apostar': LOTOMANIA_BET_SIZE
        }
    })

@app.route('/api/conferir', methods=['POST'])
def conferir():
    data = request.json
    numeros = data.get('numeros', [])
    
    if not numeros or len(numeros) != LOTOMANIA_BET_SIZE:
        return jsonify({'erro': f'Selecione exatamente {LOTOMANIA_BET_SIZE} números.'}), 400
    
    try:
        for n in numeros:
            if n < LOTOMANIA_MIN or n > LOTOMANIA_MAX:
                return jsonify({'erro': f'Número {n} fora do intervalo {LOTOMANIA_MIN}-{LOTOMANIA_MAX}.'}), 400
        
        result = processor.check_bet(numeros)
        if result:
            dist = (result.get('estatisticas') or {}).get('distribuicao_acertos') or {}
            hits19 = _dist_hits(dist, 19)
            hits20 = _dist_hits(dist, 20)
            hits0 = _dist_hits(dist, 0)
            processados = (result.get('estatisticas') or {}).get('total_sorteios', 0)
            if hits19 or hits20:
                try:
                    ganho = (result.get('estatisticas') or {}).get('total_ganho', 0)
                    result['eliteSaved'] = persist_vencedora(numeros, hits19, hits20, hits0, ganho)
                except Exception as save_err:
                    print(f"Erro ao gravar elite no conferir Lotomania: {save_err}")
                    result['eliteSaved'] = False
            else:
                result['eliteSaved'] = False
            print(f"Conferir Lotomania: processados={processados} eliteSaved={result['eliteSaved']} 19={hits19} 20={hits20}")
            return jsonify(result)
        return jsonify({'erro': 'Nenhum dado de sorteio encontrado.'}), 404
    except Exception as e:
        print(f"Erro no conferir Lotomania: {e}")
        return jsonify({'erro': str(e)}), 500

@app.route('/api/salvar_vencedora', methods=['POST'])
def salvar_vencedora():
    data = request.json
    numeros = json.dumps(sorted(data.get('numeros', [])))
    acertos_19 = data.get('acertos_19', 0)
    acertos_20 = data.get('acertos_20', 0)
    acertos_0 = data.get('acertos_0', 0)
    total_ganho = data.get('total_ganho', 0.0)

    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM vencedoras WHERE numeros = ?", (numeros,))
        exists = cursor.fetchone()
        
        if not exists:
            cursor.execute('''
                INSERT INTO vencedoras (numeros, acertos_19, acertos_20, acertos_0, total_ganho)
                VALUES (?, ?, ?, ?, ?)
            ''', (numeros, acertos_19, acertos_20, acertos_0, total_ganho))
            conn.commit()
            msg = "Aposta de ELITE salva!"
        else:
            msg = "Aposta de ELITE já no histórico."
        conn.close()
        return jsonify({'status': 'sucesso', 'msg': msg})
    except Exception as e:
        return jsonify({'erro': str(e)}), 500

@app.route('/api/historico_vencedoras')
def historico_vencedoras():
    try:
        conn = sqlite3.connect(DB_PATH)
        df = pd.read_sql_query("SELECT * FROM vencedoras ORDER BY data DESC", conn)
        conn.close()
        
        history = []
        for _, row in df.iterrows():
            history.append({
                'id': row['id'],
                'numeros': json.loads(row['numeros']),
                'acertos_19': row['acertos_19'],
                'acertos_20': row['acertos_20'],
                'acertos_0': row['acertos_0'],
                'total_ganho': row['total_ganho'],
                'data': row['data']
            })
        return jsonify(history)
    except Exception as e:
        return jsonify({'erro': str(e)}), 500

@app.route('/api/vencedoras/exportar')
def exportar_vencedoras():
    formato = request.args.get('formato', 'txt')
    min_acertos = request.args.get('min_acertos', '19')

    try:
        conn = sqlite3.connect(DB_PATH)
        query = "SELECT * FROM vencedoras"
        if min_acertos == '20':
            query += " WHERE acertos_20 > 0"
        elif min_acertos == '0':
            query += " WHERE acertos_0 > 0"
        query += " ORDER BY total_ganho DESC"
        
        df = pd.read_sql_query(query, conn)
        conn.close()

        if formato == 'txt':
            output = io.StringIO()
            for _, row in df.iterrows():
                nums = format_dezenas(row['numeros'])
                output.write(f"{nums} | 20P: {row['acertos_20']} | 19P: {row['acertos_19']} | 0P: {row['acertos_0']} | R$ {row['total_ganho']:,.2f}\n")
            mem = io.BytesIO()
            mem.write(output.getvalue().encode('utf-8'))
            mem.seek(0)
            return send_file(mem, mimetype='text/plain', as_attachment=True, download_name='elite_lotomania.txt')

        elif formato == 'xlsx':
            pairs = []
            for _, row_data in df.iterrows():
                pairs.append((
                    parse_numbers(row_data['numeros']),
                    [row_data['acertos_19'], row_data['acertos_20'], row_data['acertos_0'], row_data['total_ganho'], row_data['data']],
                ))
            output = xlsx_bytes(
                pairs,
                ["19 Pontos", "20 Pontos", "0 Pontos", "Total Ganho", "Data"],
                "#F78100",
                sheet_name="Elite Lotomania",
                currency_extra={3},
            )
            return send_file(output, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', as_attachment=True, download_name='elite_lotomania.xlsx')
    except Exception as e:
        return str(e), 500
    
    return "Erro", 400

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=FLASK_PORT, debug=False, use_reloader=False, threaded=True)
