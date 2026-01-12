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
        sprite.set_colorkey(BLACK) # I don't know if this works with sprites that are using black color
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

        # Check ./game.py:17 to remove the comment on this part
        # image_to_load = self.game.character_spritesheet.get_sprite(positionX, positionY, self.width, self.height)

        image_to_load = pygame.surface.Surface([self.width, self.height]) # Temporary to replace the non-existent image
        image_to_load.fill(GRAY) # Temporary
        self.image = pygame.Surface([self.width, self.height]) # Temporary
        self.image.blit(image_to_load, (0, 0)) # Temporary

        self.rect = self.image.get_rect()
        self.rect.x = self.x * TILESIZE
        self.rect.y = self.y * TILESIZE

        self.facing = "down"
        self.pos = pygame.math.Vector2(self.rect.center)  # just to get the pos



    def update(self):
        """
        This will update the player (position, sprite, etc...)
        """
        self.movements() # Take movements in consideration

        self.rect.x += self.x_change # Apply changes
        self.block_collisions('x') # Checks for block's collision
        self.rect.y += self.y_change # Apply changes
        self.block_collisions('y') # Checks for block's collision



        self.x_change = 0 # Reset variables
        self.y_change = 0 # Reset variables






    def block_collisions(self, axis: str):
        """
        This will check if the player collides with any block, if so
            the player will be correctly replaced outside the
            block's collider

        :param axis: The axis to check, either x or y
        """
        hits = pygame.sprite.spritecollide(self, self.game.blocks, False)
        if hits :
            if axis == 'x':
                if self.x_change > 0:
                    self.rect.x = hits[0].rect.left - self.width
                if self.x_change < 0:
                    self.rect.x = hits[0].rect.right

            if axis == 'y':
                if self.y_change > 0:
                    self.rect.y = hits[0].rect.top - self.height
                if self.y_change < 0:
                    self.rect.y = hits[0].rect.bottom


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

        # Check ./game.py:18 to remove the comment on this part
        # self.image = self.game.terrain_spritesheet.get_sprite(positionX, positionY, self.width, self.height)

        self.image = pygame.Surface([self.width, self.height]) # Temporary
        self.image.fill(BROWN) # Temporary

        self.rect = self.image.get_rect()
        self.rect.x = self.x
        self.rect.y = self.y


class Ground(pygame.sprite.Sprite):
    def __init__(self, game, x: int, y: int):
        self.game = game
        self._layer = GROUND_LAYER
        self.groups = self.game.all_sprites
        pygame.sprite.Sprite.__init__(self, self.groups)

        self.x = x * TILESIZE
        self.y = y * TILESIZE
        self.width = TILESIZE
        self.height = TILESIZE

        # self.image = self.game.terrain_spritesheet.get_sprite(posX, posY, self.width, self.height)
        self.image = pygame.Surface([self.width, self.height]) # Temporary
        self.image.fill(GREEN) # Temporary

        self.rect = self.image.get_rect()
        self.rect.x = self.x
        self.rect.y = self.y


