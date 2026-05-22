import pygame
from pygame import Vector2, Rect
from pyreverb.reverb import *

from src.config import *
from src.entities.human import Human
from src.entities.player import Player
from src.settings import SETTINGS
from src.utils.animation import Animation
from src.entities.player import Player


@ReverbManager.reverb_object_attribute
class Vampire(Player):
    """
    Vampire player — can lunge and bite humans.
    Inherits movement, room management and animation from Player.
    """

    def __init__(self, pos, current_room_key, player_character_indice, belonging_membership: int = None):
        super().__init__(pos, current_room_key, player_character_indice, character_size=VAMPIRE_SIZE,
                         belonging_membership=belonging_membership)

        # --- Attack state ---
        self.attacking = False
        self.attack_timer = 0

        self.attack_cooldown = 0
        self.attack_delay = VAMPIRE_ATTACK_DELAY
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

        # --- Dash (right-click) ---
        # DASH SETTINGS IN CONFIG.PY
        self.dash_charges = VAMPIRE_DASH_CHARGES  # current charges
        self.dash_recharge_timer = 0  # ticks until next charge refill
        self.dash_velocity = Vector2(0, 0)
        self.is_dashing = False
        self._dash_key_held = False  # right-click hold guard

        # --- Slow ---
        self._slow_timer = 0

    # ------------------------------------------------------------------
    # INIT
    # ------------------------------------------------------------------

    def on_init_from_server(self):
        time.sleep(0.2)  # Wait for all ROs to be registered
        self.humans_list = ReverbManager.get_all_ro_by_type(Human)

    def on_init_from_client(self):
        # Register attack key check into the parent's key loop
        self.on_check_key.append(self.check_if_attack_key_pressed)
        self.on_check_key.append(self.check_if_dash_key_pressed)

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

    def check_if_dash_key_pressed(self, keys: dict[int, bool] = None):
        """Consume one dash charge on right-click (no hold repeat)."""
        if not self.is_owner():
            return
        held = pygame.mouse.get_pressed()[2] # TODO: KEY
        if held:
            if not self._dash_key_held:
                self._dash_key_held = True
                self.dash()
        else:
            self._dash_key_held = False

    # ------------------------------------------------------------------
    # CLIENT — Dash trigger
    # ------------------------------------------------------------------

    def dash(self):
        """Consume one charge and launch a directional dash."""
        if self.dash_charges <= 0:
            return

        self.dash_charges -= 1

        # Restart recharge timer only when coming from full charges
        # (so two quick dashes recharge one-by-one)
        if self.dash_recharge_timer <= 0:
            self.dash_recharge_timer = VAMPIRE_DASH_RECHARGE

        dx, dy = self._facing_to_vector()
        self.dash_velocity = Vector2(dx, dy) * VAMPIRE_DASH_SPEED
        self.is_dashing = True


    # ------------------------------------------------------------------
    # CLIENT — Dash update (called every tick while dash_velocity active)
    # ------------------------------------------------------------------

    def update_dash(self):
        if self.dash_velocity.length() > VAMPIRE_DASH_MIN_SPEED:
            self.compute_server(self.on_movement, tuple(self.dash_velocity))
            self.dash_velocity *= VAMPIRE_DASH_DECAY
        else:
            self.dash_velocity = Vector2(0, 0)
            self.is_dashing = False

    def update_dash_recharge(self):
        """Tick the recharge clock; grant a charge when the timer expires."""
        if self.dash_charges >= VAMPIRE_DASH_CHARGES:
            self.dash_recharge_timer = 0
            return

        if self.dash_recharge_timer > 0:
            self.dash_recharge_timer -= 1
            if self.dash_recharge_timer <= 0:
                self.dash_charges += 1
                # If still missing a charge, immediately start the next window
                if self.dash_charges < VAMPIRE_DASH_CHARGES:
                    self.dash_recharge_timer = VAMPIRE_DASH_RECHARGE

    # ------------------------------------------------------------------
    # CLIENT — Apply slow
    # ------------------------------------------------------------------
    def apply_slow(self):
        self._slow_timer = VAMPIRE_SLOW_TIME

    # ------------------------------------------------------------------
    # CLIENT — Attack trigger
    # ------------------------------------------------------------------

    def attack(self):
        """Start an attack: reset state, lock movement, begin animation."""
        if self.attack_cooldown > 0:
            return

        # print("ATTACK TRIGGERED, cooldown will be:", self.attack_delay)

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
        self.attacking = True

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
        """Lock facing direction while attacking, allow movement only."""

        if self.is_hidden.value:
            return # Can't move in a coffin

        v = Vector2(*changed_pos)
        if self._slow_timer > 0:
            v *= VAMPIRE_SLOW_MULT
            self._slow_timer -= 1

        if self.attacking or self.is_dashing:
            self.block_collisions(Vector2(self.pos.value), v)
            self.update_rect()
            self.check_current_room()
            self.check_visible_room()
        else:
            # Call grandparent on_movement with potentially slowed vector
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
        if self.is_hidden.value:
            self.image.set_alpha(0)
            return
        self.image.set_alpha(255)
        if self.attack_cooldown > 0:
            self.attack_cooldown -= 1

        if self.attacking:
            self.update_attack()

        if self.is_dashing:
            self.update_dash()

        self.update_dash_recharge()

    # ------------------------------------------------------------------
    # CLIENT — Debug rendering
    # ------------------------------------------------------------------

    def debug_draw(self, screen, camera):
        """Draw the attack hitbox in red for debugging."""
        if self.is_hidden.value:
            return
        if self.attacking:
            attack_rect = self.get_attack_rect()
            surf = pygame.Surface((attack_rect.width, attack_rect.height), pygame.SRCALPHA)
            surf.fill((255, 0, 0, 80))
            screen.blit(surf, camera.world_to_screen(attack_rect.x, attack_rect.y))

        # Visualise dash charges as small cyan squares (top-left of sprite)
        for i in range(VAMPIRE_DASH_CHARGES):
            colour = (0, 220, 255) if i < self.dash_charges else (40, 60, 80)
            r = pygame.Rect(
                self.rect.x + i * 12,
                self.rect.y - 10,
                8, 8
            )
            camera.draw_rect(screen, colour, r)
