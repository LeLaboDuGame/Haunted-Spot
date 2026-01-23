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
            state = "IDLE"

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

        self.max_speed = 6
        self.min_speed = 2
        self.current_speed = 0

        self.chase_duration = 300
        self.chase_timer = 0

        self.home_pos = Vector2(self.pos.get())
        self.last_player_pos = self.home_pos.copy()

        self.roam_radius = 120
        self.search_radius = 100

        self.roam_speed = 1
        self.search_speed = 2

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
        Runs ONE AI step on the SERVER.
        Must be called from server.py.
        """
        player = self.find_visible_player()
        see_player = player is not None

        direction = Vector2()

        # -------- STATE TRANSITIONS --------
        if see_player and self.state.get() != "CHASE":
            self.state.set("CHASE")
            self.chase_timer = self.chase_duration
            self.current_speed = self.max_speed
            self.search_timer = self.search_duration
            self.roam_node = None

        if see_player:
            self.last_player_pos = Vector2(player.rect.center)

        # -------- CHASE --------
        if self.state.get() == "CHASE" and player:
            self.chase_timer -= 1

            t = max(self.chase_timer / self.chase_duration, 0)
            self.current_speed = (
                self.min_speed + (self.max_speed - self.min_speed) * t
            )

            direction = self.chase(player)

            if self.chase_timer <= 0:
                self.state.set("IDLE")
                self.current_speed = 0

        # -------- IDLE / SEARCH --------
        if self.state.get() == "IDLE":
            if self.search_timer > 0:
                self.search_timer -= 1
                direction = self.roam(self.last_player_pos, self.search_radius)
                self.current_speed = self.search_speed
            else:
                direction = self.roam(self.home_pos, self.roam_radius)
                self.current_speed = self.roam_speed

        # -------- APPLY MOVEMENT --------
        if direction.length() > 0:
            direction.normalize_ip()

            move = direction * self.current_speed

            pos = Vector2(self.pos.get())
            pos += move
            self.pos.set([pos.x, pos.y])

            self.facing.set([direction.x, direction.y])

    # =========================
    # HELPERS (SERVER)
    # =========================
    def find_visible_player(self):
        from src.entities.player import Player

        for player in ReverbManager.get_all_ro_by_type(Player):
            if not player.is_alive:
                continue
            if self.check_los(player):
                return player
        return None

    def check_los(self, player):
        to_player = Vector2(player.rect.center) - Vector2(self.pos.get())

        if to_player.length() == 0 or to_player.length() > self.vision_radius:
            return False

        to_player.normalize_ip()
        facing = Vector2(self.facing.get())

        return abs(facing.angle_to(to_player)) < self.vision_angle / 2

    def chase(self, player):
        ghost_pos = Vector2(self.pos.get())
        player_pos = Vector2(player.rect.center)

        direction = player_pos - ghost_pos

        if direction.length() == 0:
            return Vector2()

        return direction


    def roam(self, center, radius) -> Vector2:
        curr_pos = Vector2(self.pos.get())

        if self.roam_node is None or curr_pos.distance_to(self.roam_node) < 10:
            self.roam_node = self.pick_roam_node(center, radius)

        return self.roam_node - curr_pos

    def pick_roam_node(self, center, radius):
        angle = random.uniform(0, math.tau)
        distance = random.uniform(0, radius)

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
        # ROAM NODE (TARGET POINT)
        # -------------------------
        if ReverbManager.IS_HOST and ghost.roam_node is not None:
            pygame.draw.circle(
                surface,
                (255, 0, 255),
                ghost.roam_node,
                6,
                2
            )
        # -------------------------
        # SEARCH / ROAM RADIUS
        # -------------------------
        if ghost.search_timer > 0:
            # searching last player position
            pygame.draw.circle(
                surface,
                (0, 0, 255),
                ghost.last_player_pos,
                ghost.search_radius,
                1
            )
        else:
            # calm roaming around home
            pygame.draw.circle(
                surface,
                (0, 0, 255),
                ghost.home_pos,
                ghost.roam_radius,
                1
            )