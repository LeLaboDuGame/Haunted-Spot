# Dimensions
TILESIZE = 64 # Be sure it's the right value here
SCREEN_WIDTH = TILESIZE*16
SCREEN_HEIGHT = TILESIZE*9

FPS = 60

PLAYER_SIZE = 48 # I forgot the number, correct it

PLAYER_SPEED = 3

# Layers
PLAYER_LAYER = 2
BLOCK_LAYER = 1

# Colors
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
GRAY = (100, 100, 100)
RED = (255, 0, 0)
GREEN = (0, 255, 0)
BLUE = (0, 0, 255)
YELLOW = (255, 255, 0)


# Tilemap
tilemap = [
    "WWWWWWWWWWWWWWWW",
    "W..............W",
    "W.WWWWWWWWWWWW.W",
    "W...W.....W....W",
    "W...W...P.W....W",
    "W.........W....W",
    "W...WWWWWWW....W",
    "W..............W",
    "WWWWWWWWWWWWWWWW"
]