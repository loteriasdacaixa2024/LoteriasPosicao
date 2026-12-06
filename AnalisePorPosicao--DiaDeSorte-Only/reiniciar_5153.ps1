$log = "D:\Loterias\LP-LoteriasPosicao\AnalisePorPosicao--DiaDeSorte-Only\reiniciar_5153.log"
"inicio $(Get-Date -Format o)" | Set-Content $log
taskkill /F /PID 19292 2>&1 | Out-File -Append $log
Start-Sleep -Seconds 2
netstat -ano | findstr "LISTENING" | findstr ":5153" | ForEach-Object {
    $partes = $_.Trim() -split '\s+'
    $dono = $partes[-1]
    if ($dono -match '^\d+$') { taskkill /F /PID $dono 2>&1 | Out-File -Append $log }
}
Start-Sleep -Seconds 1
netstat -ano | findstr ":5153" | Out-File -Append $log
Start-Process -FilePath "D:\Loterias\LP-LoteriasPosicao\VenvLoterias\Scripts\python.exe" `
    -ArgumentList "app.py" `
    -WorkingDirectory "D:\Loterias\LP-LoteriasPosicao\AnalisePorPosicao--DiaDeSorte-Only"
"disparado $(Get-Date -Format o)" | Out-File -Append $log
