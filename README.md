# Haunted Spot


## Haunted Spot is a 2D multiplayer survival horror game by **Nameless Squad**, somewhere between *Dead by Daylight* and *Among Us*.

---

- 🏚️ The action takes place in a carefully crafted haunted manor.  
- 🧛 One player becomes the **vampire**, hunting the others.  
- 🧒 Up to **4 other players** play as children, trying to gather clues to **exorcise the manor** and escape.  
- ⏱️ You only have **10 minutes** before the vampire inevitably catches up…

---

## Table of Contents:

- [🎮 Game Icon](#-game-icon)
- [👥 Team – Nameless Squad](#-team--nameless-squad)
- [Quick Start](#quick-start)
    - [1. Requirements](#1-requirements)
    - [2. Clone the Repository](#2-clone-the-repository)
    - [3. Create & Activate a Virtual Environment](#3-create--activate-a-virtual-environment)
    - [4. Install Python Dependencies](#4-install-python-dependencies)
- [Run the Game](#run-the-game)
- [Optional: Project Structure (Overview)](#optional-project-structure-overview)
- [Troubleshooting](#troubleshooting)
- [Website & Links](#website--links)
- [Authors](#authors)

---

### 🎮 Game Icon:

<p align="center">
  <img src="assets/textures/icons/launcher_logo.ico" alt="Haunted Spot gameplay screenshot" width="640">
</p>

### 👥 Team – Nameless Squad:

<p align="center">
  <img src="assets/textures/icons/nameless-squad-logo.png" alt="Nameless Squad logo" width="320">
</p>

---

## Quick Start:

### 1. Requirements:

- **Python 3.13+** (Python 3.14+ is not recommended)  
  Download: https://www.python.org/downloads/

On Windows, during installation, ensure **“Add Python to PATH”** is checked.
The Linux and macOS version of the game are not tested. It may not work.

---

### 2. Clone the Repository:
```shell
git clone https://github.com/LeLaboDuGame/Haunted-Spot cd Haunted-Spot
```
---

### 3. Create & Activate a Virtual Environment:

From inside the project folder:

#### Windows (PowerShell):
```powershell
powershell python -m venv venv 
.\venv\Scripts\activate
``` 

#### Linux / macOS (bash / zsh):
```bash
python -m venv venv 
source ./venv/bin/activate
``` 

You should now see `(venv)` in your terminal prompt.

---

### 4. Install Python Dependencies:
```bash
pip install --upgrade pip pip install -r requirements.txt
``` 

> **Note:** Do **not** use `installer.ps1` or `installer.crumpy.ps1` – they are deprecated / not supported.

---

## Run the Game:

Once your virtual environment is activated and dependencies are installed:
```bash
python launcher.py
``` 

This will start **Haunted Spot** via the main launcher script.

If your system has multiple Python versions, you may need to use:
```bash
python3 launcher.py
``` 

---

## Optional: Project Structure (Overview):

- `launcher.py` – Main entry point to start the game.  
- `assets/` – Art, sounds, and other game assets (manor, characters, UI…).  
- `src/` – Core game source code.  
- `foundry/` – Internal tools (e.g. for building maps/rooms).  
- `logs/` – Logs generated while the game runs.  
- `requirements.txt` – Python dependencies.

You usually only need to care about:

1. **Installing** (`pip install -r requirements.txt`)  
2. **Running** (`python launcher.py`)

---

## Troubleshooting:

- **Command not found: `python`**  
  - Use `python3` instead, or ensure Python is added to your system PATH.
- **Module not found / ImportError**  
  - Check that your virtual environment is activated and re-run  
    `pip install -r requirements.txt`.
  - Or install the missing module manually.
- **Still stuck?**  
  - Delete the `venv` folder, recreate the virtual environment, and reinstall dependencies.

---

## Website & Links:

- 🌐 Official site: **In progress**

- 🧪 GitHub repository:  
  https://github.com/LeLaboDuGame/Haunted-Spot

---

## Authors:
 ### Nameless Squad

- **Marwan Yousef** : Team Leader, Gameplay Programmer, Communication Director (direction générale, gameplay, comm’)
- **Adrien Dumontet** : Technical Director, Lead Programmer, Technical Artist (tech, code, intégration technique de l’art)
- **Naomi Ivanissevich Machado Zhao** : Art Director, Lead Game Designer/UX, Lead Artist (graphismes, animation, UI, design & UX, narration support)
- **Julien Allane-Allion** : Audio Director, Lead Musician/FX, AI Programmer, Narrative Designer & Lead Narrator (musique, sound design, IA, histoire/voix)
- **Marin Parent** : Communication Director, Web Programmer, Web Designer (site web, design web, communication)

---

Thank you for playing **Haunted Spot**!  
If you have feedback or issues, please open an issue on the repository or contact **Nameless Squad** via your preferred channel.

