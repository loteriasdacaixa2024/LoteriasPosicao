import subprocess
import atexit
import os
import socket
import sys
import time
from flask import Flask, render_template, request

_CONF_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _CONF_ROOT not in sys.path:
    sys.path.insert(0, _CONF_ROOT)

from remote_wsgi import apply_proxy

app = Flask(__name__)
app.config['TEMPLATES_AUTO_RELOAD'] = True
app.jinja_env.auto_reload = True
apply_proxy(app)
processes = []
_log_handles = []

PUBLIC_BASE_URL = "https://marciofernandomaia.com.br/lotocheck"

MODALIDADES = [
    {
        "slug": "lotofacil",
        "folder": "lotofacil",
        "name": "Lotofácil",
        "port": 5555,
        "color": "#672666",
        "initials": "LF",
        "logo": "https://i.postimg.cc/s2P0JvqG/logo-Lotofacil.png",
    },
    {
        "slug": "diadesorte",
        "folder": "diadesorte",
        "name": "Dia de Sorte",
        "port": 5556,
        "color": "#D4B31A",
        "initials": "DI",
        "logo": "https://i.postimg.cc/3R2PytCp/diadesorte.png",
    },
    {
        "slug": "quina",
        "folder": "quina",
        "name": "Quina",
        "port": 5557,
        "color": "#260184",
        "initials": "QU",
        "logo": "https://i.postimg.cc/G3PvK6cN/quina.png",
    },
    {
        "slug": "megasena",
        "folder": "megasena",
        "name": "Mega-Sena",
        "port": 5558,
        "color": "#1B9A67",
        "initials": "MS",
        "logo": "https://i.postimg.cc/VkSZr7z6/megasena.png",
    },
    {
        "slug": "lotomania",
        "folder": "lotomania",
        "name": "Lotomania",
        "port": 5559,
        "color": "#E68527",
        "initials": "LM",
        "logo": "https://i.postimg.cc/BbM7Dk88/lotomania.png",
    },
    {
        "slug": "timemania",
        "folder": "timemania",
        "name": "Timemania",
        "port": 5560,
        "color": "#FFF600",
        "initials": "TM",
        "logo": "https://i.postimg.cc/W4g9ShFc/timemania.png",
    },
    {
        "slug": "duplasena",
        "folder": "duplasena",
        "name": "Dupla Sena",
        "port": 5561,
        "color": "#BA184A",
        "initials": "DS",
        "logo": "https://i.postimg.cc/hPDHjbJz/dupla-sena.jpg",
    },
    {
        "slug": "maismilionaria",
        "folder": "maismilionaria",
        "name": "+Milionária",
        "port": 5562,
        "color": "#31357C",
        "initials": "+M",
        "logo": "https://i.postimg.cc/DywMFvD1/mais-Milionaria.png",
    },
    {
        "slug": "supersete",
        "folder": "super7",
        "name": "Super Sete",
        "port": 5563,
        "color": "#A9CF46",
        "initials": "SS",
        "logo": "https://i.postimg.cc/wBthkvvc/supersete.png",
    },
]


def public_url(slug):
    return f"{PUBLIC_BASE_URL.rstrip('/')}/{str(slug).strip('/')}/"


def modality_href(slug, port):
    """No domínio público, a URL fixa. Na rede deste notebook, o mesmo host do nginx.
    Aberto direto na porta, continua em 127.0.0.1:porta."""
    forwarded = (request.headers.get("X-Forwarded-Host") or "").split(",")[0].strip()
    host_header = forwarded or (request.host or "")
    host = host_header.split(":")[0].lower()
    prefix = (request.headers.get("X-Forwarded-Prefix") or request.script_root or "").rstrip("/")
    if "marciofernandomaia.com.br" in host:
        return public_url(slug)
    if prefix:
        scheme = (request.headers.get("X-Forwarded-Proto") or request.scheme or "http").split(",")[0].strip() or "http"
        return f"{scheme}://{host_header}{prefix}/{slug}/"
    return f"http://127.0.0.1:{port}/"


