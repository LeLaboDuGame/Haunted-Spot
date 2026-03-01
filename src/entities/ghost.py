import math
import random
import pygame
from pygame import Vector2
from pyreverb.reverb import *

from src.config import GHOST_SIZE, SCREEN_WIDTH, SCREEN_HEIGHT
from src.sprites import PURPLE, GHOST_LAYER, BLUE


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
    def __init__(self, pos, facing=None, state=None, belonging_membership=None):
        pos = Vector2(pos)

        if facing is None:
            facing = [1.0, 0.0]
        if state is None:
            state = "SEARCH"

        # ---- SyncVars (JSON-safe) ----
        self.pos = SyncVar([pos.x, pos.y])
        self.facing = SyncVar(list(facing))
        self.state = SyncVar(state)

        super().__init__(
            self.pos,
            self.facing,
            self.state,
            belonging_membership=belonging_membership
        )

        # ---- AI parameters (SERVER ONLY) ----
        self.vision_radius = 200
        self.vision_angle = 60

        self.max_speed = 4
        self.min_speed = 1
        self.current_speed = 0

        self.chase_duration = 300
        self.chase_timer = 0

        x, y = self.pos.get()
        self.home_pos = Vector2(x, y)
        self.last_player_pos = self.home_pos.copy()

        self.roam_radius = 120
        self.search_radius = 100

        self.roam_speed = 1 # calm search
        self.search_speed = 2 # agg. search

        self.roam_node = None
        self.search_timer = 0
        self.search_duration = 1800

    # =========================
    # CLIENT INIT (VISUAL ONLY)
    # =========================
    def on_init_from_client(self):


        from src.utils.tilesmanager import TilesManager
        GhostSprite(
            self,
            TilesManager.ALL_SPRITES_GROUP,
            TilesManager.ENTITIES_GROUP
        )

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
        # 1. DETECTION → START CHASE
        # ==========================================
        if see_player:
            # Save last seen position
            self.last_player_pos = Vector2(player.rect.center)

            # Enter chase state
            self.state.set("CHASE")

            # Reset chase timer
            self.chase_timer = self.chase_duration

        # ==========================================
        # 2. CHASE MODE
        # ==========================================
        if self.state.get() == "CHASE":

            # If player is NOT visible anymore → SEARCH
            if not see_player:
                self.state.set("SEARCH")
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
        # 3. SEARCH MODE (Aggressive Roam)
        # ==========================================
        if self.state.get() == "SEARCH":


            self.search_timer -= 1

            # Search ends → return to calm roaming
            if self.search_timer <= 0:
                self.state.set("ROAM")
                self.roam_node = None
                return

            # Aggressive roaming around last player position
            self.roam(self.last_player_pos, self.search_radius, self.search_speed)
            return

        # ==========================================
        # 4. CALM ROAM MODE
        # ==========================================
        if self.state.get() == "ROAM":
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

        ghost_pos = Vector2(self.pos.get())
        direction = target_pos - ghost_pos

        # avoid div by 0
        if direction.length() == 0:
            return

        direction.normalize_ip()

        # apply movement
        ghost_pos += direction * speed

        self.pos.set([ghost_pos.x, ghost_pos.y])
        self.facing.set([direction.x, direction.y])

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

    def check_los(self, player):
        """
        Line of sight = cone vision test.

        Return True if player is:
        - inside radius
        - inside vision angle
        """
        to_player = Vector2(player.rect.center) - Vector2(self.pos.get())

        # too far or already on the ghost
        if to_player.length() == 0 or to_player.length() > self.vision_radius:
            return False

        to_player.normalize_ip()
        facing = Vector2(self.facing.get())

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

        ghost_pos = Vector2(self.pos.get())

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

        point.x = max(0, min(point.x, SCREEN_WIDTH))
        point.y = max(0, min(point.y, SCREEN_HEIGHT))

        return point



# =========================
# CLIENT SPRITE
# =========================
class GhostSprite(pygame.sprite.Sprite):
    def __init__(self, ghost, *groups):
        super().__init__(*groups)

        self.ghost = ghost
        self._layer = GHOST_LAYER

        self.image = pygame.Surface((GHOST_SIZE, GHOST_SIZE))
        self.image.fill(PURPLE)
        self.rect = self.image.get_rect()

    def update(self):
        x, y = self.ghost.pos.get()
        self.rect.topleft = (x, y)

    def draw(self, surface):
        """
        (this function does not get called automatically
            it gets called manually in game.py, in function->draw)

        FUNCTION to debug the ghost sprite.

        """

        ghost = self.ghost

        center = Vector2(self.rect.center)
        facing = Vector2(ghost.facing.get())

        # -------------------------
        # VISION RADIUS
        # -------------------------
        pygame.draw.circle(
            surface,
            PURPLE,
            center,
            ghost.vision_radius,
            1
        )

        # -------------------------
        # VISION CONE
        # -------------------------
        left = facing.rotate(ghost.vision_angle / 2)
        right = facing.rotate(-ghost.vision_angle / 2)

        pygame.draw.polygon(
            surface,
            PURPLE,
            [
                center,
                center + left * ghost.vision_radius,
                center + right * ghost.vision_radius
            ],
            1
        )

        # -------------------------
        # ROAM NODE -> In game.py
        # -------------------------

        # -------------------------
        # ROAM AREA -> In game.py
