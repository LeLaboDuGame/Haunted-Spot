import math
import random
import time

import pygame
from pygame import Vector2
from pyreverb.reverb import *

from src.config import *
from src.utils.timer import Timer
from src.entities.human import Human
from src.music_and_sound import GameplaySoundManager, GHOST_VOICE_SOUND_NAME
from src.utils.animation import Animator, Animation
from src.room import ROOM_MANAGER, get_floor

GHOST_VOICE_MIN_DELAY = 5
GHOST_VOICE_MAX_DELAY = 15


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
        self.is_active = SyncVar(True)

        # This syncvar will be updated once the ghost is spawned
        self.current_room_key = SyncVar((0, 0))  # Default value



        # =========================
        # MOVEMENT / CHASE STATE
        # =========================
        self.current_speed = 0

        # Timer that tracks how long we've been in chase mode
        self.chase_timer = Timer()

        # =========================
        # LIFE / RESPAWN SYSTEM
        # =========================
        self.respawn_timer = Timer()

        # =========================
        # POSITION MEMORY
        # =========================
        x, y = self.pos.value
        self.home_pos = Vector2(x, y)
        self.last_player_pos = self.home_pos.copy()

        # Search mode timer
        self.search_timer = Timer()
        self.voice_timer = Timer()
        self.next_voice_delay = random.uniform(GHOST_VOICE_MIN_DELAY, GHOST_VOICE_MAX_DELAY)
        self.voice_timer.reset_time()

        # =========================
        # COLLISION / ANIMATION
        # =========================
        self.rect = pygame.Rect(pos[0], pos[1], GHOST_SIZE, GHOST_SIZE)

        self.animator: Animator = None
        # Transparent placeholder so the ghost can be safely drawn before
        # on_init_from_client runs and loads the real animation.
        self.image: pygame.Surface = pygame.Surface((GHOST_SIZE, GHOST_SIZE), pygame.SRCALPHA)

        self.rect.x = self.pos.value[0]
        self.rect.y = self.pos.value[1]

        # =========================
        # AI RUNTIME STATE
        # =========================
        self.search_timer = Timer()
        self.cone_surface: pygame.Surface = None

        super().__init__(
            init_args=[pos],
            sync_vars={
                "pos": self.pos,
                "facing": self.facing,
                "state": self.state,
                "roam_node": self.roam_node,
                "is_active": self.is_active,
                "current_room_key": self.current_room_key,
            },
            belonging_membership=belonging_membership
        )
        self.init_args = [pos]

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

    def check_current_room(self):
        current_key = tuple(self.current_room_key.value)
        current_room = ROOM_MANAGER.rooms.get(current_key)

        # Still in the same room — fast path
        if current_room and self.rect.colliderect(current_room.room_rect):
            return

        # Full scan, limited to the ghost's floor: a ghost never changes floor (it has no stairs logic).
        current_floor = get_floor(current_key)
        for key, room in ROOM_MANAGER.rooms.items():
            if get_floor(key) != current_floor:
                continue
            if self.rect.colliderect(room.room_rect):
                self.current_room_key.value = key
                return

    # ===============================
    # Client Visual ( for vampire )
    # ===============================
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
        self.check_current_room()
        self.update()

    # =========================
    # SERVER AI TICK
    # =========================
    def update(self):
        """
        RUNS AI update loop
        """
        while self.is_alive:
            self._maybe_play_voice()
            player = self.find_visible_player()
            see_player = player is not None

            # ==========================================
            # 1. INACTIVE — waiting to respawn
            # ==========================================
            if not self.is_active.value:
                if self.respawn_timer.get_elapsed_time() >= RESPAWN_DELAY:
                    self.respawn()

            else:
                # ==========================================
                # 2. COLLISION CHECK
                # ==========================================
                if player and self.rect.colliderect(player.rect):
                    self.on_touch_player(player)

                # ==========================================
                # 3. DETECTION → START / SUSTAIN CHASE
                # ==========================================
                if see_player:
                    self.last_player_pos = Vector2(player.rect.center)

                    # Only reset the timer on transition into CHASE,
                    # so speed accelerates the longer the ghost pursues.
                    if self.state.value != "CHASE":
                        self.chase_timer.reset_time()

                    self.state.value = "CHASE"

                # ==========================================
                # 4. CHASE MODE
                # ==========================================
                if self.state.value == "CHASE":
                    if not see_player:
                        # Player left the cone — switch to SEARCH
                        self.state.value = "SEARCH"
                        self.search_timer.reset_time()
                        self.roam_node.value = None
                    else:
                        # Speed lerps from MAX down to MIN over the chase window
                        t = max(0.0, 1.0 - self.chase_timer.get_elapsed_time() / CHASE_DURATION)
                        self.current_speed = (
                                GHOST_SPEEDS["CHASE_MIN"]
                                + (GHOST_SPEEDS["CHASE_MAX"] - GHOST_SPEEDS["CHASE_MIN"]) * (1.0 - t)
                        )
                        self.move_towards(Vector2(player.rect.center), self.current_speed)

                # ==========================================
                # 5. SEARCH MODE (Aggressive Roam)
                # ==========================================
                elif self.state.value == "SEARCH":
                    if self.search_timer.get_elapsed_time() >= SEARCH_DURATION:
                        # Search window expired — calm down
                        self.state.value = "ROAM"
                        self.roam_node.value = None
                    else:
                        self.roam(self.last_player_pos, GHOST_SEARCH_RADIUS, GHOST_SPEEDS["SEARCH"])

                # ==========================================
                # 6. CALM ROAM MODE
                # ==========================================
                elif self.state.value == "ROAM":
                    self.roam(self.home_pos, GHOST_ROAM_RADIUS, GHOST_SPEEDS["ROAM"])

            time.sleep(1 / TICK_RATE)

    def _maybe_play_voice(self):
        if not self.is_active.value:
            self.voice_timer.reset_time()
            return
        if self.voice_timer.get_elapsed_time() < self.next_voice_delay:
            return

        GameplaySoundManager.play_sound_in_room(self, GHOST_VOICE_SOUND_NAME)
        self.voice_timer.reset_time()
        self.next_voice_delay = random.uniform(GHOST_VOICE_MIN_DELAY, GHOST_VOICE_MAX_DELAY)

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
            self.check_current_room()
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

        self.check_current_room()

    def find_visible_player(self) -> "Human | None":
        """
        Check all players / HUMAN.

        :return: the first one inside the LOS cone
        """

        for human in ReverbManager.get_all_ro_by_type(Human):
            if human.is_dead:
                continue
            if self.check_los(human):
                return human
        return None

    def on_touch_player(self, player: Human):
        player._slow_timer.reset_time()
        player.ghost_touched.value = True
        player.ghost_touch_time.value = time.time()
        self.is_active.value = False
        self.respawn_timer.reset_time()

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
        """
        Respawn the ghost after the delay at home position
        """
        self.is_active.value = True

        # reset position
        self.pos.value = [self.home_pos.x, self.home_pos.y]
        self.rect.center = (int(self.home_pos.x), int(self.home_pos.y))

        # reset room
        self.check_current_room()

        # reset state
        self.state.value = "ROAM"
        self.roam_node.value = None
        time.sleep(GHOST_CD_AFTER_RESPAWN)

    def client_update(self):
        if not self.is_active.value:
            # Make the ghost invisible while inactive
            self.image.set_alpha(0)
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
        self.image.set_alpha(255) # make the image visible

    def debug_draw(self, screen, camera):
        if not self.is_active.value:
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
