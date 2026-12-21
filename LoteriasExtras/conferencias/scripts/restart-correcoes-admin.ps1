$names = @(
  "LotoCheck-Lotofacil","LotoCheck-DiaDeSorte","LotoCheck-Quina","LotoCheck-MegaSena",
  "LotoCheck-Lotomania","LotoCheck-Timemania","LotoCheck-DuplaSena","LotoCheck-MaisMilionaria",
  "LotoCheck-SuperSete"
)
$log = "D:\Loterias\LP-LoteriasPosicao\LoteriasExtras\conferencias\logs-restart-correcoes.txt"
"inicio $(Get-Date -Format o)" | Set-Content -Path $log -Encoding UTF8
foreach ($name in $names) {
  try {
    Restart-Service -Name $name -Force -ErrorAction Stop
    "OK $name" | Add-Content -Path $log -Encoding UTF8
  } catch {
    "FAIL $name $($_.Exception.Message)" | Add-Content -Path $log -Encoding UTF8
  }
}
Start-Sleep -Seconds 5
Get-Service LotoCheck-* | ForEach-Object { "$($_.Name) $($_.Status)" } | Add-Content -Path $log -Encoding UTF8
"fim $(Get-Date -Format o)" | Add-Content -Path $log -Encoding UTF8
