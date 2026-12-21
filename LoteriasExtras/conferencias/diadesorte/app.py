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

app = Flask(__name__)


import sys as _sys
_CONF_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _CONF_ROOT not in _sys.path:
    _sys.path.insert(0, _CONF_ROOT)
from remote_wsgi import apply_proxy
from export_format import format_combo_line, format_dezenas, parse_numbers, xlsx_bytes
apply_proxy(app)
# Configurações do Banco de Dados
DB_PATH = config.DB_PATH

def init_db():
    """Inicializa o banco de dados do Dia de Sorte"""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS vencedoras (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            numeros TEXT NOT NULL,
            acertos_6 INTEGER DEFAULT 0,
            acertos_7 INTEGER DEFAULT 0,
            total_ganho REAL DEFAULT 0,
            mes TEXT DEFAULT '',
            data_registro DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    cursor.execute("PRAGMA table_info(vencedoras)")
    cols = [row[1] for row in cursor.fetchall()]
    if "mes" not in cols:
        cursor.execute("ALTER TABLE vencedoras ADD COLUMN mes TEXT DEFAULT ''")
    conn.commit()
    conn.close()

# Inicializar o banco ao carregar
init_db()


def persist_vencedora(numeros, mes, acertos_6, acertos_7, total_ganho):
    """Grava 6/7 acertos no banco. Usado no conferir e no endpoint legado."""
    if not numeros or len(numeros) < config.DIADESORTE_MIN_SELECT:
        return False
    numeros_str = ','.join(map(str, sorted(int(n) for n in numeros)))
    mes = str(mes or '').strip()
    conn = sqlite3.connect(DB_PATH, timeout=5)
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id FROM vencedoras WHERE numeros = ? AND IFNULL(mes,'') = ?",
            (numeros_str, mes),
        )
        row = cursor.fetchone()
        if row:
            cursor.execute(
                '''UPDATE vencedoras
                   SET acertos_6 = ?, acertos_7 = ?, total_ganho = ?, mes = ?
                   WHERE id = ?''',
                (acertos_6, acertos_7, total_ganho, mes, row[0]),
            )
        else:
            cursor.execute(
                '''INSERT INTO vencedoras (numeros, acertos_6, acertos_7, total_ganho, mes)
                   VALUES (?, ?, ?, ?, ?)''',
                (numeros_str, acertos_6, acertos_7, total_ganho, mes),
            )
        conn.commit()
        return True
    finally:
        conn.close()


def run_sync():
    try:
        script_path = os.path.join(os.path.dirname(__file__), 'sync_diadesorte.py')
        if os.path.exists(script_path):
            subprocess.run(['python', script_path], check=False)
    except Exception as e:
        print(f"Erro na sincronização em background: {e}")

@app.route('/')
def index():
    threading.Thread(target=run_sync, daemon=True).start()
    return render_template('index.html')

@app.route('/api/status', methods=['GET'])
def status():
    """API de status da aplicação"""
    sorteios = processor.load_draws()
    return jsonify({
        'status': 'online',
        'total_concursos': len(sorteios),
        'ultimo_concurso': sorteios[-1]['concurso'] if sorteios else 0,
        'data_ultimo': sorteios[-1]['data'] if sorteios else '-',
        'config': {
            'min': config.DIADESORTE_MIN,
            'max': config.DIADESORTE_MAX,
            'numeros_apostar': config.DIADESORTE_DRAWS
        }
    })

@app.route('/api/conferir', methods=['POST'])
def conferir_aposta():
    """API para processar a conferência da aposta"""
    try:
        data = request.get_json(silent=True)
        if not data:
            return jsonify({'erro': 'JSON inválido ou ausente'}), 400
            
        bet_numbers = data.get('numeros')
        if not isinstance(bet_numbers, list):
            return jsonify({'erro': 'Formato inválido: "numeros" deve ser uma lista'}), 400
            
        # Garantir inteiros na entrada para evitar 500 silencioso
        try:
            bet_numbers = [int(n) for n in bet_numbers if str(n).strip()]
        except (ValueError, TypeError):
            return jsonify({'erro': 'Aposta contém números inválidos'}), 400

        if len(bet_numbers) < config.DIADESORTE_MIN_SELECT or len(bet_numbers) > config.DIADESORTE_MAX_SELECT:
            return jsonify({
                'erro': f'A aposta deve conter entre {config.DIADESORTE_MIN_SELECT} e {config.DIADESORTE_MAX_SELECT} números'
            }), 400

        sorteios = processor.load_draws()
        selected_month = data.get('mes', 'Janeiro')
        
        resultado = processor.check_bet(bet_numbers, selected_month, sorteios)
        dist = (resultado.get('estatisticas') or {}).get('distribuicao_acertos') or {}
        hits6 = int(dist.get('6') or dist.get(6) or 0)
        hits7 = int(dist.get('7') or dist.get(7) or 0)
        processados = (resultado.get('estatisticas') or {}).get('total_sorteios', 0)
        if hits6 or hits7:
            try:
                ganho = (resultado.get('estatisticas') or {}).get('total_ganho', 0)
                resultado['eliteSaved'] = persist_vencedora(
                    bet_numbers, selected_month, hits6, hits7, ganho
                )
                print(f"Elite DiaDeSorte gravada 6={hits6} 7={hits7} ok={resultado['eliteSaved']}")
            except Exception as save_err:
                print(f"Erro ao gravar elite no conferir: {save_err}")
                resultado['eliteSaved'] = False
        else:
            resultado['eliteSaved'] = False
        print(f"Conferir DiaDeSorte: processados={processados} eliteSaved={resultado['eliteSaved']} 6={hits6} 7={hits7}")
        return jsonify(resultado)

    except Exception as e:
        import traceback
        error_msg = f"ERRO CRÍTICO NO CONFERIR: {str(e)}"
        print(error_msg)
        traceback.print_exc()
        # Gravar erro em arquivo para o usuário recuperar
        with open('error_debug.log', 'a', encoding='utf-8') as f:
            f.write(f"--- {datetime.now().isoformat()} ---\n")
            f.write(error_msg + "\n")
            f.write(traceback.format_exc() + "\n")
            
        return jsonify({'erro': 'Erro interno no servidor ao processar a conferência'}), 500

