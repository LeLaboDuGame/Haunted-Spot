from typing import Callable, TYPE_CHECKING

import time
import pygame
from pygame import Vector2
from pyreverb.reverb import ReverbManager, SyncVar

from src.config import *
from src.entities.player import Player, MOVEMENT_WALK, MOVEMENT_DASH
from src.settings import SETTINGS
from src.utils.sync_lock import SYNC_VARS_LOCK
from src.utils.timer import Timer

if TYPE_CHECKING:
    from src.entities.vampire import Vampire
from src.music_and_sound import GameplaySoundManager, HUMAN_DAMAGE_VOICE_SOUND_NAMES, REVIVE_SOUND_NAME


@ReverbManager.reverb_object_attribute
class Human(Player):

    def __init__(self, pos, current_room_key, player_character_indice, belonging_membership=None,
                 additional_sync_vars: dict[str, SyncVar] = None):

        if additional_sync_vars is None:
            additional_sync_vars = {}

        self.hp = SyncVar(2)

        # --- Invincibility ---
        self._iframe_timer = Timer()

        # --- Speed boost (after hit) ---
        self._boost_timer = Timer()

        # --- Slow ---
        self._slow_timer = Timer()

        # --- Carry state (phantom mode) ---
        self.is_carried = SyncVar(False)
        self.carrier_id = SyncVar(None)

        # --- Resurrection ---
        self.res_left = 1
        self.is_resurrecting = SyncVar(False)
        self.resurrect_timer = Timer()
        self._res_key_held = False
        self.on_die: list[Callable[[Human], None]] = []
        self.on_damage: list[Callable[[Human, Human | "Vampire" | None, int], None]] = []

        # --- Ghost reveal ---
        self.ghost_touched = SyncVar(False)
        self.ghost_touch_time = SyncVar(0.0)

        super().__init__(pos, current_room_key, player_character_indice,
                         additional_sync_vars={
                             "hp": self.hp,
                             "is_resurrecting": self.is_resurrecting,
                             "is_carried": self.is_carried,
                             "carrier_id": self.carrier_id,
                             "ghost_touched": self.ghost_touched,
                             "ghost_touch_time": self.ghost_touch_time,
                         },
                         character_size=HUMAN_SIZE,
                         belonging_membership=belonging_membership)

    # ------------------------------------------------------------------
    # INIT
    # ------------------------------------------------------------------

    def on_init_from_client(self):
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

    def check_if_resurrect_key_pressed(self, keys=None):
        if not self.is_owner() or self.is_phantom:
            return

        if keys is None:
            keys = pygame.key.get_pressed()

        # Use the same revive binding exposed in the options menu and settings file.
        res_key = keys[pygame.key.key_code(SETTINGS.key_binds["revive"])]
        if res_key:
            if not self._res_key_held:
                self._res_key_held = True
                self.compute_server(self._start_resurrect)
        else:
            self._res_key_held = False

    # ------------------------------------------------------------------
    # SERVER — Carry
    # ------------------------------------------------------------------

    def on_interacted(self, interactor):
        if not self.is_phantom:
            return
        # ReverbObjects are identified by `uid` (there is no `id` attribute), and carrier_id stores a uid
        # everywhere else (server_interaction, is_carrying, _drop_phantom).
        if self.is_carried.value:
            if self.carrier_id.value == interactor.uid:
                self.is_carried.value = False
                self.carrier_id.value = None
        else:
            self.is_carried.value = True
            self.carrier_id.value = interactor.uid

    def _follow_carrier(self):
        """
            Get carried by a human

        """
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
        # Copy as a tuple: server-side room keys are tuples, and a list here would break `==` comparisons
        # against item room keys (e.g. ROItem collision checks).
        self.current_room_key.value = tuple(carrier.current_room_key.value)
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
            self.resurrect_timer.reset_time()
            self._resurrect_target_id = nearby_phantom.uid
            # Revive is important enough that every player hears it, including the vampire.
            GameplaySoundManager.play_sound_globally(REVIVE_SOUND_NAME)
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
            target._iframe_timer.reset_time()
            print(f"{target.player_character} has been resurrected!")

        self.is_resurrecting.value = False

    # ------------------------------------------------------------------
    # SERVER — Damage
    # ------------------------------------------------------------------

    def take_damage(self, damage, attacker=None):
        if self.is_phantom:
            return
        if self._iframe_timer.get_elapsed_time() < HUMAN_IFRAMES:
            return
        # INTERRUPT RES IF ATTACKED
        if self.is_resurrecting.value:
            self.is_resurrecting.value = False

        damage_voice_sound_name = HUMAN_DAMAGE_VOICE_SOUND_NAMES.get(self.player_character)
        if damage_voice_sound_name:
            GameplaySoundManager.play_sound_in_room(self, damage_voice_sound_name, include_self=True)

        # Apply the damage and run the on_damage handlers as ONE step for the network.
        # Some handlers cancel the hit by adding the hp back (hide item, garlic necklace). Without the lock,
        # server_sync() (main thread) could pack `hp` between the "-= damage" and the "+= damage", and the
        # client would briefly see the hit (blood effect, hp HUD drop) even though it was cancelled.
        # SYNC_VARS_LOCK is reentrant, so the SyncVar writes inside this block still work normally.
        with SYNC_VARS_LOCK:
            if self.hp.value - damage <= 0:
                self._drop_phantom()

            self.hp.value -= damage
            self._iframe_timer.reset_time()
            self._boost_timer.reset_time()

            if attacker is not None:
                attacker.apply_slow()

            # Iterate over a copy: handlers may remove themselves (garlic necklace does).
            for f in list(self.on_damage):
                f(self, attacker, damage)

            if self.hp.value <= 0:
                self._drop_phantom()
                for f in self.on_die:
                    f(self)

        print(f"Human {self.player_character} took {damage} damage, hp={self.hp.value}")

    # ------------------------------------------------------------------
    # SERVER — Movement override (speed boost injection)
    # ------------------------------------------------------------------

    def on_movement(self, changed_pos: tuple[int, int], movement_kind: str = MOVEMENT_WALK):
        # movement_kind is forwarded to Player.on_movement in every branch so footsteps stay correct.

        # Prevent moving while being carried
        if self.is_carried.value:
            return
        # Prevent moving while resurrecting
        if self.is_resurrecting.value:
            return
        # Slowed if dead
        if self.is_phantom:
            slowed = Vector2(*changed_pos) * PHANTOM_SPEED_MULT
            super().on_movement(tuple(slowed), movement_kind)
            return

        # Slowed after ghost touch
        if self._slow_timer.get_elapsed_time() < HUMAN_SLOW_TIME:
            slowed = Vector2(*changed_pos) * HUMAN_SLOW_MULT
            super().on_movement(tuple(slowed), movement_kind)
            return

        # Speed boost after being attacked (not applied to dashes).
        # This used to check `self.is_dashing`, which only exists on the client and is always False on the
        # server, so dashes were boosted too. The client now tags dash requests with MOVEMENT_DASH.
        if self._boost_timer.get_elapsed_time() < HUMAN_SPEED_BOOST_TIME and movement_kind != MOVEMENT_DASH:
            boosted = Vector2(*changed_pos) * HUMAN_SPEED_BOOST_MULT
            if self.last_stand_active.value:
                boosted *= HUMAN_LAST_STAND_SPEED_MULT
            super().on_movement(tuple(boosted), movement_kind)
        else:
            final_pos = Vector2(*changed_pos)
            if self.last_stand_active.value:
                final_pos *= HUMAN_LAST_STAND_SPEED_MULT
            super().on_movement(tuple(final_pos), movement_kind)

    def _tick_timers(self):
        """Server-side timer tick."""
        if self.is_resurrecting.value:
            if self.resurrect_timer.get_elapsed_time() >= RESURRECT_TIME:
                self._finish_resurrect()

        # Clear the ghost touch signal after the HUD effect duration
        if self.ghost_touched.value:
            if time.time() - self.ghost_touch_time.value >= 2.0:
                self.ghost_touched.value = False

    # ------------------------------------------------------------------
    # CLIENT — Main update hook
    # ------------------------------------------------------------------

    def update_client(self):
        if self.is_phantom:
            self.image.set_alpha(PHANTOM_ALPHA)
            self.compute_server(self._follow_carrier)
        else:
            self.image.set_alpha(255)
            # Tick timers on server ONLY if NOT phantom (as phantom doesn't tick iframe/resurrect)
            self.compute_server(self._tick_timers)

    # ------------------------------------------------------------------
    # CLIENT — Debug rendering
    # ------------------------------------------------------------------

    def debug_draw(self, screen, camera):
        super().debug_draw(screen, camera)
        if self._iframe_timer.get_elapsed_time() < HUMAN_IFRAMES and not self.is_phantom:
            surf = pygame.Surface((self.rect.width, self.rect.height), pygame.SRCALPHA)
            alpha = int(120 * (1.0 - (self._iframe_timer.get_elapsed_time() / HUMAN_IFRAMES)))
            surf.fill((255, 50, 50, max(0, alpha)))
            screen.blit(surf, camera.world_to_screen(self.rect.x, self.rect.y))

        r = pygame.Rect(self.rect.x, self.rect.y - 10, 8, 8)
