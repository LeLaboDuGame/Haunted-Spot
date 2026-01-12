import pygame
from pygame import rect

from config import *
from sprites import *
import math


class Ghost(pygame.sprite.Sprite):
    def __init__(self, game, x: int, y: int):

        self.game = game
        self._layer = PLAYER_LAYER
        self.groups = game.all_sprites, game.entities
        pygame.sprite.Sprite.__init__(self, self.groups)

        self.x = x
        self.y = y

        self.x_change = 0
        self.y_change = 0

        self.width = GHOST_SIZE
        self.height = GHOST_SIZE

        self.vision_radius = 200
        self.vision_angle = 60  # degree ( cone angle  )
        self.facing = pygame.math.Vector2(1, 0) # FACING RIGHT
        self.state = "IDLE"
        self.speed = 2


        # ////////////////////////////////////////////////////////////////////// temp

        image_to_load = pygame.Surface([self.width, self.height])  # Temporary to replace the non-existent image
        image_to_load.fill(PURPLE)  # Temporary
        self.image = pygame.Surface([self.width, self.height])  # Temporary
        self.image.blit(image_to_load, (0, 0))  # Temporary

        self.rect = self.image.get_rect()
        self.rect.x = self.x * TILESIZE
        self.rect.y = self.y * TILESIZE

        # //////////////////////////////////////////////////////////////////////
        # CHASE
        self.max_speed = 300  # fast at start (px/sec)
        self.min_speed = 60  # slow before giving up
        self.current_speed = 0

        self.chase_timer = 0
        self.chase_duration = 5000  # 7 seconds

    def update(self):
        """
        Behavior of the ghost : 2 phases

        -Roam / Idle : will wander around the map
        -Chase : will chase the player seen for 5 second degrading over time

        """

        player = self.game.player1

        # decrease timer


        if self.check_los(player) and self.state != "CHASE":


            self.chase_timer = self.chase_duration
            self.current_speed = self.max_speed
            self.state = "CHASE"



        if self.state == "CHASE":

            # Decrease chase timer
            self.chase_timer -= self.game.dt

            t = max(self.chase_timer / self.chase_duration, 0)

            self.current_speed = (
                    self.min_speed + (self.max_speed - self.min_speed) * t
            )

            self.chase(player)

            if self.x_change != 0 or self.y_change != 0:   #normalize the vector_facing if moving
                self.facing = pygame.math.Vector2(self.x_change, self.y_change).normalize()

            #END CHASE
            if self.chase_timer <= 0:
                self.state = "IDLE"
                self.current_speed = 0


        self.rect.x += self.x_change  # Apply changes
        self.block_collisions('x')  # Checks for block's collision
        self.rect.y += self.y_change  # Apply changes
        self.block_collisions('y')  # Checks for block's collision

        self.x_change = 0  # Reset variables
        self.y_change = 0  # Reset variables


    def draw(self, surface):
        pygame.draw.circle(surface, PURPLE, self.rect.center, self.vision_radius, 1)  # TEST LOS


        #////////////////////////////////////
        # DEBUGGING CONE OF VISION
        center = pygame.math.Vector2(self.rect.center)

        left_dir = self.facing.rotate(self.vision_angle / 2)
        right_dir = self.facing.rotate(-self.vision_angle / 2)

        left_point = center + left_dir * self.vision_radius
        right_point = center + right_dir * self.vision_radius

        pygame.draw.polygon(
            surface,
            PURPLE,
            [center, left_point, right_point],
            1
        )
        #////////////////////////////////////


        if self.state == "CHASE":
            pygame.draw.line(surface, PURPLE, self.rect.center, self.game.player1.rect.center, 1)

        #///////////////////////////////////////////



    def block_collisions(self, axis: str):
        """
        This will check if the player collides with any block, if so
            the player will be correctly replaced outside the
            block's collider

        :param axis: The axis to check, either x or y
        """
        return


    def check_los(self, target):
        """

        :param target:  Player

        line of sight in cone form

        :return:  if player in line of sight
        """
        start = pygame.math.Vector2(self.rect.center) # the ghost
        end = pygame.math.Vector2(target.rect.center) # the player

        to_target = end - start   #vector from ghost that points to the player
        distance = to_target.length() #distance between the ghost and the player



        pos = start.copy()

        # Check distance
        if distance > self.vision_radius or distance == 0:
            return False

        to_target = to_target.normalize()

        #check angle (inside cone)
        angle = self.facing.angle_to(to_target)
        if abs(angle) >= self.vision_angle / 2 :
            return False

        return True


    def chase(self, player):
        """
        Chase towards the player seen using vector

        if distance with the vector is 0, don't move

        :param player: player seen

        """
        vec_direction = pygame.math.Vector2(
            player.rect.centerx - self.rect.centerx,
            player.rect.centery - self.rect.centery
        )






        if vec_direction.length() == 0:
            return

        vec_direction = vec_direction.normalize()

        dt = self.game.dt / 1000 #ms into seconds

        self.x_change = vec_direction.x * self.current_speed * dt
        self.y_change = vec_direction.y * self.current_speed * dt

