# Make sure we run from the script's own directory
Set-Location -Path $PSScriptRoot

Write-Host "Check if python is installed..."
if (Get-Command python -ErrorAction SilentlyContinue)
{
    Write-Host "Python is installed."
}
else
{
    Write-Host "Python is not installed."
    Write-Host "Installing python..."
    winget install --id Python.Python.3.13 --exact --version 3.13.7
}

Write-Host "Check if pip is installed..."
if (Get-Command pip -ErrorAction SilentlyContinue)
{
    Write-Host "Pip is installed."
}
else
{
    Write-Host "Pip is not installed."
    Write-Host "Installing pip..."
    python -m ensurepip --default-pip
}

Write-Host "Installing requirement..."
Write-Host "Creating virtual environment..."
python -m venv .venv

Write-Host "Activating virtual environment..."
# Correct PowerShell activation script
& "$PSScriptRoot\venv\Scripts\Activate.ps1"

Write-Host "Installing requirements..."
pip install -r "$PSScriptRoot\requirements.txt"

Write-Host "Installation finished !"
continue