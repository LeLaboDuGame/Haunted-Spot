import math
import random
import pygame
from pygame import Vector2
from pyreverb.reverb import *

from src.config import GHOST_SIZE, SCREEN_WIDTH, SCREEN_HEIGHT



@ReverbManager.reverb_object_attribute
class Ghost(ReverbObject):
    """
    SERVER:
    - AI
    - movement
    - LOS
    - SyncVar updates

    CLIENT:
    - visual only
    """

    # =========================
    # INIT
    # =========================
    def __init__(self, pos, current_room_key, belonging_membership: int = None):

        self.pos = SyncVar(pos)
        self.current_room_key = SyncVar(current_room_key if current_room_key is not None else (0, 0))
        self.visible_room_keys = SyncVar([current_room_key] if current_room_key is not None else [(0, 0)])
        # these 2 are syncvar bcs i need them in network for debug but for now i cant put them in network
        # so the debug does not work, maybe with an update of pyreverb it may work
        self.facing = SyncVar((1.0, 0.0))
        self.state = SyncVar("SEARCH")

        super().__init__(init_args=[pos, current_room_key],
                         sync_vars={"pos": self.pos, "current_room_key": self.current_room_key,
                                    "visible_room_keys": self.visible_room_keys},
                         belonging_membership=belonging_membership)

        # ---- AI parameters (SERVER ONLY) ----
        self.vision_radius = 200
        self.vision_angle = 60

        self.max_speed = 4
        self.min_speed = 1
        self.current_speed = 0

        self.chase_duration = 300
        self.chase_timer = 0

        self.is_active = True
        self.respawn_timer = 0
        self.respawn_delay = 300  # 5 sec at 60 FPS

        x, y = self.pos.value
        self.home_pos = Vector2(x, y)
        self.last_player_pos = self.home_pos.copy()

        self.roam_radius = 120
        self.search_radius = 100

        self.roam_speed = 1 # calm search
        self.search_speed = 2 # agg. search

        self.rect = pygame.Rect(pos[0], pos[1], GHOST_SIZE, GHOST_SIZE)



        self.roam_node = None
        self.search_timer = 0
        self.search_duration = 1800

    # =========================
    # CLIENT INIT (VISUAL ONLY)
    # =========================
    def on_init_from_client(self):
        return



    # =========================
    # SERVER AI TICK
    # =========================
    def server_tick(self):
        """
        RUNS AI update loop

        Called manually on server.py
        """



        player = self.find_visible_player()
        see_player = player is not None

        # ==========================================
        # 1. PLAYER INTERACTION ( COLLISION )
        # ==========================================
        if not self.is_active:
            self.respawn_timer -= 1

            if self.respawn_timer <= 0:
                self.respawn()
            return

        if player and self.rect.colliderect(player.rect):
            self.on_touch_player() # need to add slow down for player
            # need to add effect on screen when on touch

        # ==========================================
        # 2. DETECTION → START CHASE
        # ==========================================
        if see_player:
            # Save last seen position
            self.last_player_pos = Vector2(player.rect.center)

            # Enter chase state
            self.state.value = "CHASE"

            # Reset chase timer
            self.chase_timer = self.chase_duration

        # ==========================================
        # 3. CHASE MODE
        # ==========================================
        if self.state.value == "CHASE":


            # If player is NOT visible anymore → SEARCH
            if not see_player:
                self.state.value = "SEARCH"
                self.search_timer = self.search_duration
                self.roam_node = None
                return

            # Speed slows down over time
            t = self.chase_timer / self.chase_duration
            self.current_speed = self.min_speed + (self.max_speed - self.min_speed) * t

            self.chase_timer -= 1

            # Move toward player
            self.move_towards(Vector2(player.rect.center), self.current_speed)

            return

        # ==========================================
        # 4. SEARCH MODE (Aggressive Roam)
        # ==========================================
        if self.state.value == "SEARCH":



            self.search_timer -= 1

            # Search ends → return to calm roaming
            if self.search_timer <= 0:
                self.state.value = "ROAM"
                self.roam_node = None
                return

            # Aggressive roaming around last player position
            self.roam(self.last_player_pos, self.search_radius, self.search_speed)
            return

        # ==========================================
        # 5. CALM ROAM MODE
        # ==========================================
        if self.state.value == "ROAM":

            self.roam(self.home_pos, self.roam_radius, self.roam_speed)




    # =========================
    # HELPERS (SERVER)
    # =========================
    def move_towards(self, target_pos, speed):
        """
        Move ghost toward a given target position.

        :param target_pos: Vector2 target
        :param speed: float
        """

        ghost_pos = Vector2(self.pos.value)
        direction = target_pos - ghost_pos

        # avoid div by 0
        if direction.length() == 0:
            return

        direction.normalize_ip()

        current_facing = Vector2(self.facing.value)

        # If first frame or invalid
        if current_facing.length() == 0:
            current_facing = direction

        # Interpolation factor
        rotation_speed = 0.1  # smaller = smoother

        # Interpolate
        new_facing = current_facing.lerp(direction, rotation_speed) # linear interpolation
        new_facing.normalize_ip() # normalize the smooth rotation



        # apply movement
        ghost_pos += new_facing * speed

        self.pos.value = [ghost_pos.x, ghost_pos.y]
        self.facing.value = (new_facing.x, new_facing.y)
        self.rect.center = (int(ghost_pos.x), int(ghost_pos.y))

    def find_visible_player(self):
        """
        Check all players.

        Return the first one inside the LOS cone
        """
        from src.entities.player import Player

        for player in ReverbManager.get_all_ro_by_type(Player):
            if not player.is_alive:
                continue
            if self.check_los(player):
                return player
        return None

    def on_touch_player(self):
        self.is_active = False
        self.respawn_timer = self.respawn_delay

    def check_los(self, player):
        """
        Line of sight = cone vision test.

        Return True if player is:
        - inside radius
        - inside vision angle
        """
        to_player = Vector2(player.rect.center) - Vector2(self.pos.value)

        # too far or already on the ghost
        if to_player.length() == 0 or to_player.length() > self.vision_radius:
            return False

        to_player.normalize_ip()
        facing = Vector2(self.facing.value)

        # check angle inside cone
        return abs(facing.angle_to(to_player)) < self.vision_angle / 2

    def chase(self, player):
        """
        Chase toward the player position
        """
        player_pos = Vector2(player.rect.center)
        self.move_towards(player_pos, self.current_speed)

    def roam(self, center, radius, speed):
        """
        Roam around a center point.

        Ghost picks a random node, then walks toward it.
        """

        ghost_pos = Vector2(self.pos.value)

        # Pick new node if None OR reached
        if self.roam_node is None or ghost_pos.distance_to(self.roam_node) < 10:
            self.roam_node = self.pick_roam_node(center, radius)

        self.move_towards(self.roam_node, speed)

    def pick_roam_node(self, center, radius):
        """
        Pick a random roam node from a center and a radius

        :param center: Vector2
        :param radius:  INT

        :return: Vector2
        """
        angle = random.uniform(0, math.tau)  # random angle
        distance = random.uniform(0, radius) # random distance

        offset = Vector2(math.cos(angle), math.sin(angle)) * distance
        point = center + offset

        point.x = max(center.x - radius, min(point.x, center.x + radius))
        point.y = max(center.y - radius, min(point.y, center.y + radius))

        return point

    def respawn(self):
        self.is_active = True

        # reset position (example: home)
        self.pos.value = [self.home_pos.x, self.home_pos.y]
        self.rect.center = (int(self.home_pos.x), int(self.home_pos.y))

        # reset state
        self.state.value = "ROAM"
        self.roam_node = None

    def client_update(self):
        x, y = self.pos.value
        new_pos = Vector2(x, y)

        # =========================
        # PREVIOUS POSITION TRACKING
        # =========================
        if not hasattr(self, "_prev_pos"):
            self._prev_pos = new_pos

        if not hasattr(self, "_debug_home_pos"):
            self._debug_home_pos = new_pos

        direction = new_pos - self._prev_pos

        if direction.length() > 0:
            direction.normalize_ip()
            self._debug_facing = direction

        self._prev_pos = new_pos
        self.rect.center = (int(x), int(y))


    def debug_draw(self, screen, camera):
        """
        this thing does not work for now i cant syncvar all the things i need for this
        function to work so for now it does not rly work

        Called on draw in game.py
        """
        # =========================
        # POSITION
        # =========================
        camera.draw_rect(screen, (0, 255, 0), self.rect)

        center = Vector2(self.rect.center)
        screen_center = camera.world_to_screen(center.x, center.y)

        facing = getattr(self, "_debug_facing", Vector2(1, 0))

        # =========================
        # VISION RADIUS
        # =========================
        """pygame.draw.circle(
            screen,
            (255, 0, 255),
            screen_center,
            self.vision_radius,
            1
        )"""

        # =========================
        # VISION CONE
        # =========================
        left = facing.rotate(self.vision_angle / 2)
        right = facing.rotate(-self.vision_angle / 2)

        left_point = center + left * self.vision_radius
        right_point = center + right * self.vision_radius

        pygame.draw.polygon(
            screen,
            (255, 0, 255),
            [
                screen_center,
                camera.world_to_screen(left_point.x, left_point.y),
                camera.world_to_screen(right_point.x, right_point.y)
            ],
            1
        )

        # =========================
        # HOME POSITION
        # =========================

        home = getattr(self, "_debug_home_pos", Vector2(self.rect.center))
        home_screen = camera.world_to_screen(home.x, home.y)

        pygame.draw.circle(
            screen,
            (0, 0, 255),
            home_screen,
            5
        )

        pygame.draw.circle(
            screen,
            (0, 0, 255),
            home_screen,
            self.roam_radius,
            1
        )


        # =========================
        # LAST PLAYER POS (SEARCH AREA)
        # =========================
        """ NOT WORKING
        fake_search = center + facing * 80
        search_screen = camera.world_to_screen(fake_search.x, fake_search.y)

        pygame.draw.circle(screen, (255, 255, 0), search_screen, 5)
        pygame.draw.circle(screen, (255, 255, 0), search_screen, self.search_radius, 1)"""

        # =========================
        # ROAM NODE (TARGET)
        # =========================

        """ NOT WORKING 
        node = getattr(self, "_debug_roam_node", center)
        node_screen = camera.world_to_screen(node.x, node.y)

        pygame.draw.circle(screen, (255, 0, 0), node_screen, 6)

        pygame.draw.line(
            screen,
            (255, 0, 0),
            screen_center,
            node_screen,
            1
        )"""

