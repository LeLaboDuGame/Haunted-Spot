import pygame
from pygame import Vector2
from pyreverb.reverb import ReverbManager, SyncVar

from src.config import *
from src.entities.player import Player
from src.settings import SETTINGS
from src.items import ITEM_MANAGER, CoffinItem

@ReverbManager.reverb_object_attribute
class Human(Player):

    def __init__(self, pos, current_room_key, player_character_indice, belonging_membership=None,
                 additional_sync_vars={}):
        self.hp = SyncVar(2)

        # --- Invincibility ---
        self._iframe_timer = 0

        # --- Speed boost (after hit) ---
        self._boost_timer = 0

        # --- Carry state (phantom mode) ---
        self.is_carried = SyncVar(False)
        self.carrier_id = SyncVar(None)

        # --- Dash (1 charge) ---
        self.dash_charges = 1
        self.dash_recharge_timer = 0
        self.DASH_RECHARGE_TIME = 120  # ticks
        self.dash_velocity = Vector2(0, 0)
        self.is_dashing = False
        self._dash_key_held = False

        # --- Resurrection ---
        self.res_left = 1
        self.is_resurrecting = SyncVar(False)
        self.resurrect_timer = 0
        self._res_key_held = False

        # --- store var for phantom class ---
        self.player_character_indice = player_character_indice
        self.belonging_membership = belonging_membership

        super().__init__(pos, current_room_key, player_character_indice,
                         additional_sync_vars={
                             "hp": self.hp,
                             "is_resurrecting": self.is_resurrecting,
                             **additional_sync_vars,
                         },
                         character_size=HUMAN_SIZE,
                         belonging_membership=belonging_membership)

    # ------------------------------------------------------------------
    # INIT
    # ------------------------------------------------------------------

    def on_init_from_client(self):
        self.on_check_key.append(self.check_if_dash_key_pressed)
        self.on_check_key.append(self.check_if_resurrect_key_pressed)
        super().on_init_from_client()

    # ------------------------------------------------------------------
    # PROPERTIES
    # ------------------------------------------------------------------

    @property
    def is_phantom(self) -> bool:
        return self.hp.value <= 0

    @property
    def is_dead(self):
        return self.hp.value <= 0

    # ------------------------------------------------------------------
    # INPUT
    # ------------------------------------------------------------------

    def check_if_dash_key_pressed(self, keys: dict[int, bool] = None):
        if not self.is_owner():
            return
        held = pygame.mouse.get_pressed()[2]  # TODO: ADD SHIFT KEY FROM SETTINGS
        if held:
            if not self._dash_key_held:
                self._dash_key_held = True
                self.dash()
        else:
            self._dash_key_held = False

    def check_if_resurrect_key_pressed(self, keys=None):
        if not self.is_owner() or self.is_phantom:
            return

        if keys is None:
            keys = pygame.key.get_pressed()

        # this works with key r
        res_key = SETTINGS.key_binds.get("resurrect", "r")  # TODO: SAME
        if keys[pygame.key.key_code(res_key)]:
            if not self._res_key_held:
                self._res_key_held = True
                self.compute_server(self._start_resurrect)
        else:
            self._res_key_held = False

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
            "left": (-1, 0),
            "front": (0, 1),
            "back": (0, -1),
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
        carrier = ReverbManager.get_reverb_object(self.carrier_id.value)
        if carrier is None:
            self.is_carried.value = False
            self.carrier_id.value = None
            return
        x = carrier.rect.centerx - self.rect.width // 2
        y = carrier.rect.y - self.rect.height - 4
        self.pos.value = (x, y)
        self.current_room_key.value = carrier.current_room_key.value
        self.update_rect()

    def server_interaction(self):
        # If we are already carrying someone, drop them if no phantom is nearby to "exchange"
        # or if we just want to drop them.
        if self.is_carrying():
            self._drop_phantom()
            return

        # Check for nearby phantom humans
        nearby_phantom = self._get_nearby_phantom()

        if nearby_phantom is not None:
            # Pick up the nearby phantom
            nearby_phantom.is_carried.value = True
            nearby_phantom.carrier_id.value = self.uid
            return

        # Fall through to normal interaction
        super().server_interaction()

    def _get_nearby_phantom(self) -> "Human | None":
        """
            Find the closest valid phantom near this player.

            Used for:
            - picking up dead teammates
            - starting resurrection

            Returns:
                Human | None:
                    The first nearby phantom found,
                    or None if no valid target exists.
            """
        CARRY_RANGE = 40
        for human in ReverbManager.get_all_ro_by_type(Human):
            if human is self:
                continue
            if not human.is_phantom:
                continue
            if human.is_carried.value:
                continue
            dx = abs(human.rect.centerx - self.rect.centerx)
            dy = abs(human.rect.centery - self.rect.centery)
            if dx < CARRY_RANGE and dy < CARRY_RANGE:
                return human
        return None

    def is_carrying(self) -> bool:
        for human in ReverbManager.get_all_ro_by_type(Human):
            if human.is_carried.value and human.carrier_id.value == self.uid:
                return True
        return False

    def _drop_phantom(self):
        for human in ReverbManager.get_all_ro_by_type(Human):
            if human.is_carried.value and human.carrier_id.value == self.uid:
                human.is_carried.value = False
                human.carrier_id.value = None
                return

    def _start_resurrect(self):
        # We can ONLY resurrect if we ARE NOT carrying someone (must drop them first)
        # So we check for a nearby phantom.
        if self.is_resurrecting.value or self.is_carrying():
            return

        nearby_phantom = self._get_nearby_phantom()
        # Only resurrect phantoms that still have resurrections left.
        if nearby_phantom is not None and nearby_phantom.res_left > 0:
            self.is_resurrecting.value = True
            self.resurrect_timer = RESURRECT_TIME
            self._resurrect_target_id = nearby_phantom.uid
        else:
            print("No phantom nearby to resurrect")

    def _finish_resurrect(self):
        self._resurrect()

    def _resurrect(self):
        """
           Finish resurrection and revive the stored target.
        """
        target: Human | None = ReverbManager.get_reverb_object(getattr(self, "_resurrect_target_id", None))
        if target and target.is_phantom and target.res_left > 0:
            target.hp.value = 1
            target.res_left -= 1
            target._iframe_timer = HUMAN_IFRAMES
            print(f"{target.player_character} has been resurrected!")

        self.is_resurrecting.value = False

    # ------------------------------------------------------------------
    # SERVER — Damage
    # ------------------------------------------------------------------

    def take_damage(self, damage, attacker=None):
        if self.is_hidden.value:
            # Immune only if the vampire is not also in the same coffin
            room_key = tuple(self.current_room_key.value)
            for item in ITEM_MANAGER.get_items_in_room(room_key):
                if (isinstance(item.functionality, CoffinItem)
                        and item.functionality.human_uid == self.uid):
                    if item.functionality.is_human_immune():
                        return  # vampire not inside, human is immune
                    break  # vampire is inside, allow damage
        if self.is_phantom:
            return
        if self._iframe_timer > 0:
            return
        # INTERRUPT RES IF ATTACKED
        if self.is_resurrecting.value:
            self.is_resurrecting.value = False
            self.resurrect_timer = 0
        if self.hp.value - damage <= 0:
            self._drop_phantom()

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
        if self.is_hidden.value:
            return  # frozen inside coffin
        if self.is_carried.value:
            return
        if self.is_resurrecting.value:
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
        if self.is_resurrecting.value:
            if self.resurrect_timer > 0:
                self.resurrect_timer -= 1
            else:
                self._finish_resurrect()

    # ------------------------------------------------------------------
    # CLIENT — Main update hook
    # ------------------------------------------------------------------

    def update_client(self):
        if self.is_hidden.value:
            self.image.set_alpha(0)  # invisible while inside coffin
            return  # skip all other client updates
        if self.is_phantom:
            self.image.set_alpha(PHANTOM_ALPHA)
            self.compute_server(self._follow_carrier)
        else:
            self.image.set_alpha(255)
            # Tick timers on server ONLY if NOT phantom (as phantom doesn't tick iframe/resurrect)
            self.compute_server(self._tick_timers)

        # Dash physics
        if self.is_dashing:
            self.update_dash()

        self.update_dash_recharge()

    # ------------------------------------------------------------------
    # CLIENT — Debug rendering
    # ------------------------------------------------------------------

    def debug_draw(self, screen, camera):
        if self.is_hidden.value:
            return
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
