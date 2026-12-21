"""
LotoCheck - Aplicação de Conferência de Apostas da Lotofácil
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
from export_format import format_dezenas, parse_numbers, xlsx_bytes
apply_proxy(app)
# Configuração do Banco de Dados
DB_PATH = 'data/lotofacil.db'


def init_db():
    """Inicializa o banco de dados se não existir"""
    # Garantir que a pasta 'data' existe
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS vencedoras (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            numeros TEXT NOT NULL,
            acertos_14 INTEGER DEFAULT 0,
            acertos_15 INTEGER DEFAULT 0,
            total_ganho REAL DEFAULT 0,
            data_registro DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()


init_db()

# Configuração da aposta padrão do usuário
DEFAULT_BET = [1, 2, 4, 6, 8, 10, 11, 13, 15, 16, 19, 20, 22, 24, 25]


def _dist_hits(dist, key):
    if not dist:
        return 0
    return int(dist.get(key) or dist.get(str(key)) or 0)


def persist_vencedora(numeros, acertos_14, acertos_15, total_ganho):
    """Grava 14/15 no conferir. Uma linha por combinação; atualiza se já existir."""
    if not numeros or len(numeros) != 15:
        return False
    numeros_str = ','.join(map(str, sorted(int(n) for n in numeros)))
    conn = sqlite3.connect(DB_PATH, timeout=5)
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM vencedoras WHERE numeros = ?", (numeros_str,))
        row = cursor.fetchone()
        if row:
            cursor.execute(
                "UPDATE vencedoras SET acertos_14 = ?, acertos_15 = ?, total_ganho = ? WHERE id = ?",
                (acertos_14, acertos_15, total_ganho, row[0]),
            )
            print(f"Elite Lotofacil atualizada id={row[0]} numeros={numeros_str} 14={acertos_14} 15={acertos_15}")
        else:
            cursor.execute(
                "INSERT INTO vencedoras (numeros, acertos_14, acertos_15, total_ganho) VALUES (?, ?, ?, ?)",
                (numeros_str, acertos_14, acertos_15, total_ganho),
            )
            print(f"Elite Lotofacil gravada numeros={numeros_str} 14={acertos_14} 15={acertos_15}")
        conn.commit()
        return True
    finally:
        conn.close()



def run_sync():
    try:
        script_path = os.path.join(os.path.dirname(__file__), 'sync_lotofacil.py')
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
    Recebe os números apostados e retorna todos os sorteios com premiação
    """
    try:
        data = request.get_json()
        bet_numbers = data.get('numeros', DEFAULT_BET)

        # Validar entrada
        if len(bet_numbers) != 15:
            return jsonify({
                'erro': 'A aposta deve conter exatamente 15 números'
            }), 400

        if not all(1 <= n <= 25 for n in bet_numbers):
            return jsonify({
                'erro': 'Os números devem estar entre 1 e 25'
            }), 400

        # Carregar dados dos sorteios
        sorteios = processor.load_draws()

        # Processar a aposta
        resultado = processor.check_bet(bet_numbers, sorteios)
        dist = (resultado.get('estatisticas') or {}).get('distribuicao_acertos') or {}
        hits14 = _dist_hits(dist, 14)
        hits15 = _dist_hits(dist, 15)
        processados = (resultado.get('estatisticas') or {}).get('total_sorteios', 0)
        if hits14 or hits15:
            try:
                ganho = (resultado.get('estatisticas') or {}).get('total_ganho', 0)
                resultado['eliteSaved'] = persist_vencedora(bet_numbers, hits14, hits15, ganho)
            except Exception as save_err:
                print(f"Erro ao gravar elite no conferir Lotofacil: {save_err}")
                resultado['eliteSaved'] = False
        else:
            resultado['eliteSaved'] = False
        print(f"Conferir Lotofacil: processados={processados} eliteSaved={resultado['eliteSaved']} 14={hits14} 15={hits15}")
        return jsonify(resultado)

    except Exception as e:
        print(f"Erro no conferir Lotofacil: {e}")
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
        'lotofacil': {
            'min': config.LOTOFACIL_MIN,
            'max': config.LOTOFACIL_MAX,
            'numeros_apostar': config.LOTOFACIL_DRAWS
        }
    })


