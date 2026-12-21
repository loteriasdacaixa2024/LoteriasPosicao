"""
LotoCheck - Aplicação de Conferência de Apostas da Super Sete
Servidor Flask principal
"""

import sqlite3
import json
import io
import os
import threading
import subprocess

import xlsxwriter
import config
from data_processor import processor
from datetime import datetime
from flask import Flask, render_template, jsonify, request, send_file, Response

app = Flask(__name__,
            template_folder='templates',
            static_folder='static')


import sys as _sys
_CONF_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _CONF_ROOT not in _sys.path:
    _sys.path.insert(0, _CONF_ROOT)
from remote_wsgi import apply_proxy
from export_format import parse_numbers, xlsx_bytes
apply_proxy(app)
DB_PATH = 'data/super7.db'

def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    # Tabela de vencedoras (Apostas Elite)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS vencedoras (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            numeros TEXT NOT NULL,
            acertos_6 INTEGER DEFAULT 0,
            acertos_7 INTEGER DEFAULT 0,
            total_ganho REAL DEFAULT 0,
            data_registro DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

init_db()

# Aposta padrão: um número por coluna (0-9) nas 7 colunas
DEFAULT_BET = [[5], [0], [2], [3], [9], [8], [1]]


def format_colunas(raw, sep=" "):
    """Super Sete: cada coluna é um dígito de 0 a 9, na ordem original."""
    return sep.join(str(int(n)) for n in parse_numbers(raw))


def run_sync():
    try:
        script_path = os.path.join(os.path.dirname(__file__), 'sync_super7.py')
        if os.path.exists(script_path):
            subprocess.run(['python', script_path], check=False)
    except Exception as e:
        print(f"Erro na sincronização em background: {e}")

@app.route('/')
def index():
    threading.Thread(target=run_sync, daemon=True).start()
    return render_template('index.html', bet=DEFAULT_BET)

@app.route('/api/conferir', methods=['POST'])
def conferir_aposta():
    try:
        data = request.get_json()
        bet_columns = data.get('numeros', DEFAULT_BET)

        # Validar entrada: 7 colunas
        if len(bet_columns) != 7:
            return jsonify({'erro': 'A aposta deve conter 7 colunas'}), 400

        for col in bet_columns:
            if not all(0 <= n <= 9 for n in col):
                return jsonify({'erro': 'Os números devem estar entre 0 e 9'}), 400

        # Carregar dados
        sorteios = processor.load_draws()
        if not sorteios:
            return jsonify({'erro': 'Nenhum sorteio encontrado no banco de dados'}), 400

        # Processar
        resultado = processor.check_bet(bet_columns, sorteios)

        # Inserção automática de acertos 6 e 7
        dist = (resultado.get('estatisticas') or {}).get('distribuicao_acertos') or {}
        total_acertos_6 = int(dist.get(6) or dist.get('6') or 0)
        total_acertos_7 = int(dist.get(7) or dist.get('7') or 0)
        processados = (resultado.get('estatisticas') or {}).get('total_sorteios', 0)

        if total_acertos_6 > 0 or total_acertos_7 > 0:
            resultado['eliteSaved'] = salvar_elite_auto(
                bet_columns, total_acertos_6, total_acertos_7, resultado['estatisticas']['total_ganho']
            )
        else:
            resultado['eliteSaved'] = False
        print(f"Conferir SuperSete: processados={processados} eliteSaved={resultado['eliteSaved']} 6={total_acertos_6} 7={total_acertos_7}")
        return jsonify(resultado)

    except Exception as e:
        print(f"Erro no conferir SuperSete: {e}")
        return jsonify({'erro': f'Erro ao processar: {str(e)}'}), 500

def salvar_elite_auto(bet_columns, acertos_6, acertos_7, total_ganho):
    """Salva automaticamente apostas de elite"""
    try:
        # Converter bet_columns [[5],[0],...] -> "5;0;..."
        numeros_str = ';'.join([','.join(map(str, sorted(col))) for col in bet_columns])

        conn = sqlite3.connect(DB_PATH, timeout=5)
        cursor = conn.cursor()

        cursor.execute("SELECT id FROM vencedoras WHERE numeros = ?", (numeros_str,))
        row = cursor.fetchone()
        if row:
            cursor.execute(
                "UPDATE vencedoras SET acertos_6 = ?, acertos_7 = ?, total_ganho = ? WHERE id = ?",
                (acertos_6, acertos_7, total_ganho, row[0]),
            )
            print(f"Elite SuperSete atualizada id={row[0]} 6={acertos_6} 7={acertos_7}")
        else:
            cursor.execute('''
                INSERT INTO vencedoras (numeros, acertos_6, acertos_7, total_ganho)
                VALUES (?, ?, ?, ?)
            ''', (numeros_str, acertos_6, acertos_7, total_ganho))
            print(f"Elite SuperSete gravada 6={acertos_6} 7={acertos_7}")
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Erro ao gravar elite SuperSete: {e}")
        return False

