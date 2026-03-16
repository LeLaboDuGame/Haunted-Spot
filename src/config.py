# Dimensions
TILESIZE = 16
SCREEN_WIDTH = TILESIZE * 16
SCREEN_HEIGHT = TILESIZE * 9

FPS = 60

PLAYER_SIZE = 48
PLAYER_SPEED = 3

BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
GRAY = (100, 100, 100)
RED = (255, 0, 0)
GREEN = (0, 255, 0)
BLUE = (0, 0, 255)
YELLOW = (255, 255, 0)
PURPLE = (255, 0, 200)
BROWN = (139, 69, 19)

GHOST_SIZE = 32 # 32x32 square

# Layers
GHOST_LAYER = 4
PLAYER_LAYER = 3
BLOCK_LAYER = 2
GROUND_LAYER = 1

# Tilemap
TILEMAP = [
    [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 3, 1, 2, 2, 2, 1, 1, 1, 0],
    [0, 3, 3, 3, 3, 2, 1, 1, 1, 0],
    [0, 1, 1, 2, 2, 2, 1, 1, 1, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
]

FILENAME0 = "purple-brick.png"
FILENAME1 = "checkered1.png"
FILENAME2 = "fancay-lilac.png"
FILENAME3 = "fancy-floor-blue.png"
