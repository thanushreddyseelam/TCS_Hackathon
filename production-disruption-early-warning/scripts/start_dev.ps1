# Start FastAPI backend and React Vite frontend concurrently
$root = Split-Path -Parent $PSScriptRoot
Start-Process -WorkingDirectory $root -FilePath "$root\.venv\Scripts\python.exe" -ArgumentList "-m uvicorn backend.main:app --host 127.0.0.1 --port 8000"
Start-Process -WorkingDirectory "$root\frontend" -FilePath "npm" -ArgumentList "run dev"
Write-Host "Backend running at http://127.0.0.1:8000/docs | Frontend running at http://localhost:5173"
