import pygame
from pygame import Vector2
from pyreverb.reverb import *

from src.config import *
from src.entities.human import Human
from src.entities.player import Player
from src.settings import SETTINGS
from src.utils.animation import Animation


@ReverbManager.reverb_object_attribute
class Vampire(Player):
    """
    Vampire player — can lunge and bite humans.
    Inherits movement, room management and animation from Player.
    """

    def __init__(self, pos, current_room_key, player_character_indices, belonging_membership: int = None):
        super().__init__(pos, current_room_key, player_character_indices, character_size=VAMPIRE_SIZE,
                         belonging_membership=belonging_membership)

        # --- Attack state ---
        self.attacking = False
        self.attack_timer = 0

        self.attack_cooldown = 0
        self.attack_delay = VAMPIRE_ATTACK_DELAY
        self.attack_rect = None
        self.attack_image = None
        self.attack_image_pos = None

        # --- Targets ---
        self.humans_list: list[Human] = []

        # --- Input guard (prevents holding attack key) ---
        self._attack_key_held = False

        # --- Lunge physics ---
        self.velocity = Vector2(0, 0)
        self.lunge_speed = 9
        self.lunge_decay = 0.90  # was 0.85, slower decay = longer lunge
        self.lunge_min_speed = 0.5

        # --- Attack animation state ---
        self._lunge_fired = False
        self._attack_last_frame = -1
        self._attack_done = False

    # ------------------------------------------------------------------
    # INIT
    # ------------------------------------------------------------------

    def on_init_from_server(self):
        time.sleep(0.2)  # Wait for all ROs to be registered
        self.humans_list = ReverbManager.get_all_ro_by_type(Human)

    def on_init_from_client(self):
        # Register attack key check into the parent's key loop
        self.on_check_key.append(self.check_if_attack_key_pressed)

        # Load bite animation frames
        attack_path = "assets/textures/characters/vampire/bite/attack"
        self.attack_anim = Animation(*[f"{attack_path}-{i}.png" for i in range(1, 7)])
        self.attack_anim.frames = [f.convert_alpha() for f in self.attack_anim.frames]

        super().on_init_from_client()

    # ------------------------------------------------------------------
    # INPUT
    # ------------------------------------------------------------------

    def check_if_attack_key_pressed(self, keys: dict[int, bool] = None):
        """
        Trigger attack once per key press (no hold repeat).
        :param keys: The keys to trigger
        """
        if keys[pygame.key.key_code(SETTINGS.key_binds["attack"])]:
            if not self._attack_key_held:
                self._attack_key_held = True
                self.attack()
        else:
            self._attack_key_held = False

    # ------------------------------------------------------------------
    # CLIENT — Attack trigger
    # ------------------------------------------------------------------

    def attack(self):
        """Start an attack: reset state, lock movement, begin animation."""
        if self.attack_cooldown > 0:
            return

        #print("ATTACK TRIGGERED, cooldown will be:", self.attack_delay)

        self.attacking = True
        self.attack_cooldown = self.attack_delay

        # Reset animation cleanly before replaying
        self.attack_anim.stop()
        self.attack_anim.wait_until_stopped()
        self.attack_anim.frame_index = 0
        self.attack_anim.is_stopped = True
        self.attack_anim.is_animating = False

        # Reset attack state
        self._lunge_fired = False
        self._attack_done = False

        self.attack_rect = None
        self.attack_image = None
        self.attack_image_pos = None

    # ------------------------------------------------------------------
    # CLIENT — Attack update (called every tick while attacking)
    # ------------------------------------------------------------------

    def update_attack(self):
        # Apply lunge velocity, decaying each tick
        if self.velocity.length() > self.lunge_min_speed:
            self.compute_server(self.on_movement, tuple(self.velocity))
            self.velocity *= self.lunge_decay
        else:
            self.velocity = Vector2(0, 0)

        # Start animation thread (no-op if already running)
        self.attack_anim.play(step=1)

        frame = self.attack_anim.frame_index
        total = len(self.attack_anim.frames)

        # Fire lunge burst once at the start
        if not self._lunge_fired:
            dx, dy = self._facing_to_vector()
            self.velocity = Vector2(dx, dy) * self.lunge_speed
            self._lunge_fired = True

        # Update hitbox and image every tick
        self.attack_rect = self.get_attack_rect()
        self.attack_image_pos = (
            self.attack_rect.x - ATTACK_WIDTH // 2,
            self.attack_rect.y - ATTACK_HEIGHT // 2
        )
        self.attack_image = self.attack_anim.get_actual_frame()

        # Server-side damage check
        #print("FPS:", FPS, "frame_rate:", self.attack_anim.frame_rate)
        #print("calling server_attack, frame:", frame)
        self.compute_server(self.server_attack)

        if self._attack_last_frame == total - 1 and frame == 0:
            self._attack_done = True

        self._attack_last_frame = frame

        # Clean up when animation is done
        if self._attack_done:
            self.attack_anim.stop()
            self.attacking = False
            self.attack_rect = None
            self.attack_image = None
            self.attack_image_pos = None
            self.velocity = Vector2(0, 0)
            self._lunge_fired = False
            self._attack_done = False

    # ------------------------------------------------------------------
    # SERVER — Damage validation
    # ------------------------------------------------------------------

    def server_attack(self):
        """Check hitbox against all humans and apply damage on collision."""
        attack_rect = self.get_attack_rect()
        #print("SERVER ATTACK - humans:", len(self.humans_list))
        for human in self.humans_list:

            #print("  human rect:", human.rect, "attack rect:", attack_rect, "collide:",
             #       attack_rect.colliderect(human.rect))

            if attack_rect.colliderect(human.rect):
                human.take_damage(1)

    # ------------------------------------------------------------------
    # SERVER — Movement override (locks facing while attacking)
    # ------------------------------------------------------------------

    def on_movement(self, changed_pos: tuple[int, int]):
        """Lock facing direction while attacking, allow movement only."""

        if self.attacking:
            self.block_collisions(Vector2(self.pos.value), Vector2(*changed_pos))
            self.update_rect()
            self.check_current_room()
            self.check_visible_room()
        else:
            super().on_movement(changed_pos)

    # ------------------------------------------------------------------
    # SHARED — Helpers
    # ------------------------------------------------------------------

    def _facing_to_vector(self) -> tuple[int, int]:
        """Convert facing string to (dx, dy) unit vector."""
        return {
            "right": (1, 0),
            "left":  (-1, 0),
            "front": (0, 1),
            "back":  (0, -1),
        }.get(self.facing, (0, 1))

    def get_attack_rect(self) -> pygame.Rect:
        """
        Compute the attack hitbox in front of the vampire.
        Starts at the vampire's center and extends in the facing direction.
        """
        dx, dy = self._facing_to_vector()
        cx, cy = self.rect.centerx, self.rect.centery

        if dx == 1:  # right
            x = self.rect.centerx
        elif dx == -1:  # left
            x = self.rect.centerx - ATTACK_WIDTH
        else:  # vertical attack, center horizontally
            x = cx - ATTACK_WIDTH // 2

        if dy == 1:  # down
            y = self.rect.centery
        elif dy == -1:  # up
            y = self.rect.centery - ATTACK_HEIGHT
        else:  # horizontal attack, center vertically
            y = cy - ATTACK_HEIGHT // 2

        return pygame.Rect(x, y, ATTACK_WIDTH, ATTACK_HEIGHT)

    # ------------------------------------------------------------------
    # CLIENT — Player update hook (called every tick by parent loop)
    # ------------------------------------------------------------------

    def update_client(self):
        if self.attack_cooldown > 0:
            self.attack_cooldown -= 1

        if self.attacking:
            self.update_attack()

    # ------------------------------------------------------------------
    # CLIENT — Debug rendering
    # ------------------------------------------------------------------

    def debug_draw(self, screen, camera):
        """Draw the attack hitbox in red for debugging."""
        if self.attack_rect is not None:
            camera.draw_rect(screen, (255, 0, 0), self.attack_rect)