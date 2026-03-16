# Dimensions
TILESIZE = 16
SCREEN_WIDTH = TILESIZE * 64
SCREEN_HEIGHT = TILESIZE * 32

FPS = 60

PLAYER_WIDTH = 26
PLAYER_HEIGHT = 41

PLAYER_SPEED = 3

ATTACK_HEIGHT = 32
ATTACK_WIDTH = 24
ATTACK_RANGE = 20

VAMPIRE_SIZE = 50
VAMPIRE_SPEED = 3
VAMPIRE_ATTACK_DELAY = 3 * FPS # 3 seconds

# Layers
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