@app.route('/api/salvar_vencedora', methods=['POST'])
def salvar_vencedora():
    """
    Salva uma aposta de 14 ou 15 pontos no banco de dados
    """
    try:
        data = request.get_json()
        numeros = data.get('numeros')
        acertos_14 = data.get('acertos_14', 0)
        acertos_15 = data.get('acertos_15', 0)
        total_ganho = data.get('total_ganho', 0)

        # Validar
        if not numeros or len(numeros) != 15:
            return jsonify({'erro': 'Dados inválidos'}), 400

        # Stringificar números
        numeros_str = ','.join(map(str, sorted(numeros)))

        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Verificar se já existe para evitar duplicatas idênticas
        cursor.execute("SELECT id FROM vencedoras WHERE numeros = ?", (numeros_str,))
        if cursor.fetchone():
            conn.close()
            return jsonify({'status': 'existente', 'msg': 'Esta aposta já está no seu histórico de elite.'})

        cursor.execute('''
            INSERT INTO vencedoras (numeros, acertos_14, acertos_15, total_ganho)
            VALUES (?, ?, ?, ?)
        ''', (numeros_str, acertos_14, acertos_15, total_ganho))
        
        conn.commit()
        conn.close()

        return jsonify({
            'status': 'sucesso',
            'msg': f'Salvo com sucesso! Possui {acertos_14} acertos de 14 e {acertos_15} de 15.'
        })

    except Exception as e:
        return jsonify({'erro': str(e)}), 500


@app.route('/api/historico_vencedoras', methods=['GET'])
def get_historico():
    """
    Retorna o histórico de apostas salvas que atingiram 14 ou 15 pontos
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
                'acertos_14': row['acertos_14'],
                'acertos_15': row['acertos_15'],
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
        min_acertos = request.args.get('min_acertos', '14')  # '14' ou '15'
        
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        if min_acertos == '15':
            cursor.execute("SELECT * FROM vencedoras WHERE acertos_15 > 0 ORDER BY data_registro DESC")
        else:
            cursor.execute("SELECT * FROM vencedoras WHERE acertos_14 > 0 OR acertos_15 > 0 ORDER BY data_registro DESC")
            
        rows = cursor.fetchall()
        conn.close()

        if not rows:
            return "Nenhum dado encontrado para os critérios selecionados.", 404

        filename_prefix = f"lotofacil_elite_{min_acertos}_acertos_{datetime.now().strftime('%Y%m%d_%H%M')}"

        # 📄 FORMATO: TXT (Apenas os números)
        if formato == 'txt':
            output = ""
            for row in rows:
                output += format_dezenas(row['numeros']) + "\n"
            
            return Response(
                output,
                mimetype="text/plain",
                headers={"Content-Disposition": f"attachment;filename={filename_prefix}.txt"}
            )

        # 🌐 FORMATO: HTML
        elif formato == 'html':
            html_content = f"""
            <html>
            <head>
                <meta charset="UTF-8">
                <title>LotoCheck - Exportação Elite {min_acertos} Pontos</title>
                <style>
                    body {{ font-family: sans-serif; padding: 20px; }}
                    table {{ width: 100%; border-collapse: collapse; margin-top: 20px; }}
                    th, td {{ border: 1px solid #ddd; padding: 12px; text-align: left; }}
                    th {{ background-color: #930089; color: white; }}
                    .numbers {{ font-family: monospace; font-weight: bold; color: #930089; }}
                </style>
            </head>
            <body>
                <h1>💎 LotoCheck - Apostas Elite ({min_acertos} Pontos)</h1>
                <table>
                    <thead>
                        <tr>
                            <th>Dezenas</th>
                            <th>Acertos 14</th>
                            <th>Acertos 15</th>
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
                            <td>{row['acertos_14']}</td>
                            <td>{row['acertos_15']}</td>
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

        # 📊 FORMATO: EXCEL (XLSX)
        elif formato == 'xlsx':
            pairs = []
            for row_data in rows:
                pairs.append((
                    parse_numbers(row_data['numeros']),
                    [row_data['acertos_14'], row_data['acertos_15'], row_data['total_ganho'], row_data['data_registro']],
                ))
            output = xlsx_bytes(
                pairs,
                ["Acertos 14", "Acertos 15", "Total Ganho", "Data Registro"],
                "#930089",
                sheet_name="Apostas Elite",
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
              LOTOCHECK - Conferidor Lotofácil                
    ------------------------------------------------------------
      Servidor iniciado em: http://localhost:{config.FLASK_PORT}            
      Apostas verificadas: {len(DEFAULT_BET)} números                      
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
