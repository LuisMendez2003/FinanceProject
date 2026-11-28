$root = $PSScriptRoot
Start-Process powershell -ArgumentList '-NoExit','-Command',"Set-Location '$root\backend'; .\.venv\Scripts\Activate.ps1; uvicorn app.main:app --reload --host 0.0.0.0"
Start-Process powershell -ArgumentList '-NoExit','-Command',"Set-Location '$root\frontend'; ng serve --host 0.0.0.0"