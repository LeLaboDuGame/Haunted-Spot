from pyreverb.reverb import ReverbManager, SyncVar
import pygame

from pygame import Vector2
from src.entities.player import Player
from src.config import *

@ReverbManager.reverb_object_attribute
class Human(Player):

    def __init__(self, pos, current_room_key, player_character_indice, belonging_membership=None, additional_sync_vars={}):
        self.hp = SyncVar(2)

        # --- Invincibility ---
        self._iframe_timer = 0

        # --- Speed boost (after hit) ---
        self._boost_timer  = 0

        # --- Carry state (phantom mode) ---
        self.is_carried = SyncVar(False)
        self.carrier_id = SyncVar(None)

        # --- Dash (1 charge) ---
        self.dash_charges        = 1
        self.dash_recharge_timer = 0
        self.DASH_RECHARGE_TIME  = 120   # ticks
        self.dash_velocity       = Vector2(0, 0)
        self.is_dashing          = False
        self._dash_key_held      = False

        # --- store var for phantom class ---
        self.player_character_indice = player_character_indice
        self.belonging_membership = belonging_membership

        super().__init__(pos, current_room_key, player_character_indice,
                         additional_sync_vars={
                             "hp": self.hp,
                             **additional_sync_vars,
                         },
                         character_size=HUMAN_SIZE,
                         belonging_membership=belonging_membership)

    # ------------------------------------------------------------------
    # INIT
    # ------------------------------------------------------------------

    def on_init_from_client(self):
        self.on_check_key.append(self.check_if_dash_key_pressed)
        super().on_init_from_client()

    # ------------------------------------------------------------------
    # PROPERTIES
    # ------------------------------------------------------------------

    @property
    def is_phantom(self) -> bool:
        return self.hp.value <= 0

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
    # SERVER — Carry
    # ------------------------------------------------------------------

    def on_interacted(self, interactor):
        if not self.is_phantom:
            return
        if self.is_carried.value:
            if self.carrier_id.value == interactor.id:
                self.is_carried.value = False
                self.carrier_id.value = None
        else:
            self.is_carried.value = True
            self.carrier_id.value = interactor.id

    def _follow_carrier(self):
        if not self.is_carried.value:
            return
        carrier = ReverbManager.get_all_ro_by_type(self.carrier_id.value)
        if carrier is None:
            self.is_carried.value = False
            self.carrier_id.value = None
            return
        x = carrier.rect.centerx - self.rect.width // 2
        y = carrier.rect.y - self.rect.height - 4
        self.pos.value = (x, y)
        self.update_rect()

    # ------------------------------------------------------------------
    # SERVER — Damage
    # ------------------------------------------------------------------

    def take_damage(self, damage, attacker=None):
        if self.is_phantom:
            return
        if self._iframe_timer > 0:
            return
        self.hp.value -= damage
        self._iframe_timer = HUMAN_IFRAMES
        self._boost_timer = HUMAN_SPEED_BOOST_TIME
        self._slow_timer = VAMPIRE_SLOW_TIME

        if attacker is not None:
            attacker.apply_slow()

        print(f"Human {self.player_character} took {damage} damage, hp={self.hp.value}")


    # ------------------------------------------------------------------
    # SERVER — Movement override (speed boost injection)
    # ------------------------------------------------------------------

    def on_movement(self, changed_pos: tuple[int, int]):
        if self.is_carried.value:
            return
        if self.is_phantom:
            slowed = Vector2(*changed_pos) * PHANTOM_SPEED_MULT
            super().on_movement(tuple(slowed))
            return
        if self._boost_timer > 0 and not self.is_dashing:
            boosted = Vector2(*changed_pos) * HUMAN_SPEED_BOOST_MULT
            super().on_movement(tuple(boosted))
        else:
            super().on_movement(changed_pos)

    def _tick_timers(self):
        """Server-side timer tick."""
        if self._iframe_timer > 0:
            self._iframe_timer -= 1
        if self._boost_timer > 0:
            self._boost_timer -= 1

    # ------------------------------------------------------------------
    # CLIENT — Main update hook
    # ------------------------------------------------------------------

    def update_client(self):
        if self.is_phantom:
            self.image.set_alpha(PHANTOM_ALPHA)
            self.compute_server(self._follow_carrier)
        else:
            self.image.set_alpha(255)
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
        if self._iframe_timer > 0 and not self.is_phantom:
            surf = pygame.Surface((self.rect.width, self.rect.height), pygame.SRCALPHA)
            alpha = int(120 * (self._iframe_timer / HUMAN_IFRAMES))
            surf.fill((255, 50, 50, alpha))
            screen.blit(surf, camera.world_to_screen(self.rect.x, self.rect.y))

        r = pygame.Rect(self.rect.x, self.rect.y - 10, 8, 8)
        pip = pygame.Surface((8, 8), pygame.SRCALPHA)
        if self.dash_charges > 0:
            pip.fill((0, 220, 255, 80))
        else:
            progress = 1.0 - (self.dash_recharge_timer / HUMAN_DASH_RECHARGE)
            fill_h = int(8 * progress)
            pip.fill((40, 60, 80, 80))
            if fill_h > 0:
                filled = pygame.Surface((8, fill_h), pygame.SRCALPHA)
                filled.fill((0, 220, 255, 80))
                pip.blit(filled, (0, 8 - fill_h))
        screen.blit(pip, camera.world_to_screen(r.x, r.y))