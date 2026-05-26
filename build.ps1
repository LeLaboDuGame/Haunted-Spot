
# =========================
# CONFIG
# =========================
$ICON = "assets/textures/icons/launcher_logo.ico"
$BUILD_NAME_LAUNCHER = "HauntedSpot"

$DIST = "./dist"
$LAUNCHER_DIST = "$DIST/$BUILD_NAME_LAUNCHER"

# =========================
# CLEAN OLD BUILD
# =========================
Remove-Item -Recurse -Force $DIST -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force "./build" -ErrorAction SilentlyContinue
Remove-Item -Force "*.spec" -ErrorAction SilentlyContinue

# =========================
# BUILD LAUNCHER
# =========================
pyinstaller launcher.pyw `
--onedir `
--name $BUILD_NAME_LAUNCHER `
--icon $ICON `

# =========================
# COPY SHARED FILES
# =========================


$FILES = @("licence", "README.md", "foundry", "assets", "src", "requirements.txt")

foreach ($f in $FILES) {
    Copy-Item ".\$f" -Destination $LAUNCHER_DIST -Recurse -Force
}


# =========================
# CREATE VENV + INSTALL REQUIREMENTS
# =========================

# Crée l'environnement virtuel
python -m venv "$LAUNCHER_DIST/.venv"

# Active le venv
& "$LAUNCHER_DIST/.venv/Scripts/Activate.ps1"

# Installe les dépendances
pip install -r "$LAUNCHER_DIST/requirements.txt"

& "$LAUNCHER_DIST/$BUILD_NAME_LAUNCHER.exe"