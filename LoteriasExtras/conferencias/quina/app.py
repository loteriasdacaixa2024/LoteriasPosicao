"""
LotoCheck - Aplicação de Conferência de Apostas da Quina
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
from config import FLASK_PORT, DB_PATH, QUINA_MIN, QUINA_MAX, QUINA_DRAWS, DEFAULT_PRIZES

from data_processor import QuinaDataProcessor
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
from export_format import format_dezenas, parse_numbers, xlsx_bytes
apply_proxy(app)
# Configuração do Banco de Dados
# DB_PATH é importado de config.py

# Instanciar o processador de dados
processor = QuinaDataProcessor()

def init_db():
    """Inicializa o banco de dados se não existir"""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS vencedoras (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            numeros TEXT NOT NULL,
            acertos_4 INTEGER DEFAULT 0,
            acertos_5 INTEGER DEFAULT 0,
            total_ganho REAL DEFAULT 0,
            data_registro DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()


init_db()

# Configuração da aposta padrão do usuário (Exemplo Quina com 5 números)
DEFAULT_BET = [5, 12, 23, 44, 60]


def _dist_hits(dist, key):
    if not dist:
        return 0
    return int(dist.get(key) or dist.get(str(key)) or 0)


def persist_vencedora(numeros, acertos_4, acertos_5, total_ganho):
    """Grava Quadra/Quina no conferir. Uma linha por combinação; atualiza se já existir."""
    if not numeros or len(numeros) != 5:
        return False
    numeros_str = ','.join(map(str, sorted(int(n) for n in numeros)))
    conn = sqlite3.connect(DB_PATH, timeout=5)
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM vencedoras WHERE numeros = ?", (numeros_str,))
        row = cursor.fetchone()
        if row:
            cursor.execute(
                "UPDATE vencedoras SET acertos_4 = ?, acertos_5 = ?, total_ganho = ? WHERE id = ?",
                (acertos_4, acertos_5, total_ganho, row[0]),
            )
            print(f"Elite Quina atualizada id={row[0]} numeros={numeros_str} 4={acertos_4} 5={acertos_5}")
        else:
            cursor.execute(
                "INSERT INTO vencedoras (numeros, acertos_4, acertos_5, total_ganho) VALUES (?, ?, ?, ?)",
                (numeros_str, acertos_4, acertos_5, total_ganho),
            )
            print(f"Elite Quina gravada numeros={numeros_str} 4={acertos_4} 5={acertos_5}")
        conn.commit()
        return True
    finally:
        conn.close()



def run_sync():
    try:
        script_path = os.path.join(os.path.dirname(__file__), 'sync_quina.py')
        if os.path.exists(script_path):
            subprocess.run(['python', script_path], check=False)
    except Exception as e:
        print(f"Erro na sincronização em background: {e}")

@app.route('/')
def index():
    threading.Thread(target=run_sync, daemon=True).start()
    """Página principal da aplicação"""
    return render_template('index.html', bet=DEFAULT_BET)


@app.route('/api/conferir', methods=['POST'])
def conferir_aposta():
    """
    API para processar a conferência da aposta
    """
    try:
        data = request.get_json()
        bet_numbers = data.get('numeros', DEFAULT_BET)

        # Validar entrada (Quina: 5 números)
        if len(bet_numbers) != 5:
            return jsonify({
                'erro': 'A aposta deve conter exatamente 5 números'
            }), 400

        if not all(1 <= int(n) <= 80 for n in bet_numbers):
            return jsonify({
                'erro': 'Os números devem estar entre 1 e 80'
            }), 400

        # Carregar dados dos sorteios
        sorteios = processor.load_draws()

        # Processar a aposta
        resultado = processor.check_bet([int(n) for n in bet_numbers], sorteios)
        dist = (resultado.get('estatisticas') or {}).get('distribuicao_acertos') or {}
        hits4 = _dist_hits(dist, 4)
        hits5 = _dist_hits(dist, 5)
        processados = (resultado.get('estatisticas') or {}).get('total_sorteios', 0)
        if hits4 or hits5:
            try:
                ganho = (resultado.get('estatisticas') or {}).get('total_ganho', 0)
                resultado['eliteSaved'] = persist_vencedora(bet_numbers, hits4, hits5, ganho)
            except Exception as save_err:
                print(f"Erro ao gravar elite no conferir Quina: {save_err}")
                resultado['eliteSaved'] = False
        else:
            resultado['eliteSaved'] = False
        print(f"Conferir Quina: processados={processados} eliteSaved={resultado['eliteSaved']} 4={hits4} 5={hits5}")
        return jsonify(resultado)

    except Exception as e:
        print(f"Erro no conferir Quina: {e}")
        return jsonify({
            'erro': f'Erro ao processar solicitação: {str(e)}'
        }), 500


@app.route('/api/sorteios', methods=['GET'])
def get_sorteios():
    """
    API para obter lista de sorteios disponíveis
    """
    try:
        sorteios = processor.load_draws()
        return jsonify({
            'total': len(sorteios),
            'sorteios': sorteios
        })
    except Exception as e:
        return jsonify({
            'erro': str(e)
        }), 500


@app.route('/api/status', methods=['GET'])
def status():
    """
    API de status da aplicação
    """
    return jsonify({
        'status': 'online',
        'versao': '1.0.0',
        'quina': {
            'min': QUINA_MIN,
            'max': QUINA_MAX,
            'numeros_apostar': QUINA_DRAWS
        }
    })


@app.route('/api/salvar_vencedora', methods=['POST'])
def salvar_vencedora():
    """
    Salva uma aposta de Quadra ou Quina no banco de dados
    """
    try:
        data = request.get_json()
        numeros = data.get('numeros')
        acertos_4 = data.get('acertos_4', 0)
        acertos_5 = data.get('acertos_5', 0)
        total_ganho = data.get('total_ganho', 0)

        # Validar
        if not numeros or len(numeros) != 5:
            return jsonify({'erro': 'Dados inválidos'}), 400

        numeros_str = ','.join(map(str, sorted(numeros)))

        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute("SELECT id FROM vencedoras WHERE numeros = ?", (numeros_str,))
        if cursor.fetchone():
            conn.close()
            return jsonify({'status': 'existente', 'msg': 'Esta aposta já está no seu histórico de elite.'})

        cursor.execute('''
            INSERT INTO vencedoras (numeros, acertos_4, acertos_5, total_ganho)
            VALUES (?, ?, ?, ?)
        ''', (numeros_str, acertos_4, acertos_5, total_ganho))
        
        conn.commit()
        conn.close()

        return jsonify({
            'status': 'sucesso',
            'msg': f'Salvo com sucesso! Possui {acertos_4} acertos de Quadra e {acertos_5} de Quina.'
        })

    except Exception as e:
        return jsonify({'erro': str(e)}), 500


@app.route('/api/historico_vencedoras', methods=['GET'])
def get_historico():
    """
    Retorna o histórico de apostas salvas que atingiram Quadra ou Quina
    """
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM vencedoras ORDER BY data_registro DESC")
        rows = cursor.fetchall()
        
        historico = []
        for row in rows:
            historico.append({
                'id': row['id'],
                'numeros': [int(n) for n in row['numeros'].split(',')],
                'acertos_4': row['acertos_4'],
                'acertos_5': row['acertos_5'],
                'total_ganho': row['total_ganho'],
                'data': row['data_registro']
            })
            
        conn.close()
        return jsonify(historico)
    except Exception as e:
        return jsonify({'erro': str(e)}), 500


@app.route('/api/vencedoras/exportar', methods=['GET'])
def exportar_vencedoras():
    """
    Exporta apostas de elite nos formatos TXT, HTML ou XLSX
    """
    try:
        formato = request.args.get('formato', 'txt').lower()
        min_acertos = request.args.get('min_acertos', '4')
        
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        if min_acertos == '5':
            cursor.execute("SELECT * FROM vencedoras WHERE acertos_5 > 0 ORDER BY data_registro DESC")
        else:
            cursor.execute("SELECT * FROM vencedoras WHERE acertos_4 > 0 OR acertos_5 > 0 ORDER BY data_registro DESC")
            
        rows = cursor.fetchall()
        conn.close()

        if not rows:
            return "Nenhum dado encontrado.", 404

        filename_prefix = f"quina_elite_{min_acertos}_acertos_{datetime.now().strftime('%Y%m%d_%H%M')}"

        if formato == 'txt':
            output = ""
            for row in rows:
                output += format_dezenas(row['numeros']) + "\n"
            
            return Response(
                output,
                mimetype="text/plain",
                headers={"Content-Disposition": f"attachment;filename={filename_prefix}.txt"}
            )

        elif formato == 'html':
            html_content = f"""
            <html>
            <head>
                <meta charset="UTF-8">
                <title>LotoCheck Quina - Exportação Elite {min_acertos} Pontos</title>
                <style>
                    body {{ font-family: sans-serif; padding: 20px; }}
                    table {{ width: 100%; border-collapse: collapse; margin-top: 20px; }}
                    th, td {{ border: 1px solid #ddd; padding: 12px; text-align: left; }}
                    th {{ background-color: #260184; color: white; }}
                    .numbers {{ font-family: monospace; font-weight: bold; color: #260184; }}
                </style>
            </head>
            <body>
                <h1>💎 LotoCheck Quina - Apostas Elite ({min_acertos} Pontos)</h1>
                <table>
                    <thead>
                        <tr>
                            <th>Dezenas</th>
                            <th>Quadra</th>
                            <th>Quina</th>
                            <th>Total Ganho</th>
                            <th>Data Registro</th>
                        </tr>
                    </thead>
                    <tbody>
            """
            for row in rows:
                nums = format_dezenas(row['numeros'])
                html_content += f"""
                        <tr>
                            <td class="numbers">{nums}</td>
                            <td>{row['acertos_4']}</td>
                            <td>{row['acertos_5']}</td>
                            <td>R$ {row['total_ganho']:.2f}</td>
                            <td>{row['data_registro']}</td>
                        </tr>
                """
            html_content += "</tbody></table></body></html>"
            
            return Response(
                html_content,
                mimetype="text/html",
                headers={"Content-Disposition": f"attachment;filename={filename_prefix}.html"}
            )

        elif formato == 'xlsx':
            pairs = []
            for row_data in rows:
                pairs.append((
                    parse_numbers(row_data['numeros']),
                    [row_data['acertos_4'], row_data['acertos_5'], row_data['total_ganho'], row_data['data_registro']],
                ))
            output = xlsx_bytes(
                pairs,
                ["Quadra", "Quina", "Total Ganho", "Data Registro"],
                "#260184",
                sheet_name="Apostas Elite Quina",
                currency_extra={2},
            )
            return send_file(
                output,
                mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                as_attachment=True,
                download_name=f"{filename_prefix}.xlsx"
            )

        return jsonify({'erro': 'Formato inválido'}), 400

    except Exception as e:
        return jsonify({'erro': str(e)}), 500


if __name__ == '__main__':
    print(f"""
    ------------------------------------------------------------
               LOTOCHECK - Conferidor Quina                    
    ------------------------------------------------------------
      Servidor iniciado em: http://localhost:{config.FLASK_PORT}            
      Apostas verificadas: {config.QUINA_DRAWS} números                      
      Números apostados: {DEFAULT_BET}    
    ------------------------------------------------------------
    """)
    app.run(
        host=config.FLASK_HOST,
        port=config.FLASK_PORT,
        debug=False,
        use_reloader=False,
        threaded=True,
    )
