import os
import re

base_dir = r"d:\LoteriasExtras\conferencias"
modalidades = [
    "diadesorte", "duplasena", "lotofacil", "lotomania",
    "maismilionaria", "megasena", "quina", "super7", "timemania"
]

for mod in modalidades:
    app_path = os.path.join(base_dir, mod, "app.py")
    if not os.path.exists(app_path):
        print(f"File not found: {app_path}")
        continue

    with open(app_path, "r", encoding="utf-8") as f:
        content = f.read()

    # check if already patched
    if "def run_sync():" in content:
        print(f"Already patched {mod}")
        continue

    # 1. Add imports if not present
    imports_to_add = "import threading\nimport subprocess\n"
    if "import threading" not in content:
        # put it after "import os"
        content = content.replace("import os", "import os\n" + imports_to_add)
    
    sync_filename = f"sync_{mod}.py"
    if mod == "super7":
        # Maybe check actual name in super7 directory
        pass

    sync_function = f"""
def run_sync():
    try:
        script_path = os.path.join(os.path.dirname(__file__), '{sync_filename}')
        if os.path.exists(script_path):
            subprocess.run(['python', script_path], check=False)
    except Exception as e:
        print(f"Erro na sincronização em background: {{e}}")
"""

    # find where to inject the run_sync function. Before def index():
    if "@app.route('/')\ndef index():" in content:
        target = "@app.route('/')\ndef index():"
        replacement = sync_function + "\n" + target + "\n    threading.Thread(target=run_sync, daemon=True).start()"
        content = content.replace(target, replacement)
        
        with open(app_path, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"Patched {mod}")
    else:
        print(f"Could not find def index(): in {mod}")
