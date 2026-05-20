import math

import pygame
from pygame import Vector2
from pyreverb.reverb import *

from src.config import GHOST_SIZE, TICK_RATE, GHOST_CD_AFTER_RESPAWN, GHOST_SPEEDS, GHOST_SEARCH_RADIUS, \
    GHOST_ROAM_RADIUS, GHOST_VISION_RADIUS, GHOST_VISION_ANGLE
from src.entities.human import Human
from src.utils.animation import Animator, Animation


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
    def __init__(self, pos, belonging_membership: int = None):

        # =========================
        # NETWORK SYNC VARIABLES
        # =========================
        self.pos = SyncVar(pos)

        self.facing = SyncVar((1.0, 0.0))
        self.state = SyncVar("SEARCH")

        self.roam_node = SyncVar(None)

        super().__init__(
            init_args=[pos],
            sync_vars={
                "pos": self.pos,
                "facing": self.facing,
                "state": self.state,
                "roam_node": self.roam_node
            },
            belonging_membership=belonging_membership
        )

        # =========================
        # MOVEMENT / CHASE STATE
        # =========================
        # Current movement speed (mainly used during chase interpolation)
        self.current_speed = 0

        # How long the ghost stays in chase mode (in frames)
        self.chase_duration = 300
        self.chase_timer = 0

        # =========================
        # LIFE / RESPAWN SYSTEM
        # =========================
        self.is_active = True  # If False → ghost is "disabled" (after hitting player)

        self.respawn_timer = 0
        self.respawn_delay = 300  # Delay before reactivating (~5 sec at 60 FPS)

        # =========================
        # POSITION MEMORY
        # =========================

        x, y = self.pos.value
        self.home_pos = Vector2(x, y)

        # Last known player position (used for SEARCH behavior)
        self.last_player_pos = self.home_pos.copy()

        # Durations (in frames)
        self.chase_duration = 300
        self.search_duration = 1800
        self.respawn_delay = 300

        # =========================
        # COLLISION / ANIMATION
        # =========================
        # Rectangle used for collision detection and rendering
        self.rect = pygame.Rect(pos[0], pos[1], GHOST_SIZE, GHOST_SIZE)

        self.animator: Animator = None
        # Create a temporary transparent image so the ghost can be safely drawn
        # before its real animation loads (on_init_from_client runs later in another thread).
        # Without this, self.image could be None and cause crashes or visual glitches.
        self.image: pygame.Surface = pygame.Surface((GHOST_SIZE, GHOST_SIZE), pygame.SRCALPHA)

        self.rect: pygame.Rect = self.image.get_rect()
        self.rect.x = self.pos.value[0]
        self.rect.y = self.pos.value[1]

        # =========================
        # AI RUNTIME STATE
        # =========================
        # Current roaming target point
        # self.roam_node = None

        # Search mode timer countdown
        self.search_timer = 0
        self.search_duration = 1800

        self.cone_surface: pygame.Surface = None

    # =========================
    # CLIENT INIT (VISUAL ONLY)
    # =========================
    def on_init_from_client(self):
        # =========================
        # LOAD ANIMATIONS
        # =========================
        base = "assets/textures/characters/ghost"

        try:
            self.animator = Animator(
                move=Animation(*[f"{base}/ghost-animation{i}.png" for i in range(1, 5)]),
                idle=Animation(*[f"{base}/ghost-idle-animation{i}.png" for i in range(1, 7)])
            )
            print("Ghost animator loaded successfully")

        except Exception as e:
            print("Ghost animation FAILED to load:", e)
            self.animator = None
            return

        # =========================
        # INITIAL FRAME
        # =========================
        self.animator.play("idle")

        self.image = self.animator.get_current_frame()

        # Reset rect to match sprite size
        self.rect = self.image.get_rect()
        self.rect.center = self.pos.value
        self.cone_surface = pygame.Surface((GHOST_VISION_RADIUS, GHOST_VISION_RADIUS), pygame.SRCALPHA)
        self.draw_filled_arc(self.cone_surface, pygame.Color(255, 0, 0, 200),
                             self.cone_surface.get_rect().bottomright, GHOST_VISION_RADIUS, GHOST_VISION_ANGLE*2)

    @staticmethod
    def draw_filled_arc(surface, color, center, radius, angle_deg):
        points = [center]

        start = math.radians(-90 - angle_deg / 2)
        end = math.radians(-90 + angle_deg / 2)

        for i in range(50):
            t = start + (end - start) * i / 49
            x = center[0] + math.cos(t) * radius
            y = center[1] + math.sin(t) * radius
            points.append((x, y))

        pygame.draw.polygon(surface, color, points)

    def on_init_from_server(self):
        self.update()

    # =========================
    # SERVER AI TICK
    # =========================
    def update(self):
        """
        RUNS AI update loop

        Called manually on server.py
        """
        while self.is_alive:
            player = self.find_visible_player()
            see_player = player is not None

            # ==========================================
            # 1. PLAYER INTERACTION ( COLLISION )
            # ==========================================
            if not self.is_active:
                self.respawn_timer -= 1

                if self.respawn_timer <= 0:
                    self.respawn()
            else:

                if player and self.rect.colliderect(player.rect):
                    self.on_touch_player()  # need to add slow down for player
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
                        self.roam_node.value = None
                    else:

                        # Speed slows down over time
                        t = self.chase_timer / self.chase_duration
                        self.current_speed = GHOST_SPEEDS["CHASE_MIN"] + (
                                GHOST_SPEEDS["CHASE_MAX"] - GHOST_SPEEDS["CHASE_MIN"]) * t

                        self.chase_timer -= 1

                        # Move toward player
                        self.move_towards(Vector2(player.rect.center), self.current_speed)



                # ==========================================
                # 4. SEARCH MODE (Aggressive Roam)
                # ==========================================
                elif self.state.value == "SEARCH":

                    self.search_timer -= 1

                    # Search ends → return to calm roaming
                    if self.search_timer <= 0:
                        self.state.value = "ROAM"
                        self.roam_node.value = None
                    else:

                        # Aggressive roaming around last player position
                        self.roam(self.last_player_pos, GHOST_SEARCH_RADIUS, GHOST_SPEEDS["SEARCH"])


                # ==========================================
                # 5. CALM ROAM MODE
                # ==========================================
                elif self.state.value == "ROAM":
                    self.roam(self.home_pos, GHOST_ROAM_RADIUS, GHOST_SPEEDS["ROAM"])
                time.sleep(1 / TICK_RATE)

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

        distance = direction.length()

        # avoid div by 0
        if distance == 0:
            return

        if distance < speed:
            ghost_pos = target_pos
            self.pos.value = [ghost_pos.x, ghost_pos.y]
            self.rect.center = (int(ghost_pos.x), int(ghost_pos.y))
            return

        direction.normalize_ip()

        current_facing = Vector2(self.facing.value)

        # If first frame or invalid
        if current_facing.length() == 0:
            current_facing = direction

        # Interpolation factor
        rotation_speed = 0.12  # smaller = smoother

        angle_diff = current_facing.angle_to(direction)

        if abs(angle_diff) < 5:
            new_facing = direction
        else:
            new_facing = current_facing.lerp(direction, rotation_speed)  # linear interpolation
            new_facing.normalize_ip()  # normalize the smooth rotation

        # apply movement
        ghost_pos += direction * speed

        self.pos.value = [ghost_pos.x, ghost_pos.y]
        self.facing.value = (new_facing.x, new_facing.y)
        self.rect.center = (int(ghost_pos.x), int(ghost_pos.y))

    def find_visible_player(self) -> "Human | None":
        """
        Check all players.

        :return: the first one inside the LOS cone
        """

        for human in ReverbManager.get_all_ro_by_type(Human):
            if human.is_dead:
                continue
            if self.check_los(human):
                return human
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
        if to_player.length() == 0 or to_player.length() > GHOST_VISION_RADIUS:
            return False

        to_player.normalize_ip()
        facing = Vector2(self.facing.value)

        # check angle inside cone
        return abs(facing.angle_to(to_player)) < GHOST_VISION_ANGLE / 2

    def roam(self, center, radius, speed):
        """
        Roam around a center point.

        Ghost picks a random node, then walks toward it.
        """

        ghost_pos = Vector2(self.pos.value)

        if (
                self.roam_node.value is None
                or ghost_pos.distance_to(Vector2(self.roam_node.value)) < 10
        ):
            node = self.pick_roam_node(center, radius)
            self.roam_node.value = [node.x, node.y]

        target = Vector2(self.roam_node.value)
        self.move_towards(target, speed)

    def pick_roam_node(self, center, radius):
        """
        Pick a random roam node from a center and a radius

        :param center: Vector2
        :param radius:  INT

        :return: Vector2
        """
        angle = random.uniform(0, math.tau)  # random angle
        distance = random.uniform(0, radius)  # random distance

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
        self.roam_node.value = None
        time.sleep(GHOST_CD_AFTER_RESPAWN)

    def client_update(self):
        if not self.is_active:
            return

        if self.animator is None:  # stop update if no animation
            return

            # Position
        x, y = self.pos.value
        self.rect.center = (int(x), int(y))

        # Animation based on state
        state = self.state.value

        if state in ("CHASE", "SEARCH"):
            self.animator.play("move", step=1)
        else:
            self.animator.play("idle", step=1)

        self.image = self.animator.get_current_frame()

    def debug_draw(self, screen, camera):
        if not self.is_active:
            return

        # =========================
        # POSITION
        # =========================
        center = Vector2(self.rect.center)
        screen_center = camera.world_to_screen(center.x, center.y)

        # =========================
        # FACING (FIXED)
        # =========================
        facing = Vector2(self.facing.value)

        if facing.length() == 0:
            facing = Vector2(1, 0)  # default direction
        else:
            facing.normalize_ip()

        # =========================
        # VISION CONE
        # =========================
        angle = GHOST_VISION_ANGLE
        radius = GHOST_VISION_RADIUS

        left = facing.rotate(angle / 2)
        right = facing.rotate(-angle / 2)

        left_point = center + left * radius
        right_point = center + right * radius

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
        home = self.home_pos
        home_screen = camera.world_to_screen(home.x, home.y)

        pygame.draw.circle(screen, (0, 0, 255), home_screen, 5)
        pygame.draw.circle(screen, (0, 0, 255), home_screen, GHOST_ROAM_RADIUS, 1)

        # =========================
        # ROAM NODE (DEBUG)
        # =========================
        if self.roam_node.value is not None:
            node = Vector2(self.roam_node.value)
            node_screen = camera.world_to_screen(node.x, node.y)

            pygame.draw.circle(screen, (0, 255, 0), node_screen, 5)

            pygame.draw.line(
                screen,
                (0, 255, 0),
                screen_center,
                node_screen,
                1
            )
