# Dimensions
TILE_SIZES = 64
SCREEN_WIDTH = TILE_SIZES * 16
SCREEN_HEIGHT = TILE_SIZES * 9

FPS = 60
TICK_RATE = 60

PLAYER_SPEED = 3

# ------ GHOST ----------
GHOST_SIZE = 32
GHOST_CD_AFTER_RESPAWN = 1
GHOST_SPEEDS = {
    "ROAM": 1,
    "SEARCH": 2,
    "CHASE_MIN": 4,
    "CHASE_MAX": 6,
}

CHASE_DURATION = 5.0  # ghost stays in chase mode after losing sight
SEARCH_DURATION = 30.0  # ghost searches before returning to calm roam
RESPAWN_DELAY = 10.0  # ghost dispawn after touching a player

GHOST_VISION_RADIUS = 250  # how far the ghost can see
GHOST_VISION_ANGLE = 60  # angle in degree the ghost can see
GHOST_ROAM_RADIUS = 320  # Area around home for idle roaming
GHOST_SEARCH_RADIUS = 200

# ----- HUMAN SETTINGS -----
HUMAN_SIZE = (26, 41)
HUMAN_IFRAMES = 2
HUMAN_SPEED_BOOST_TIME = 3
HUMAN_SPEED_BOOST_MULT = 2.0
HUMAN_DASH_CHARGES = 1
HUMAN_DASH_SPEED = 12
HUMAN_DASH_DECAY = 0.88
HUMAN_DASH_MIN_SPEED = 0.5
HUMAN_DASH_RECHARGE = 6

HUMAN_SLOW_TIME = 1.5
HUMAN_SLOW_MULT = 0.4

# ----- PHANTOM SETTINGS -----
PHANTOM_SPEED_MULT = 0.15
PHANTOM_ALPHA = 80
RESURRECT_TIME = 6  # 5 seconds

# ----- VAMPIRE SETTINGS -----
VAMPIRE_SIZE = (32, 62)
VAMPIRE_ATTACK_DELAY = 5
ATTACK_WIDTH = 64
ATTACK_HEIGHT = 48
VAMPIRE_SLOW_TIME = 1.5
VAMPIRE_SLOW_MULT = 0.4
VAMPIRE_DASH_CHARGES = 2
VAMPIRE_DASH_SPEED = 10
VAMPIRE_DASH_DECAY = 0.92
VAMPIRE_DASH_MIN_SPEED = 0.5
VAMPIRE_DASH_RECHARGE = 5

import os
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETTINGS_PATH = os.path.join(_PROJECT_ROOT, "assets", "setting", "settings.json")
# --- LAST STAND ---
#Last stand appears only when there is 30 seconds remaining
VAMPIRE_LAST_STAND_SPEED_MULT = 1.2
VAMPIRE_LAST_STAND_ATTACK_MULT = 0.1
HUMAN_LAST_STAND_SPEED_MULT = 1.2

HUMAN_CHARACTER_NAMES = ["annie", "danzo", "felix", "fiora", "vampire"]

# ----- GAME MANAGER -----
GAME_LENGTH = 5 * 60

# ---- ITEMS -----
NUMBER_OF_ITEM = 10
HIDE_MAX_TIME = 10
NUMBER_OF_HIDDEN = 4
# DROP (not mandatory to be a sum = to 100, ex: two drops of 100% will be weighted evenly)
HEAL_ITEM_DROP = 25
DEBUG_ITEM_DROP = 0  # Put that to 0 normally, this is just to debug
SALTCELLAR_ITEM_DROP = 75
GARLIC_NECKLACE_ITEM_DROP = 75


# ---- GAME OVER ----
SUSPENSE_TIME = 2
SHOW_WINNER_DURING = 5

