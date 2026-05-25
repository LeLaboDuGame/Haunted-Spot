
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
pyinstaller launcher.py `
--onedir `
--name $BUILD_NAME_LAUNCHER `
--icon $ICON `

# =========================
# COPY SHARED FILES
# =========================
$FILES = @("licence", "README.md", "foundry", "assets", "src")

foreach ($f in $FILES) {
    Copy-Item ".\$f" -Destination $LAUNCHER_DIST -Recurse -Force
}

& "$LAUNCHER_DIST/$BUILD_NAME_LAUNCHER.exe"