@app.route('/api/salvar_vencedora', methods=['POST'])
def salvar_vencedora():
    """Salva uma aposta de 6 ou 7 pontos no banco de dados"""
    try:
        data = request.get_json()
        numeros = data.get('numeros')
        acertos_6 = data.get('acertos_6', 0)
        acertos_7 = data.get('acertos_7', 0)
        total_ganho = data.get('total_ganho', 0)
        mes = str(data.get('mes') or '').strip()

        if not persist_vencedora(numeros, mes, acertos_6, acertos_7, total_ganho):
            return jsonify({'erro': 'Dados inválidos'}), 400

        return jsonify({
            'status': 'sucesso',
            'msg': 'Salvo com sucesso no seu histórico de elite!'
        })

    except Exception as e:
        return jsonify({'erro': str(e)}), 500

@app.route('/api/historico_vencedoras', methods=['GET'])
def get_historico():
    """Retorna o histórico de apostas salvas (6 e 7 pontos)"""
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
                'acertos_6': row['acertos_6'],
                'acertos_7': row['acertos_7'],
                'total_ganho': row['total_ganho'],
                'mes': row['mes'] if 'mes' in row.keys() else '',
                'data': row['data_registro']
            })
            
        conn.close()
        return jsonify(historico)
    except Exception as e:
        return jsonify({'erro': str(e)}), 500

@app.route('/api/vencedoras/exportar', methods=['GET'])
def exportar_vencedoras():
    """Exporta apostas de elite nos formatos TXT, HTML ou XLSX"""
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
            return "Nenhum dado encontrado para os critérios selecionados.", 404

        filename_prefix = f"dia-de-sorte_elite_{min_acertos}_acertos_{datetime.now().strftime('%Y%m%d_%H%M')}"

        if formato == 'txt':
            output = ""
            for row in rows:
                mes = row['mes'] if 'mes' in row.keys() else ''
                output += format_combo_line(row['numeros'], mes) + "\n"
            return Response(output, mimetype="text/plain", headers={"Content-Disposition": f"attachment;filename={filename_prefix}.txt"})

        elif formato == 'html':
            html_content = f"""
            <html><head><meta charset="UTF-8"><title>LotoCheck - Elite Dia de Sorte</title>
            <style>body{{font-family:sans-serif;padding:20px;}} table{{width:100%;border-collapse:collapse;margin-top:20px;}}
            th,td{{border:1px solid #ddd;padding:12px;text-align:left;}} th{{background-color:#D4B31A;color:white;}}
            .numbers{{font-family:monospace;font-weight:bold;color:#D4B31A;}}</style></head>
            <body><h1>💎 LotoCheck - Dia de Sorte Elite</h1>
            <table><thead><tr><th>Dezenas</th><th>6 Pts</th><th>7 Pts</th><th>Total Ganho</th><th>Data Registro</th></tr></thead><tbody>
            """
            for row in rows:
                nums = format_dezenas(row['numeros'])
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
                ["Acertos 6", "Acertos 7", "Total Ganho", "Data Registro"],
                "#D4B31A",
                sheet_name="Elite",
                currency_extra={2},
            )
            return send_file(output, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", as_attachment=True, download_name=f"{filename_prefix}.xlsx")

        return jsonify({'erro': 'Formato inválido'}), 400
    except Exception as e:
        return jsonify({'erro': str(e)}), 500

if __name__ == '__main__':
    app.run(host=config.FLASK_HOST, port=config.FLASK_PORT, debug=False, use_reloader=False, threaded=True)
