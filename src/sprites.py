import pygame
from src.config import *


class Spritesheet:
    """
    This class is a spritesheet object that implements utilities to use such files
        in an easier way.
    """

    def __init__(self, file: str):
        """
        :param file: The spritesheet image file
        """
        self.sheet = pygame.image.load(file).convert()

    def get_sprite(self, x: int, y: int, width: int, height: int) -> pygame.surface.Surface:
        """
        This will get a sprite from a spritesheet image and return it
        :param x: The column of the sprite
        :param y: The line of the sprite
        :param width: The width of each sprite in the spritesheet
        :param height: The height of each sprite in the spritesheet
        :return: The sprite image searched in the spritesheet
        """
        sprite = pygame.Surface([width, height])
        sprite.blit(self.sheet, (x, y), (x, y, width, height))
        # Check that later because a png can do the job sprite.set_colorkey("black") # I don't know if this works with sprites that are using black color
        return sprite


class Block(pygame.sprite.Sprite):
    """
    This class is an object that represents a tile that will collide with the player
        (right now it is only one block)
    """

    def __init__(self, x: int, y: int, *groups: pygame.sprite.LayeredUpdates):
        """
        :param x: The initial x coordinate of the block
        :param y: The initial y coordinate of the block
        """

        pygame.sprite.Sprite.__init__(self, *groups)
        self._layer = BLOCK_LAYER

        self.x = x * TILESIZE
        self.y = y * TILESIZE
        self.width = TILESIZE
        self.height = TILESIZE

        # Check ./game.py:18 to remove the comment on this part
        # self.image = self.game.terrain_spritesheet.get_sprite(positionX, positionY, self.width, self.height)
        self.image = pygame.Surface([self.width, self.height])  # Temporary
        self.image.fill("brown")  # Temporary

        self.rect = self.image.get_rect()
        self.rect.x = self.x
        self.rect.y = self.y




class Ground(pygame.sprite.Sprite):
    def __init__(self, x: int, y: int, *groups: pygame.sprite.LayeredUpdates):
        """
        :param x: The initial x coordinate of the ground sprite
        :param y: The initial y coordinate of the ground sprite
        :param groups: The groups of this sprite (ground)
        :param do_create_image: Boolean to know if loading images is needed or not.
        """
        pygame.sprite.Sprite.__init__(self, *groups)
        self._layer = GROUND_LAYER
        self.x = x * TILESIZE
        self.y = y * TILESIZE
        self.width = TILESIZE
        self.height = TILESIZE

        # self.image = self.game.terrain_spritesheet.get_sprite(posX, posY, self.width, self.height)
        self.image = pygame.Surface([self.width, self.height])  # Temporary
        self.image.fill("green")  # Temporary

        self.rect = self.image.get_rect()
        self.rect.x = self.x
        self.rect.y = self.y

