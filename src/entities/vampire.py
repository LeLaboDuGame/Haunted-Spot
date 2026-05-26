import time

import pygame
from pygame import Vector2, Rect
from pyreverb.reverb import *

from src.config import *
from src.entities.human import Human
from src.entities.player import Player
from src.settings import SETTINGS
from src.utils.animation import Animation
from src.utils.timer import Timer
from src.music_and_sound import GameplaySoundManager, SoundManager, VAMPIRE_ATTACK_VOICE_SOUND_NAME


@ReverbManager.reverb_object_attribute
class Vampire(Player):
    """
    Vampire player — can lunge and bite humans.
    Inherits movement, room management and animation from Player.
    """

    def __init__(self, pos, current_room_key, player_character_indice, belonging_membership: int = None):

        # --- Attack ---
        self.attacking = False
        self.attack_cooldown_timer = Timer()
        self.attack_cooldown_timer.reset_time()
        self.attack_rect: Rect = None
        self.attack_image: pygame.Surface = None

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
        self.attack_anim: Animation = None

        # --- Slow ---
        self._slow_timer = Timer()
        self._slow_active = False

        super().__init__(pos, current_room_key, player_character_indice, character_size=VAMPIRE_SIZE,
                         belonging_membership=belonging_membership)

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
        self.attack_anim = Animation(*[f"{attack_path}-{i}.png" for i in range(1, 7)], resize_factor=2)

        super().on_init_from_client()

    # ------------------------------------------------------------------
    # INPUT
    # ------------------------------------------------------------------

    def check_if_attack_key_pressed(self, keys: dict[int, bool] = None):
        """
        Trigger attack once per key press (no hold repeat).
        :param keys: The keys to trigger
        """
        if not self.is_owner():
            return
        if keys[pygame.key.key_code(SETTINGS.key_binds["attack"])]:
            if not self._attack_key_held:
                self._attack_key_held = True
                self.attack()
        else:
            self._attack_key_held = False

    # ------------------------------------------------------------------
    # SERVER — Slow
    # ------------------------------------------------------------------
    def apply_slow(self):
        self._slow_active = True
        self._slow_timer.reset_time()

    # ------------------------------------------------------------------
    # CLIENT — Attack trigger
    # ------------------------------------------------------------------

    def attack(self):
        """Start an attack: reset state, lock movement, begin animation."""
        delay = VAMPIRE_ATTACK_DELAY
        if self.last_stand_active.value:
            delay *= VAMPIRE_LAST_STAND_ATTACK_MULT

        if self.attack_cooldown_timer.get_elapsed_time() < delay:
            return

        # print("ATTACK TRIGGERED, cooldown will be:", self.attack_delay)

        self.attack_cooldown_timer.reset_time()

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
        self.attacking = True
        SoundManager.play_sound_effect(VAMPIRE_ATTACK_VOICE_SOUND_NAME)
        self.compute_server(self._send_attack_voice_to_room)

    def _send_attack_voice_to_room(self):
        GameplaySoundManager.play_sound_in_room(self, VAMPIRE_ATTACK_VOICE_SOUND_NAME)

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

        # Start an animation thread (no-op if already running)
        if not self.attack_anim.is_animating:
            self.attack_anim.play()

        frame = self.attack_anim.frame_index
        total = len(self.attack_anim.frames)

        # Fire lunge burst once at the start
        if not self._lunge_fired:
            dx, dy = self._facing_to_vector()
            self.velocity = Vector2(dx, dy) * self.lunge_speed
            self._lunge_fired = True

        self.attack_image = self.attack_anim.get_actual_frame()

        # Server-side damage check
        # print("FPS:", FPS, "frame_rate:", self.attack_anim.frame_rate)
        # print("calling server_attack, frame:", frame)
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
            self.velocity = Vector2(0, 0)
            self._lunge_fired = False
            self._attack_done = False

    # ------------------------------------------------------------------
    # SERVER — Damage validation
    # ------------------------------------------------------------------

    def server_attack(self):
        """Check the hitbox against all humans and apply damage on collision."""
        self.attack_rect = self.get_attack_rect()
        # print("SERVER ATTACK - humans:", len(self.humans_list))
        for human in self.humans_list:

            # print("  human rect:", human.rect, "attack rect:", attack_rect, "collide:",
            #       attack_rect.colliderect(human.rect))

            if self.attack_rect.colliderect(human.rect):
                human.take_damage(1, attacker=self)

    # ------------------------------------------------------------------
    # SERVER — Movement override (locks facing while attacking)
    # ------------------------------------------------------------------

    def on_movement(self, changed_pos: tuple[int, int]):
        """
        Handle vampire movement, applying speed multipliers for Last Stand and Slow effects.
        Locks facing direction while attacking or dashing.
        """
        v = Vector2(*changed_pos)

        # Apply Last Stand speed boost
        if self.last_stand_active.value:
            v *= VAMPIRE_LAST_STAND_SPEED_MULT

        # Apply slow effect if active
        if self._slow_active:
            if self._slow_timer.get_elapsed_time() < VAMPIRE_SLOW_TIME:
                v *= VAMPIRE_SLOW_MULT
            else:
                self._slow_active = False

        # If attacking or dashing, we handle collisions manually to maintain state
        if self.attacking or self.is_dashing:
            self.block_collisions(Vector2(self.pos.value), v)
            self.update_rect()
            self.check_current_room()
            self.check_visible_room()
        else:
            # Otherwise, use the standard player movement logic
            Player.on_movement(self, tuple(v))

    # ------------------------------------------------------------------
    # SHARED — Helpers
    # ------------------------------------------------------------------

    def _facing_to_vector(self) -> tuple[int, int]:
        """Convert facing string to (dx, dy) unit vector."""
        return {
            "right": (1, 0),
            "left": (-1, 0),
            "front": (0, 1),
            "back": (0, -1),
        }.get(self.facing, (0, 1))

    def get_attack_rect(self) -> pygame.Rect:
        """
        Compute the attack in center of the vampire.
        """
        return pygame.Rect(
            self.rect.centerx - ATTACK_WIDTH // 2,
            self.rect.centery - ATTACK_HEIGHT // 2,
            ATTACK_WIDTH,
            ATTACK_HEIGHT
        )

    # ------------------------------------------------------------------
    # CLIENT — Player update hook (called every tick by parent loop)
    # ------------------------------------------------------------------

    def update_client(self):
        # Attack cooldown is now Timer-based, nothing to tick
        if self.attacking:
            self.update_attack()

    # ------------------------------------------------------------------
    # CLIENT — Debug rendering
    # ------------------------------------------------------------------

    def debug_draw(self, screen, camera):
        """Draw the attack hitbox in red for debugging."""
        super().debug_draw(screen, camera)
        if self.attacking:
            attack_rect = self.get_attack_rect()
            surf = pygame.Surface((attack_rect.width, attack_rect.height), pygame.SRCALPHA)
            surf.fill((255, 0, 0, 80))
            screen.blit(surf, camera.world_to_screen(attack_rect.x, attack_rect.y))

        # Dash charges are now drawn by Player.debug_draw