def kill_process_on_port(port):
    try:
        cmd = f'netstat -ano | findstr LISTENING | findstr :{port}'
        output = subprocess.check_output(cmd, shell=True).decode('utf-8', errors='ignore')
        pids = set()
        for line in output.strip().split('\n'):
            parts = line.split()
            if not parts:
                continue
            pid = parts[-1]
            if pid.isdigit() and pid != '0':
                pids.add(pid)
        for pid in pids:
            print(f" [LIMPEZA] Terminando processo orfão PID {pid} na porta {port}...")
            subprocess.run(f"taskkill /F /PID {pid}", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass


def print_banner():
    name_w = max(len(m["slug"]) for m in MODALIDADES)
    print()
    for m in MODALIDADES:
        print(f"  {m['slug'].ljust(name_w)}  :{m['port']}")

    print()
    for m in MODALIDADES:
        print(f"  [{m['slug']}] http://localhost:{m['port']}")

    print()
    for m in MODALIDADES:
        print(f"  [{m['slug']}] {public_url(m['slug'])}")

    print()
    print("  CENTRAL PARA ACESSO GERAL")
    print("  [central] http://localhost:8081")
    print(f"  [central] {PUBLIC_BASE_URL}")
    print()


def _port_up(port, timeout=0.25):
    try:
        with socket.create_connection(("127.0.0.1", int(port)), timeout=timeout):
            return True
    except OSError:
        return False


def start_modalities():
    if os.environ.get("LOTOCHECK_SKIP_CHILDREN", "").strip().lower() in ("1", "true", "yes"):
        print_banner()
        return

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    venv_python = os.path.join(base_dir, "venv-modalidades", "Scripts", "python.exe")
    if not os.path.exists(venv_python):
        print(f" [AVISO] venv não encontrado: {venv_python}")
        venv_python = sys.executable

    log_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
    os.makedirs(log_dir, exist_ok=True)
    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    env.pop("WERKZEUG_RUN_MAIN", None)
    env.pop("FLASK_DEBUG", None)
    env.pop("FLASK_ENV", None)

    print(f" [Central] Python: {venv_python}")
    for m in MODALIDADES:
        mod_dir = os.path.join(base_dir, m["folder"])
        if not os.path.exists(os.path.join(mod_dir, "app.py")):
            print(f" [ERRO] Pasta da modalidade não encontrada: {mod_dir}")
            continue
        kill_process_on_port(m["port"])
        log_path = os.path.join(log_dir, f"{m['slug']}.log")
        log_f = open(log_path, "a", encoding="utf-8", errors="replace")
        log_f.write(f"\n--- start {time.strftime('%Y-%m-%d %H:%M:%S')} python={venv_python} ---\n")
        log_f.flush()
        _log_handles.append(log_f)
        p = subprocess.Popen(
            [venv_python, "-u", "app.py"],
            cwd=mod_dir,
            stdout=log_f,
            stderr=subprocess.STDOUT,
            env=env,
        )
        processes.append(p)
        print(f"  [OK] {m['name']}: PID {p.pid} na porta {m['port']}")

    print(" [Central] Aguardando portas 5555–5563…")
    deadline = time.time() + 35
    online = {m["slug"]: False for m in MODALIDADES}
    while time.time() < deadline and not all(online.values()):
        for m in MODALIDADES:
            if not online[m["slug"]] and _port_up(m["port"]):
                online[m["slug"]] = True
        time.sleep(0.35)
    for m in MODALIDADES:
        mark = "ONLINE" if online[m["slug"]] else "OFFLINE"
        print(f"  [{mark}] {m['name']} — http://localhost:{m['port']}")

    print_banner()


def stop_modalities():
    for p in processes:
        p.terminate()
        try:
            p.wait(timeout=5)
        except Exception:
            p.kill()


atexit.register(stop_modalities)


def is_public_access():
    forwarded = (request.headers.get("X-Forwarded-Host") or "").split(",")[0].strip().lower()
    host = (forwarded or request.host or "").split(":")[0].lower()
    prefix = (request.headers.get("X-Forwarded-Prefix") or request.script_root or "")
    if host in ("localhost", "127.0.0.1", "::1"):
        return False
    if "marciofernandomaia.com.br" in host:
        return True
    if prefix.rstrip("/").endswith("lotocheck") or "/lotocheck" in prefix:
        return True
    return bool(prefix)


@app.route('/')
def index():
    public = is_public_access()
    modalities = []
    for m in MODALIDADES:
        href = modality_href(m["slug"], m["port"])
        modalities.append({
            "slug": m["slug"],
            "name": m["name"],
            "port": m["port"],
            "color": m["color"],
            "logo": m["logo"],
            "initials": m["initials"],
            "href": href,
        })
    return render_template(
        "index.html",
        modalities=modalities,
        public_access=public,
    )


if __name__ == '__main__':
    if os.environ.get('WERKZEUG_RUN_MAIN') != 'true':
        start_modalities()
    from quiet_terminal import silence_startup
    silence_startup()
    app.run(host='0.0.0.0', port=8081, debug=False, use_reloader=False, threaded=True)
