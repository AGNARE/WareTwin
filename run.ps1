# Запуск WareTwin одной командой: бекенд на 8077, фронтенд на 5473.
# Использование:  powershell -ExecutionPolicy Bypass -File .\run.ps1

$root = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "Запускаю бекенд (http://127.0.0.1:8077)..." -ForegroundColor Cyan
Start-Process -FilePath "python" `
  -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8077" `
  -WorkingDirectory (Join-Path $root "backend")

Start-Sleep -Seconds 2

Write-Host "Запускаю фронтенд (http://localhost:5473)..." -ForegroundColor Cyan
Start-Process -FilePath "npm" -ArgumentList "run", "dev" `
  -WorkingDirectory (Join-Path $root "frontend")

Start-Sleep -Seconds 4
Write-Host ""
Write-Host "Готово: http://localhost:5473  |  API: http://127.0.0.1:8077/docs" -ForegroundColor Green
