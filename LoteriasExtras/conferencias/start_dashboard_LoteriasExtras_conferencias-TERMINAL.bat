@echo off
set BASE=d:\Loterias\LoteriasExtras\conferencias
set VENV=d:\Loterias\LoteriasExtras\conferencias\venv-modalidades

echo [LotoCheck] Iniciando Central e Modalidades...

wt ^
new-tab --title "CENTRAL (8081)" cmd /k "color 0F && cd /d "%BASE%\AnalisePorPosicao-Central" && call "%VENV%\Scripts\activate" && python app.py" ; ^
new-tab --title "Lotofacil (5555)" cmd /k "color 5F && cd /d "%BASE%\lotofacil" && call "%VENV%\Scripts\activate" && python app.py" ; ^
new-tab --title "Dia de Sorte (5556)" cmd /k "color E0 && cd /d "%BASE%\diadesorte" && call "%VENV%\Scripts\activate" && python app.py" ; ^
new-tab --title "Quina (5557)" cmd /k "color 1F && cd /d "%BASE%\quina" && call "%VENV%\Scripts\activate" && python app.py" ; ^
new-tab --title "Mega Sena (5558)" cmd /k "color 2F && cd /d "%BASE%\megasena" && call "%VENV%\Scripts\activate" && python app.py" ; ^
new-tab --title "Lotomania (5559)" cmd /k "color 6F && cd /d "%BASE%\lotomania" && call "%VENV%\Scripts\activate" && python app.py" ; ^
new-tab --title "Timemania (5560)" cmd /k "color 2E && cd /d "%BASE%\timemania" && call "%VENV%\Scripts\activate" && python app.py" ; ^
new-tab --title "Dupla Sena (5561)" cmd /k "color 4F && cd /d "%BASE%\duplasena" && call "%VENV%\Scripts\activate" && python app.py" ; ^
new-tab --title "Mais Milionaria (5562)" cmd /k "color 1F && cd /d "%BASE%\maismilionaria" && call "%VENV%\Scripts\activate" && python app.py" ; ^
new-tab --title "Super Sete (5563)" cmd /k "color A0 && cd /d "%BASE%\super7" && call "%VENV%\Scripts\activate" && python app.py" ;

echo Concluido! Verifique as abas do Windows Terminal.