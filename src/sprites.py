import pygame
from config import *
import math
import random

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

    def get_sprite(self, x: int, y: int, width: int, height: int) -> pygame.Surface:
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
        sprite.set_colorkey(BLACK)
        return sprite

class Player(pygame.sprite.Sprite):
    """
    This class is a player object that will handle all player's functionalities
    """
    def __init__(self, game, x: int, y: int):
        """

        :param game: The game object that this player belongs to
        :param x: The initial x coordinate of the player's position
        :param y: The initial y coordinate of the player's position
        """
        self.game = game
        self._layer = PLAYER_LAYER
        self.groups = game.all_sprites
        pygame.sprite.Sprite.__init__(self, self.groups)

        self.x = x
        self.y = y

        self.x_change = 0
        self.y_change = 0

        self.width = PLAYER_SIZE
        self.height = PLAYER_SIZE

        #image_to_load = pygame.image.load("../resources/textures/Sprites/player.png")
        image_to_load = pygame.surface.Surface([self.width, self.height]) #Temporary to replace the non-existent image
        self.image = pygame.Surface([self.width, self.height])
        self.image.blit(image_to_load, (0, 0))

        self.rect = self.image.get_rect()
        self.rect.x = self.x * TILESIZE
        self.rect.y = self.y * TILESIZE

        self.facing = "down"

    def update(self):
        """
        This will update the player (position, sprite, etc...)
        """
        self.movements() # Take movements in consideration

        self.rect.x += self.x_change # Apply changes
        self.rect.y += self.y_change # Apply changes

        self.x_change = 0 # Reset variables
        self.y_change = 0 # Reset variables

    def movements(self):
        """
        This will check for pressed keys and take in consideration the movements implied
        """
        keys = pygame.key.get_pressed()
        if keys[pygame.K_LEFT] and not keys[pygame.K_RIGHT]:
            self.x_change -= PLAYER_SPEED
            self.facing = "left"
        if keys[pygame.K_RIGHT] and not keys[pygame.K_LEFT]:
            self.x_change += PLAYER_SPEED
            self.facing = "right"
        if keys[pygame.K_UP] and not keys[pygame.K_DOWN]:
            self.y_change -= PLAYER_SPEED
            self.facing = "up"
        if keys[pygame.K_DOWN] and not keys[pygame.K_UP]:
            self.y_change += PLAYER_SPEED
            self.facing = "down"


class Block(pygame.sprite.Sprite):
    """
    This class is an object that represents a tile that will collide with the player
        (right now it is only one block)
    """
    def __init__(self, game, x: int, y: int):
        """

        :param game: The game object that this block belongs to
        :param x: The initial x coordinate of the block
        :param y: The initial y coordinate of the block
        """
        self.game = game
        self._layer = BLOCK_LAYER
        self.groups = self.game.all_sprites, self.game.blocks
        pygame.sprite.Sprite.__init__(self, self.groups)

        self.x = x * TILESIZE
        self.y = y * TILESIZE
        self.width = TILESIZE
        self.height = TILESIZE

        self.image = pygame.Surface([self.width, self.height])
        self.image.fill(GRAY)

        self.rect = self.image.get_rect()
        self.rect.x = self.x
        self.rect.y = self.y
