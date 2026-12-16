@echo off
setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul
cd /d "%~dp0"

REM Ordem: escolher a modalidade, executar iniciar_lp.bat, confirmar que abriu,
REM e so depois o CriarApostas_*.ps1 dessa modalidade.
REM Nenhum .ps1 chama o iniciar_lp.bat.

:menu
echo.
echo Escolha a modalidade
echo   1 - Lotofácil       CriarApostas_Lotofacil.ps1
echo   2 - Dia de Sorte    CriarApostas_Dia_de_Sorte.ps1
echo   3 - Lotomania       CriarApostas_Lotomania.ps1
echo   4 - Quina           CriarApostas_Quina.ps1
echo   5 - Mega-Sena       CriarApostas_Mega_Sena.ps1
echo   6 - +Milionária     CriarApostas_Mais_Milionaria.ps1
echo   7 - Dupla Sena      CriarApostas_Dupla_Sena.ps1
echo   8 - Timemania       CriarApostas_Timemania.ps1
echo   9 - Super Sete      CriarApostas_Super_Sete.ps1
echo.
set /p ESCOLHA=Numero:

if "%ESCOLHA%"=="1" (
  set "SCRIPT=CriarApostas_Lotofacil.ps1"
  set "URL_MOD=http://127.0.0.1:5152/desdobramento/?aba=geracao"
  goto subir
)
if "%ESCOLHA%"=="2" (
  set "SCRIPT=CriarApostas_Dia_de_Sorte.ps1"
  set "URL_MOD=http://127.0.0.1:5153/desdobramento/?aba=geracao"
  goto subir
)
if "%ESCOLHA%"=="3" (
  set "SCRIPT=CriarApostas_Lotomania.ps1"
  set "URL_MOD=http://127.0.0.1:5154/desdobramento/?aba=geracao"
  goto subir
)
if "%ESCOLHA%"=="4" (
  set "SCRIPT=CriarApostas_Quina.ps1"
  set "URL_MOD=http://127.0.0.1:5155/desdobramento/?aba=geracao"
  goto subir
)
if "%ESCOLHA%"=="5" (
  set "SCRIPT=CriarApostas_Mega_Sena.ps1"
  set "URL_MOD=http://127.0.0.1:5156/desdobramento/?aba=geracao"
  goto subir
)
if "%ESCOLHA%"=="6" (
  set "SCRIPT=CriarApostas_Mais_Milionaria.ps1"
  set "URL_MOD=http://127.0.0.1:5157/desdobramento/?aba=geracao"
  goto subir
)
if "%ESCOLHA%"=="7" (
  set "SCRIPT=CriarApostas_Dupla_Sena.ps1"
  set "URL_MOD=http://127.0.0.1:5158/desdobramento/?aba=geracao"
  goto subir
)
if "%ESCOLHA%"=="8" (
  set "SCRIPT=CriarApostas_Timemania.ps1"
  set "URL_MOD=http://127.0.0.1:5159/desdobramento/?aba=geracao"
  goto subir
)
if "%ESCOLHA%"=="9" (
  set "SCRIPT=CriarApostas_Super_Sete.ps1"
  set "URL_MOD=http://127.0.0.1:5160/desdobramento/?aba=geracao"
  goto subir
)
echo Digite um numero de 1 a 9.
goto menu

:subir
echo.
echo Iniciando a central com iniciar_lp.bat
cmd /c "%~dp0iniciar_lp.bat"
if errorlevel 1 (
  echo Nao foi possivel executar iniciar_lp.bat.
  exit /b 1
)

echo.
echo Aguardando http://127.0.0.1:8083/ e !URL_MOD!
set /a TENTATIVAS=0

:aguardar
set /a TENTATIVAS+=1
if !TENTATIVAS! GTR 360 (
  echo A pagina nao confirmou a abertura a tempo. !SCRIPT! nao sera executado.
  exit /b 1
)

powershell -NoProfile -Command "try { $a = Invoke-WebRequest -Uri 'http://127.0.0.1:8083/' -UseBasicParsing -TimeoutSec 4; $b = Invoke-WebRequest -Uri '!URL_MOD!' -UseBasicParsing -TimeoutSec 4; if ($a.StatusCode -eq 200 -and $b.StatusCode -eq 200) { exit 0 }; exit 1 } catch { exit 1 }"
if errorlevel 1 (
  set /a RESTO=!TENTATIVAS! %% 5
  if !RESTO! EQU 1 echo    ainda abrindo...
  timeout /t 2 /nobreak >nul
  goto aguardar
)

echo.
echo Pagina aberta. Executando !SCRIPT!
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Scripts\CriarApostas\PS1\!SCRIPT!"
exit /b
