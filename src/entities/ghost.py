import pygame
from pyreverb.reverb import *
from pygame import Vector2

from src.config import GHOST_SIZE


from src.sprites import *
import math


@ReverbManager.reverb_object_attribute
class Ghost(ReverbObject):
    def __init__(self, x: int, y: int):


        self._layer = GHOST_LAYER


        self.pos = SyncVar(Vector2(x, y))

        self.x_change = 0
        self.y_change = 0

        self.width = GHOST_SIZE
        self.height = GHOST_SIZE

        self.vision_radius = 200
        self.vision_angle = 60  # degree ( cone angle  )
        self.facing = SyncVar(Vector2(1, 0))  # FACING RIGHT
        self.state = SyncVar("IDLE")
        self.speed = 2  # IDLE SPEED



        super().__init__(self.pos, self.facing, self.state)

        # CHASE
        self.max_speed = 6  # fast at start (px/sec)
        self.min_speed = 2  # slow before giving up
        self.current_speed = 0

        self.chase_timer = 0
        self.chase_duration = 300 # At 60 FPS 5sec = 300 Frames

        # ROAMING
        self.home_pos = self.pos.get().copy()  # spawn point

        self.roam_radius = 120  # calm roaming radius
        self.search_radius = 100  # after chase radius

        self.roam_speed = 1
        self.search_speed = 2

        self.roam_node = None

        self.search_timer = 0
        self.search_duration = 1800  # at 60 FPS 30sec = 1800 frames

    def on_init_from_client(self):
        from src.utils.tilesmanager import TilesManager

        pygame.sprite.Sprite.__init__(
            self,
            TilesManager.ALL_SPRITES_GROUP,
            TilesManager.ENTITIES_GROUP
        )
        self.image = pygame.Surface((self.width, self.height))
        self.image.fill(PURPLE)

        self.rect = self.image.get_rect()
        self.rect.topleft = self.pos.get()

    def find_visible_player(self):
        from src.entities.player import Player # local import to avoid loop with tile_manager

        for player in ReverbManager.get_all_ro_by_type(Player):
            if not player.is_alive:
                continue

            if self.check_los(player) :
                return player

        return None


    def update(self):
        """
        Behavior of the ghost : 2 phases

        -Roam / Idle : will wander around the map
        -Chase : will chase the player seen for 5 second degrading over time

        """
        if hasattr(self, "rect"): # check if server has self.rect
            self.rect.topleft = self.pos.get()

        if not self.is_server(): # To only run server side
            return

        player = self.find_visible_player()
        see_player = player is not None # None = False, player = True





        if see_player and self.state.get() != "CHASE":


            self.chase_timer = self.chase_duration
            self.current_speed = self.max_speed
            self.state.set("CHASE")


            self.search_timer = self.search_duration
            self.roam_node = None


        if see_player:
            self.last_player_pos = Vector2(player.rect.center)


        if self.state.get() == "CHASE" and player:

            # Decrease chase timer
            self.chase_timer -= 1

            t = max(self.chase_timer / self.chase_duration, 0) # time value in percentage

            self.current_speed = (
                    self.min_speed + (self.max_speed - self.min_speed) * t
            )

            self.chase(player)

            if self.x_change != 0 or self.y_change != 0:   #normalize the vector_facing if moving
                self.facing.set(Vector2(self.x_change, self.y_change).normalize())

            #END CHASE
            if self.chase_timer <= 0:
                self.state.set("IDLE")
                self.current_speed = 0


        if self.state.get() == "IDLE" :

            if self.search_timer > 0: # SEARCHING AROUND LAST PLAYER

                self.search_timer -=  1

                self.roam(self.last_player_pos, self.search_radius)

            else :  # CALM ROAMING AROUND HOME_POS

                self.roam(self.home_pos, self.roam_radius)



        self.pos.set( self.pos.get() + Vector2(self.x_change, self.y_change) ) # Apply changes




        if self.x_change != 0 or self.y_change != 0:
            self.facing.set( Vector2(self.x_change, self.y_change).normalize() )

        self.x_change = 0  # Reset variables
        self.y_change = 0  # Reset variables




    def draw(self, surface):
        pygame.draw.circle(surface, PURPLE, self.rect.center, self.vision_radius, 1)  # TEST LOS


        #////////////////////////////////////
        # DEBUGGING CONE OF VISION
        center = pygame.math.Vector2(self.rect.center)

        facing = self.facing.get()

        left_dir = facing.rotate(self.vision_angle / 2)
        right_dir = facing.rotate(-self.vision_angle / 2)

        left_point = center + left_dir * self.vision_radius
        right_point = center + right_dir * self.vision_radius

        pygame.draw.polygon(
            surface,
            PURPLE,
            [center, left_point, right_point],
            1
        )
        #////////////////////////////////////
        # DEBUG CHASE


        #pygame.draw.line(surface, PURPLE, self.rect.center, self.game.player1.rect.center, 1)

        #///////////////////////////////////////////
        # DEBUGGING ROAM
        if self.roam_node != None:
            pygame.draw.circle(surface, PURPLE, self.roam_node, 10, 10)

        if self.search_timer > 0:  # SEARCHING AROUND LAST PLAYER
            pygame.draw.circle(surface, BLUE, self.last_player_pos, self.roam_radius, 1)  # ROAMING AFTER PLAYER

        else:  # CALM ROAMING AROUND HOME_POS

            pygame.draw.circle(surface, BLUE, self.home_pos, self.roam_radius, 1) # CALM ROAMING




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
        start = self.pos.get() # the ghost
        end = pygame.math.Vector2(target.rect.center) # the player

        to_target = end - start   #vector from ghost that points to the player
        distance = to_target.length() #distance between the ghost and the player





        # Check distance
        if distance > self.vision_radius or distance == 0:
            return False

        to_target = to_target.normalize()



        #check angle (inside cone)
        facing = self.facing.get()
        angle = facing.angle_to(to_target)

        if abs(angle) >= self.vision_angle / 2 :
            return False

        return True




    def chase(self, player):
        """
        Chase towards the player seen using vector

        if distance with the vector is 0, don't move

        :param player: player seen

        """
        start = self.pos.get()

        end = pygame.math.Vector2(player.rect.center)

        vec_direction = end - start

        if vec_direction.length() == 0:
            return

        vec_direction = vec_direction.normalize()



        self.x_change = vec_direction.x * self.current_speed
        self.y_change = vec_direction.y * self.current_speed


    def pick_roam_node(self, center, radius):
        angle = random.uniform(0, math.tau) # PICK  A RANDOM ANGLE
        distance = random.uniform(0, radius) # PICK A RANDOM DISTANCE

        offset = pygame.math.Vector2(  # OFFSET FROM THE CENTER
            math.cos(angle),
            math.sin(angle)
        ) * distance

        point = center + offset

        point.x = max(0, min(point.x, SCREEN_WIDTH) )
        point.y = max(0, min(point.y, SCREEN_HEIGHT) )

        return point

    def roam(self, center, radius):

        curr_pos = self.pos.get() # pos of ghost

        # if there is no node or if the new node is close
        if self.roam_node == None or curr_pos.distance_to(self.roam_node) < 10:

            self.roam_node = self.pick_roam_node(center, radius)

        direction = self.roam_node - curr_pos

        if direction.length() == 0:
            return

        direction = direction.normalize()



        if self.search_timer > 0:
            speed = self.search_speed # SEARCH AFTER SEEN A PLAYER
        else:
            speed = self.roam_speed # CALM ROAMING



        self.x_change = direction.x * speed

        self.y_change = direction.y * speed



