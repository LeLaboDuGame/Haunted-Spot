# Dimensions
TILESIZE = 64
SCREEN_WIDTH = TILESIZE*16
SCREEN_HEIGHT = TILESIZE*9

FPS = 60

PLAYER_SIZE = 48
PLAYER_SPEED = 5

# Layers
PLAYER_LAYER = 3
BLOCK_LAYER = 2
GROUND_LAYER = 1

# Colors
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
GRAY = (100, 100, 100)
RED = (255, 0, 0)
GREEN = (0, 255, 0)
BLUE = (0, 0, 255)
YELLOW = (255, 255, 0)
PURPLE = (255, 0, 200)
BROWN = (139, 69, 19)


# Tilemap
tilemap = [
    "WWWWWWWWWWWWWWWW",
    "W..............W",
    "W.WWWWWWWWWWWW.W",
    "W...W.....W....W",
    "W...W...P.W....W",
    "W.........W....W",
    "W...WWWWWWW..G.W",   # ghost here
    "W..............W",
    "WWWWWWWWWWWWWWWW"
]

GHOST_SIZE = 32  # square 32x32
