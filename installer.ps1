Write-Host "Cloning PyReverb..."
git clone https://github.com/LeLaboDuGame/PyReverb

Write-Host "Venv activation..."
& ".\.venv\Scripts\Activate.ps1"

Write-Host "Pip update..."
python -m pip install --upgrade pip

Write-Host "Dependencies installations..."
pip install -r ".\PyReverb\requirements.txt"

Write-Host "Installation of PyReverb..."
pip install -e ".\PyReverb"

Write-Host "`nPyReverb installed !"