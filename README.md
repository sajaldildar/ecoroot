# EcoRoot

EcoRoot is a desktop GUI app (Tkinter) for managing trees, locations, planning data, and user accounts.

## Entry Point
Run the main application via `ecoroot_app.py`. The file `main.py` is only a simple image viewer and will show a large image if present; it is not the app UI.

## Quick Start (PowerShell)

```powershell
# from the project folder
.\.venv\Scripts\Activate.ps1
python .\ecoroot_app.py
```

Or use the helper script:

```powershell
# one command to start the login interface
.\run.ps1
```

## Dependencies
- pillow
- cryptography
- matplotlib

Already installed in the provided venv. If needed:

```powershell
pip install -r requirements.txt
```
