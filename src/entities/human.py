from pyreverb.reverb import ReverbManager, SyncVar
import pygame

from pygame import Vector2
from src.entities.player import Player
from src.config import *

@ReverbManager.reverb_object_attribute
class Human(Player):

    def __init__(self, pos, current_room_key, player_character_indice, belonging_membership: int = None):
        self.hp = SyncVar(2)
        self.is_alive = True

        # --- Invincibility ---
        self._iframe_timer = SyncVar(0)

        # --- Speed boost (after hit) ---
        self._boost_timer  = 0

        # --- Dash (1 charge) ---
        self.dash_charges        = 1
        self.dash_recharge_timer = 0
        self.DASH_RECHARGE_TIME  = 120   # ticks
        self.dash_velocity       = Vector2(0, 0)
        self.is_dashing          = False
        self._dash_key_held      = False

        super().__init__(pos, current_room_key, player_character_indice,
                         additional_sync_vars={"hp": self.hp},
                         character_size=HUMAN_SIZE,
                         belonging_membership=belonging_membership)

    # ------------------------------------------------------------------
    # INIT
    # ------------------------------------------------------------------

    def on_init_from_client(self):
        self.on_check_key.append(self.check_if_dash_key_pressed)
        super().on_init_from_client()

    # ------------------------------------------------------------------
    # INPUT
    # ------------------------------------------------------------------

    def check_if_dash_key_pressed(self, keys: dict[int, bool] = None):
        if not self.is_owner():
            return
        held = pygame.mouse.get_pressed()[2]
        if held:
            if not self._dash_key_held:
                self._dash_key_held = True
                self.dash()
        else:
            self._dash_key_held = False

    # ------------------------------------------------------------------
    # CLIENT — Dash
    # ------------------------------------------------------------------

    def dash(self):
        if self.dash_charges <= 0:
            return
        self.dash_charges -= 1
        if self.dash_recharge_timer <= 0:
            self.dash_recharge_timer = self.DASH_RECHARGE_TIME
        dx, dy = self._facing_to_vector()
        self.dash_velocity = Vector2(dx, dy) * HUMAN_DASH_SPEED
        self.is_dashing = True

    def _facing_to_vector(self) -> tuple[int, int]:
        return {
            "right": (1, 0),
            "left":  (-1, 0),
            "front": (0, 1),
            "back":  (0, -1),
        }.get(self.facing, (0, 1))

    def update_dash(self):
        if self.dash_velocity.length() > HUMAN_DASH_MIN_SPEED:
            self.compute_server(self.on_movement, tuple(self.dash_velocity))
            self.dash_velocity *= HUMAN_DASH_DECAY
        else:
            self.dash_velocity = Vector2(0, 0)
            self.is_dashing = False

    def update_dash_recharge(self):
        if self.dash_charges >= 1:
            self.dash_recharge_timer = 0
            return
        if self.dash_recharge_timer > 0:
            self.dash_recharge_timer -= 1
            if self.dash_recharge_timer <= 0:
                self.dash_charges = 1

    # ------------------------------------------------------------------
    # SERVER — Damage
    # ------------------------------------------------------------------

    def take_damage(self, damage, attacker=None):
        if self._iframe_timer.value > 0:
            return
        self.hp.value -= damage
        self._iframe_timer.value = HUMAN_IFRAMES
        self._boost_timer = HUMAN_SPEED_BOOST_TIME
        self._slow_timer = VAMPIRE_SLOW_TIME
        if attacker is not None:
            attacker.apply_slow()
        print(f"Human {self.player_character} took {damage} damage, hp={self.hp.value}")

    # ------------------------------------------------------------------
    # SERVER — Movement override (speed boost injection)
    # ------------------------------------------------------------------

    def on_movement(self, changed_pos: tuple[int, int]):
        if self._boost_timer > 0 and not self.is_dashing:
            # Scale the input vector by the boost multiplier
            boosted = Vector2(*changed_pos) * HUMAN_SPEED_BOOST_MULT
            super().on_movement(tuple(boosted))
        else:
            super().on_movement(changed_pos)

    def _tick_timers(self):
        """Server-side timer tick."""
        if self._iframe_timer.value > 0:
            self._iframe_timer.value -= 1
        if self._boost_timer > 0:
            self._boost_timer -= 1

    # ------------------------------------------------------------------
    # CLIENT — Main update hook
    # ------------------------------------------------------------------

    def update_client(self):
        # Tick invincibility
        self.compute_server(self._tick_timers)

        # Dash physics
        if self.is_dashing:
            self.update_dash()

        self.update_dash_recharge()

    # ------------------------------------------------------------------
    # CLIENT — Debug rendering
    # ------------------------------------------------------------------

    def debug_draw(self, screen, camera):
        # Invincibility flash — red transparent overlay
        if self._iframe_timer.value > 0:
            surf = pygame.Surface((self.rect.width, self.rect.height), pygame.SRCALPHA)
            alpha = int(120 * (self._iframe_timer.value / HUMAN_IFRAMES))
            surf.fill((255, 50, 50, alpha))
            screen.blit(surf, camera.apply(self.rect))

        # Visualise dash charges as small cyan squares (top-left of sprite)
        for i in range(1):
            colour = (0, 220, 255) if i < self.dash_charges else (40, 60, 80)
            r = pygame.Rect(
                self.rect.x + i * 12,
                self.rect.y - 10,
                8, 8
            )
            camera.draw_rect(screen, colour, r)