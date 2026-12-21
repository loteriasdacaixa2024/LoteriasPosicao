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
from config import FLASK_PORT, DB_PATH, MEGA_MIN, MEGA_MAX, MEGA_DRAWS, DEFAULT_PRIZES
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

# Inicializar o banco de dados
def init_db():
    if not os.path.exists(os.path.dirname(DB_PATH)):
        os.makedirs(os.path.dirname(DB_PATH))
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    # Tabela de vencedoras (elite) para Mega-Sena (acertos 5 e 6)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS vencedoras (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            numeros TEXT NOT NULL,
            acertos_5 INTEGER,
            acertos_6 INTEGER,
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


def persist_vencedora(numeros, acertos_5, acertos_6, total_ganho):
    """Grava 5/6 no conferir. Uma linha por combinação; atualiza se já existir."""
    if not numeros or len(numeros) != MEGA_DRAWS:
        return False
    numeros_str = json.dumps(sorted(int(n) for n in numeros))
    conn = sqlite3.connect(DB_PATH, timeout=5)
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM vencedoras WHERE numeros = ?", (numeros_str,))
        row = cursor.fetchone()
        if row:
            cursor.execute(
                "UPDATE vencedoras SET acertos_5 = ?, acertos_6 = ?, total_ganho = ? WHERE id = ?",
                (acertos_5, acertos_6, total_ganho, row[0]),
            )
            print(f"Elite MegaSena atualizada id={row[0]} numeros={numeros_str} 5={acertos_5} 6={acertos_6}")
        else:
            cursor.execute(
                "INSERT INTO vencedoras (numeros, acertos_5, acertos_6, total_ganho) VALUES (?, ?, ?, ?)",
                (numeros_str, acertos_5, acertos_6, total_ganho),
            )
            print(f"Elite MegaSena gravada numeros={numeros_str} 5={acertos_5} 6={acertos_6}")
        conn.commit()
        return True
    finally:
        conn.close()


def run_sync():
    try:
        script_path = os.path.join(os.path.dirname(__file__), 'sync_megasena.py')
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
        'megasena': {
            'min': MEGA_MIN,
            'max': MEGA_MAX,
            'numeros_apostar': MEGA_DRAWS
        }
    })

@app.route('/api/conferir', methods=['POST'])
def conferir():
    data = request.json
    numeros = data.get('numeros', [])
    
    if not numeros or len(numeros) != MEGA_DRAWS:
        return jsonify({'erro': f'Selecione exatamente {MEGA_DRAWS} números.'}), 400
    
    try:
        # Validar range
        for n in numeros:
            if n < MEGA_MIN or n > MEGA_MAX:
                return jsonify({'erro': f'Número {n} fora do intervalo {MEGA_MIN}-{MEGA_MAX}.'}), 400
        
        # Processar conferência
        result = processor.check_bet(numeros)
        if result:
            dist = (result.get('estatisticas') or {}).get('distribuicao_acertos') or {}
            hits5 = _dist_hits(dist, 5)
            hits6 = _dist_hits(dist, 6)
            processados = (result.get('estatisticas') or {}).get('total_sorteios', 0)
            if hits5 or hits6:
                try:
                    ganho = (result.get('estatisticas') or {}).get('total_ganho', 0)
                    result['eliteSaved'] = persist_vencedora(numeros, hits5, hits6, ganho)
                except Exception as save_err:
                    print(f"Erro ao gravar elite no conferir MegaSena: {save_err}")
                    result['eliteSaved'] = False
            else:
                result['eliteSaved'] = False
            print(f"Conferir MegaSena: processados={processados} eliteSaved={result['eliteSaved']} 5={hits5} 6={hits6}")
            return jsonify(result)
        return jsonify({'erro': 'Nenhum dado de sorteio encontrado no banco.'}), 404
        
    except Exception as e:
        print(f"Erro no conferir MegaSena: {e}")
        return jsonify({'erro': str(e)}), 500

@app.route('/api/salvar_vencedora', methods=['POST'])
def salvar_vencedora():
    data = request.json
    numeros = json.dumps(sorted(data.get('numeros', [])))
    acertos_5 = data.get('acertos_5', 0)
    acertos_6 = data.get('acertos_6', 0)
    total_ganho = data.get('total_ganho', 0.0)

    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Verificar se já existe essa aposta
        cursor.execute("SELECT id FROM vencedoras WHERE numeros = ?", (numeros,))
        exists = cursor.fetchone()
        
        if not exists:
            cursor.execute('''
                INSERT INTO vencedoras (numeros, acertos_5, acertos_6, total_ganho)
                VALUES (?, ?, ?, ?)
            ''', (numeros, acertos_5, acertos_6, total_ganho))
            conn.commit()
            msg = "Aposta de ELITE salva com sucesso!"
        else:
            msg = "Aposta de ELITE já estava no histórico."
            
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
                'acertos_5': row['acertos_5'],
                'acertos_6': row['acertos_6'],
                'total_ganho': row['total_ganho'],
                'data': row['data']
            })
        return jsonify(history)
    except Exception as e:
        return jsonify({'erro': str(e)}), 500

@app.route('/api/vencedoras/exportar')
def exportar_vencedoras():
    formato = request.args.get('formato', 'txt')
    min_acertos = request.args.get('min_acertos', '5') # Sena ou Quina

    try:
        conn = sqlite3.connect(DB_PATH)
        query = "SELECT numeros, acertos_5, acertos_6, total_ganho, data FROM vencedoras"
        if min_acertos == '6':
            query += " WHERE acertos_6 > 0"
        query += " ORDER BY total_ganho DESC"
        
        df = pd.read_sql_query(query, conn)
        conn.close()

        if formato == 'txt':
            output = io.StringIO()
            for _, row in df.iterrows():
                nums = format_dezenas(row['numeros'])
                output.write(f"{nums} | Sena: {row['acertos_6']} | Quina: {row['acertos_5']} | Total: R$ {row['total_ganho']:,.2f}\n")
            
            mem = io.BytesIO()
            mem.write(output.getvalue().encode('utf-8'))
            mem.seek(0)
            return send_file(mem, mimetype='text/plain', as_attachment=True, download_name='apostas_elite_megasena.txt')

        elif formato == 'xlsx':
            pairs = []
            for _, row_data in df.iterrows():
                pairs.append((
                    parse_numbers(row_data['numeros']),
                    [row_data['acertos_5'], row_data['acertos_6'], row_data['total_ganho'], row_data['data']],
                ))
            output = xlsx_bytes(
                pairs,
                ["Quina (5)", "Sena (6)", "Total Ganho", "Data Registro"],
                "#209869",
                sheet_name="Elite MegaSena",
                currency_extra={2},
            )
            return send_file(output, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', as_attachment=True, download_name='elite_megasena.xlsx')

    except Exception as e:
        return str(e), 500
    
    return "Formato inválido", 400

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=FLASK_PORT, debug=False, use_reloader=False, threaded=True)
