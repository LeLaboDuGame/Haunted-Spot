from time import sleep

import pygame
from config import *
from sprites import *
import math
import random

class Ghost(pygame.sprite.Sprite):
    def __init__(self, game, x: int, y: int):

        self.game = game
        self._layer = PLAYER_LAYER
        self.groups = game.all_sprites
        pygame.sprite.Sprite.__init__(self, self.groups)

        self.x = x
        self.y = y

        self.x_change = 0
        self.y_change = 0

        self.width = GHOST_SIZE
        self.height = GHOST_SIZE

        self.vision_radius = 150
        self.LOS = bool
        self.state = "IDLE"
        self.speed = 1


        # ////////////////////////////////////////////////////////////////////// temp

        image_to_load = pygame.surface.Surface([self.width, self.height])  # Temporary to replace the non-existent image
        image_to_load.fill(PURPLE)  # Temporary
        self.image = pygame.Surface([self.width, self.height])  # Temporary
        self.image.blit(image_to_load, (0, 0))  # Temporary

        self.rect = self.image.get_rect()
        self.rect.x = self.x * TILESIZE
        self.rect.y = self.y * TILESIZE

        # //////////////////////////////////////////////////////////////////////

        self.pos = pygame.math.Vector2(self.rect.center)

        self.facing = "down"

    def update(self):

        player = self.game.player1

        self.rect.x += self.x_change  # Apply changes
        self.block_collisions('x')  # Checks for block's collision
        self.rect.y += self.y_change  # Apply changes
        self.block_collisions('y')  # Checks for block's collision

        if self.check_los(player):
            self.state = "CHASE"
        else :
            self.state = "IDLE"

        if self.state == "CHASE":
            self.chase(player)

        self.x_change = 0  # Reset variables
        self.y_change = 0  # Reset variables


    def draw(self, surface):
        pygame.draw.circle(surface, PURPLE, self.rect.center, self.vision_radius, 1)  # TEST LOS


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

    def check_los(self, target):
        start = pygame.math.Vector2(self.rect.center)
        end = pygame.math.Vector2(target.rect.center)

        if start.distance_to(end) < self.vision_radius:
            return False

        return True

    def chase(self, player):
        vec_direction = player.pos - self.pos
        if vec_direction.length() == 0:
            return

        vec_direction = vec_direction.normalize()
        self.pos += vec_direction * self.speed
        self.rect.center = (int(self.pos.x), int(self.pos.y))  # self.pos