@app.route('/api/historico_vencedoras', methods=['GET'])
def get_historico():
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM vencedoras ORDER BY data_registro DESC")
        rows = cursor.fetchall()
        
        historico = []
        for row in rows:
            # Converter "5;0;2..." -> [[5], [0], [2], ...]
            colunas_str = row['numeros'].split(';')
            colunas_int = [[int(n) for n in col.split(',')] for col in colunas_str]
            
            historico.append({
                'id': row['id'],
                'numeros': colunas_int,
                'acertos_6': row['acertos_6'],
                'acertos_7': row['acertos_7'],
                'total_ganho': row['total_ganho'],
                'data': row['data_registro']
            })
        conn.close()
        return jsonify(historico)
    except Exception as e:
        return jsonify({'erro': str(e)}), 500

@app.route('/api/status', methods=['GET'])
def status():
    """Retorna o status da aplicação para o dashboard"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM sorteios")
        total_sorteios = cursor.fetchone()[0]
        conn.close()
        
        return jsonify({
            'status': 'online',
            'total_registros': f'{total_sorteios} concursos',
            'modalidade': 'super7',
            'config': {
                'colunas': config.SUPER7_COLUMNS,
                'min': config.SUPER7_MIN,
                'max': config.SUPER7_MAX
            }
        })
    except:
        return jsonify({'status': 'online', 'total_registros': 'Ativo'})

@app.route('/api/vencedoras/exportar', methods=['GET'])
def exportar_vencedoras():
    try:
        formato = request.args.get('formato', 'txt').lower()
        min_acertos = request.args.get('min_acertos', '6')
        
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        if min_acertos == '7':
            cursor.execute("SELECT * FROM vencedoras WHERE acertos_7 > 0 ORDER BY data_registro DESC")
        else:
            cursor.execute("SELECT * FROM vencedoras WHERE acertos_6 > 0 OR acertos_7 > 0 ORDER BY data_registro DESC")
            
        rows = cursor.fetchall()
        conn.close()

        if not rows:
            return "Nenhum dado encontrado.", 404

        filename_prefix = f"supersete_elite_{min_acertos}_acertos_{datetime.now().strftime('%Y%m%d_%H%M')}"

        if formato == 'txt':
            output = ""
            for row in rows:
                output += format_colunas(row['numeros'], sep=" | ") + "\n"
            return Response(output, mimetype="text/plain", headers={"Content-Disposition": f"attachment;filename={filename_prefix}.txt"})

        elif formato == 'html':
            html_content = f"""
            <html><head><meta charset="UTF-8"><title>LotoCheck - Elite Super Sete</title>
            <style>body{{font-family:sans-serif;padding:20px;}} table{{width:100%;border-collapse:collapse;margin-top:20px;}}
            th,td{{border:1px solid #ddd;padding:12px;text-align:left;}} th{{background-color:#A9CF46;color:#333;}}
            .numbers{{font-family:monospace;font-weight:bold;color:#5a7a12;}}</style></head>
            <body><h1>💎 LotoCheck - Super Sete Elite</h1>
            <table><thead><tr><th>Dezenas</th><th>6 Pts</th><th>7 Pts</th><th>Total Ganho</th><th>Data Registro</th></tr></thead><tbody>
            """
            for row in rows:
                nums = format_colunas(row['numeros'], sep=" | ")
                html_content += f"<tr><td class='numbers'>{nums}</td><td>{row['acertos_6']}</td><td>{row['acertos_7']}</td><td>R$ {row['total_ganho']:.2f}</td><td>{row['data_registro']}</td></tr>"
            html_content += "</tbody></table></body></html>"
            return Response(html_content, mimetype="text/html", headers={"Content-Disposition": f"attachment;filename={filename_prefix}.html"})

        elif formato == 'xlsx':
            pairs = []
            for row_data in rows:
                pairs.append((
                    parse_numbers(row_data['numeros']),
                    [row_data['acertos_6'], row_data['acertos_7'], row_data['total_ganho'], row_data['data_registro']],
                ))
            output = xlsx_bytes(
                pairs,
                ["Acertos 6", "Acertos 7", "Total Ganho", "Data"],
                "#A9CF46",
                sheet_name="Elite Super7",
                currency_extra={2},
            )
            return send_file(output, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", as_attachment=True, download_name=f"{filename_prefix}.xlsx")

        return jsonify({'erro': 'Formato inválido'}), 400
    except Exception as e:
        return jsonify({'erro': str(e)}), 500

if __name__ == '__main__':
    print(f"LOTOCHECK - Super Sete iniciado em http://localhost:{config.FLASK_PORT}")
    app.run(
        host=config.FLASK_HOST,
        port=config.FLASK_PORT,
        debug=False,
        use_reloader=False,
        threaded=True,
    )
