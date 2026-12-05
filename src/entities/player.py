from typing import TYPE_CHECKING

import time

import pygame
from pygame import Vector2
from pyreverb.reverb import *

from src.config import *
from src.game_state import GAME_STATE
from src.items.items import ITEM_MANAGER
from src.room import ROOM_MANAGER, DoorCollider, get_floor
from src.settings import SETTINGS
from src.utils.animation import Animator, Animation
from src.music_and_sound import (
    DASH_SOUND_NAME,
    FOOTSTEP_DELAY_AFTER_SOUND_MS,
    FOOTSTEP_SOUND_NAME,
    FootstepManager,
    GameplaySoundManager,
    SoundManager,
)


FOOTSTEP_SOUND_LENGTH_SECONDS = 0.36
FOOTSTEP_REMOTE_INTERVAL_SECONDS = FOOTSTEP_SOUND_LENGTH_SECONDS + FOOTSTEP_DELAY_AFTER_SOUND_MS / 1000

# Kinds of movement a client can request from the server (sent as a plain string so it is JSON-serializable).
# The server cannot read client-only flags like `is_dashing` / `attacking` (they are never synced and are
# always False on the server), so the client tells the server what kind of movement each request is.
MOVEMENT_WALK = "walk"    # normal key-based movement
MOVEMENT_DASH = "dash"    # dash burst (Player.update_dash)
MOVEMENT_LUNGE = "lunge"  # vampire bite lunge (Vampire.update_attack)
from src.utils.timer import Timer

if TYPE_CHECKING:
    # import ItemFunctionality
    from src.items.items import ItemFunctionality


@ReverbManager.reverb_object_attribute
class Player(ReverbObject):
    """
    This class is a player object that will handle all player's functionalities
    """

    def __init__(self, pos, current_room_key: type[int, int], player_character_indice: int,
                 character_size: tuple[int, int], belonging_membership: int = None,
                 additional_sync_vars: dict[str, SyncVar] = None):
        """
        :param pos: The initial position of the player
        :param current_room_key: The room where the player actually is
        :param player_character_indice: The character of the player
        :param additional_sync_vars: The sync variables of the player in addition to the default ones
        """
        if additional_sync_vars is None:
            additional_sync_vars = {}
        self.character_size = character_size
        self.pos = SyncVar(pos)
        self.current_room_key = SyncVar(current_room_key if current_room_key is not None else (0, 0))
        self.visible_room_keys = SyncVar([current_room_key] if current_room_key is not None else [(0, 0)])
        self.player_character = HUMAN_CHARACTER_NAMES[player_character_indice]

        self.animator = None
        self.facing = "front"
        self.is_moving = False
        self.allow_movement = True
        self.is_interacting = False # Client-side interaction flag

        # Load animations into the animator
        self.image = pygame.Surface(self.character_size)
        self.rect = self.image.get_rect()
        self.rect.x = self.pos.value[0]
        self.rect.y = self.pos.value[1]
        self.old_pos = Vector2(self.pos.value)
        self.on_check_key: list[Callable] = [self.movements, self.on_try_interact]  # Client side only !
        self.held_item: "ItemFunctionality" = None  # Setting the held object to None
        self.held_item_image_path = SyncVar("")
        self.held_item_name = SyncVar("")
        self.held_item_image: pygame.Surface | None = None
        self._interact_was_pressed = False  # New boolean only to get OnKeyDown easily for the interaction button
        self.is_visible = SyncVar(True)
        self._next_remote_footstep_at = 0


        # --- Dash shared state ---
        if self.player_character == "vampire":
            self.dash_charges = VAMPIRE_DASH_CHARGES
        else:
            self.dash_charges = HUMAN_DASH_CHARGES

        self.dash_velocity = Vector2(0, 0)
        self.is_dashing = False
        self._dash_key_held = False
        self._dash_recharge_timers: list[Timer] = []

        # --- LAST STAND ---
        self.game_start_time = SyncVar(0.0)
        self.last_stand_starting = SyncVar(False)
        self.last_stand_start_time = SyncVar(0.0)
        self.last_stand_active = SyncVar(False)
        self.last_stand_reveal_active = SyncVar(False)

        super().__init__(init_args=[pos, list(current_room_key), player_character_indice],
                         sync_vars={"pos": self.pos, "current_room_key": self.current_room_key,
                                    "visible_room_keys": self.visible_room_keys,
                                    "held_item_image_path": self.held_item_image_path,
                                    "held_item_name": self.held_item_name,
                                    "is_visible": self.is_visible,
                                    "game_start_time": self.game_start_time,
                                    "last_stand_starting": self.last_stand_starting,
                                    "last_stand_start_time": self.last_stand_start_time,
                                    "last_stand_active": self.last_stand_active,
                                    "last_stand_reveal_active": self.last_stand_reveal_active,
                                    **additional_sync_vars},
                         belonging_membership=belonging_membership)

    def on_held_item_image_path_sync_var_changed(self, new):
        try:
            if new != "":
                # Load and scale the image to be exactly 40x40 pixel
                self.held_item_image = pygame.transform.scale(pygame.image.load(new), (40, 40)).convert_alpha()
            else:
                self.held_item_image = None
        except FileNotFoundError:
            warn(f"The image_path: {new} is not a valid path!")


    def load_move_animation(self):
        """
        Load the move animation for the player.
        If already loaded, do nothing.
        """
        if self.animator is not None:
            return
        anim_folder_path = f"assets/textures/characters/{self.player_character}/animation/running"  # Animation folder path
        running_path = f"{anim_folder_path}/{self.player_character}"
        self.animator: Animator = Animator(
            back=Animation(*[f"{running_path}-back-{i}.png" for i in range(1, 5)]),
            front=Animation(
                *[f"{running_path}-front-{i}.png" for i in range(1, 5)]),
            left=Animation(
                *[f"{running_path}-left-{i}.png" for i in range(1, 5)]),
            right=Animation(
                *[f"{running_path}-right-{i}.png" for i in range(1, 5)]))

        self.image = self.animator.get_current_frame()
        self.rect = self.image.get_rect()
        self.rect.x = self.pos.value[0]
        self.rect.y = self.pos.value[1]

    def on_init_from_client(self):
        self.on_check_key.append(self.check_if_dash_key_pressed)
        self.load_move_animation()
        self._update_client()

    def last_stand(self):
        """Client API to initiate Last Stand sequence on the server."""
        if self.last_stand_active.value or self.last_stand_starting.value:
            return
        self.compute_server(self._activate_last_stand)

    def update_client(self):
        """
        Override the update_client function to update the player on the client
        """

    def _update_client(self):
        """
        This will update the player on the client (position, sprite, etc...)
        """
        old = self.held_item_image_path.value
        while self.is_alive:
            self._on_check_key()
            if old != self.held_item_image_path.value:
                old = self.held_item_image_path.value
                self.on_held_item_image_path_sync_var_changed(self.held_item_image_path.value)
            # Facing
            changed_pos = Vector2(self.pos.value) - self.old_pos
            if changed_pos.x != 0:
                self.facing = "left" if changed_pos.x < 0 else "right"
            elif changed_pos.y != 0:
                self.facing = "back" if changed_pos.y < 0 else "front"

            # Is moving?
            self.is_moving = Vector2(self.pos.value) != self.old_pos

            # Play animation if moving
            if self.is_moving:
                self.animator.play(self.facing, step=1)
                self.image = self.animator.get_current_frame()
            else:
                self.animator.stop()
                self.image = self.animator.get_animation_by_name(self.facing).get_frame_by_index(0)

            self.update_rect()  # update the player's rect'
            self.old_pos = Vector2(self.pos.value)  # update the old position

            # Update dash and dash recharge
            if self.is_dashing:
                self.update_dash()
            self.update_dash_recharge()

            if self.last_stand_starting.value:
                elapsed = time.time() - self.last_stand_start_time.value
                if elapsed >= 2.0:
                    self.compute_server(self._finish_last_stand)

                if elapsed >= 2.0:
                    if self.last_stand_reveal_active.value:
                        self.compute_server(self._deactivate_last_stand_reveal)

            # LAST STAND activated after 4min and 30 sec
            if self.game_start_time.value > 0 and time.time() - self.game_start_time.value >= 60*4 +30:
                self.last_stand()

            self.update_client()
            time.sleep(1 / FPS)

    def update_rect(self):
        """
        Update the player's rect according to the image rect and position
        """
        self.rect = self.image.get_rect()
        self.rect.x = self.pos.value[0]
        self.rect.y = self.pos.value[1]

    def block_collisions(self, actual_pos: Vector2, movement: Vector2):
        """
        This function will check for collisions between this player and the colliders' rect
        :param actual_pos: The actual position of the player
        :param movement: The movement of the player to check
        """
        new_pos = actual_pos + movement
        self.rect.x = int(new_pos.x)
        # Get wall colliders rect
        wall_colliders = ROOM_MANAGER.rooms.get(tuple(self.current_room_key.value)).get_colliders_rect(1)
        for hit in wall_colliders:
            if self.rect.colliderect(hit):
                if movement.x > 0:
                    self.rect.right = hit.left
                elif movement.x < 0:
                    self.rect.left = hit.right
                new_pos.x = self.rect.x

        self.rect.y = int(new_pos.y)

        for hit in wall_colliders:
            if self.rect.colliderect(hit):
                if movement.y > 0:
                    self.rect.bottom = hit.top
                elif movement.y < 0:
                    self.rect.top = hit.bottom
                new_pos.y = self.rect.y

        self.pos.value = tuple(new_pos)

    def check_visible_room(self):
        """
        Check for rooms that the player can see
        :return: True if can is into a door collider, False otherwise
        """
        # Check if the player is in a door collider
        visible_room = []
        # Get all door colliders
        doors_col: list[DoorCollider] = ROOM_MANAGER.rooms.get(tuple(self.current_room_key.value)).get_colliders(2)
        is_in_door = False
        door_col: DoorCollider = None
        for door in doors_col:
            if self.rect.colliderect(door.get_world_rect()):
                is_in_door = True
                door_col = door
                break
        if door_col:
            visible_room.append(door_col.get_neighbor_room_key(tuple(self.current_room_key.value)))

        visible_room.append(tuple(self.current_room_key.value))
        self.visible_room_keys.value = visible_room
        return is_in_door

    def check_current_room(self):
        current_key = tuple(self.current_room_key.value)
        current_room = ROOM_MANAGER.rooms.get(current_key)
        if current_room and self.rect.colliderect(current_room.room_rect):
            return

        for visible_key in self.visible_room_keys.value:
            if visible_key is None:
                continue
            key = tuple(visible_key)
            if key == current_key:
                continue
            room = ROOM_MANAGER.rooms.get(key)
            if room and self.rect.colliderect(room.room_rect):
                self.current_room_key.value = key
                return

        # Last resort: scan every room, but only on the player's current floor. Changing floors happens only
        # through the stairs, which set the room key explicitly. Walking must never "fall through" to the other floor.
        current_floor = get_floor(current_key)
        for key, room in ROOM_MANAGER.rooms.items():
            if get_floor(key) != current_floor:
                continue
            if self.rect.colliderect(room.room_rect):
                self.current_room_key.value = key
                return

    def _activate_last_stand(self):
        if self.last_stand_active.value or self.last_stand_starting.value:
            return

        # ==========================================
        # PHASE 1 — signal all clients to shake
        # and lock vampire movement for 2 seconds
        # ==========================================
        self.last_stand_starting.value = True
        self.last_stand_start_time.value = time.time()
        self.last_stand_reveal_active.value = True

    def _deactivate_last_stand_reveal(self):
        self.last_stand_reveal_active.value = False

    def _finish_last_stand(self):
        if self.last_stand_active.value:
            return
        self.last_stand_starting.value = False
        self.last_stand_active.value = True

    def on_movement(self, changed_pos: tuple[int, int], movement_kind: str = MOVEMENT_WALK):
        """
        - Call only on the 'Server' side
        This server-side function will change the position of the player if the movement is allowed

        :param changed_pos: A tuple of the coordinates to add or remove to the player to make it move
                            depending on its input.
        :param movement_kind: MOVEMENT_WALK, MOVEMENT_DASH or MOVEMENT_LUNGE, sent by the client.
        """
        # Check if movement are allowed
        if not self.allow_movement:
            return

        start_pos = Vector2(self.pos.value)
        self.block_collisions(Vector2(self.pos.value), Vector2(*changed_pos))
        self.update_rect()

        self.check_current_room()
        self.check_visible_room()
        # Only real walking makes footsteps (dash has its own sound). This used to check `self.is_dashing`,
        # which is always False here on the server, so footsteps were also sent during dashes.
        if movement_kind == MOVEMENT_WALK and Vector2(self.pos.value).distance_squared_to(start_pos) > 0:
            self._send_footstep_sound_to_others()

    def _on_check_key(self):
        keys = pygame.key.get_pressed()
        if GAME_STATE.paused:
            self._interact_was_pressed = keys[pygame.key.key_code(SETTINGS.key_binds["interact"])]
            return

        for func in self.on_check_key:
            func(keys)

    def check_if_dash_key_pressed(self, keys: dict[int, bool] = None):
        if not self.is_owner():
            return

        # Disable dash for vampire during last stand
        if self.player_character == "vampire" and self.last_stand_active.value:
            return

        held = keys[pygame.key.key_code(SETTINGS.key_binds["dash"])]
        if held:
            if not self._dash_key_held:
                self._dash_key_held = True
                self.dash()
        else:
            self._dash_key_held = False

    def dash(self):
        if self.dash_charges <= 0:
            return

        # Determine constants based on character type
        if self.player_character == "vampire":
            dash_speed = VAMPIRE_DASH_SPEED
        else:
            dash_speed = HUMAN_DASH_SPEED

        self.dash_charges -= 1
        t = Timer()
        t.reset_time()
        self._dash_recharge_timers.append(t)

        dx, dy = self._facing_to_vector()
        self.dash_velocity = Vector2(dx, dy) * dash_speed
        self.is_dashing = True
        # Dash feedback is immediate for the owner, while the server forwards it only to nearby visible players.
        SoundManager.play_sound_effect(DASH_SOUND_NAME)
        self.compute_server(self._send_dash_sound_to_others)

    def _facing_to_vector(self) -> tuple[int, int]:
        return {
            "right": (1, 0),
            "left": (-1, 0),
            "front": (0, 1),
            "back": (0, -1),
        }.get(self.facing, (0, 1))

    def update_dash(self):
        """
            Applies and decays the dash velocity each frame.
            Called every frame while a dash may be active.
        """
        if self.player_character == "vampire":
            min_speed = VAMPIRE_DASH_MIN_SPEED
            decay = VAMPIRE_DASH_DECAY
        else:
            min_speed = HUMAN_DASH_MIN_SPEED
            decay = HUMAN_DASH_DECAY

        if self.dash_velocity.length() > min_speed:
            # Tag the request as a dash: the server cannot see this client's `is_dashing` flag.
            self.compute_server(self.on_movement, tuple(self.dash_velocity), MOVEMENT_DASH)
            self.dash_velocity *= decay
        else:
            self.dash_velocity = Vector2(0, 0)
            self.is_dashing = False

    def update_dash_recharge(self):
        """
            Checks all active recharge timers and restores a charge for each that has expired.
            Each dash charge recharges independently, so multi-charge classes refill one at a time.
            Called every frame.
        """
        if self.player_character == "vampire":
            recharge_time = VAMPIRE_DASH_RECHARGE
            max_charges = VAMPIRE_DASH_CHARGES
        else:
            recharge_time = HUMAN_DASH_RECHARGE
            max_charges = HUMAN_DASH_CHARGES

        recharged = [t for t in self._dash_recharge_timers
                     if t.get_elapsed_time() >= recharge_time]
        for t in recharged:
            self._dash_recharge_timers.remove(t)
            self.dash_charges = min(self.dash_charges + 1, max_charges)  # Never exceed the cap

    def movements(self, keys: dict[int, bool] = None):
        """
        This will check for pressed keys and take into consideration the movements implied
        Only run if it is the owner of the player
        """
        # Check if the player is the owner and if pygame is initialized
        if pygame.get_init() and self.is_alive and self.is_owner():
            if self.is_interacting:
                return

            changed_pos = Vector2(0, 0)
            if keys[pygame.key.key_code(SETTINGS.key_binds["left"])]:
                changed_pos.x -= PLAYER_SPEED
            if keys[pygame.key.key_code(SETTINGS.key_binds["right"])]:
                changed_pos.x += PLAYER_SPEED
            if keys[pygame.key.key_code(SETTINGS.key_binds["up"])]:
                changed_pos.y -= PLAYER_SPEED
            if keys[pygame.key.key_code(SETTINGS.key_binds["down"])]:
                changed_pos.y += PLAYER_SPEED

            # The owner hears their own footsteps immediately; the server sends footsteps to other clients.
            FootstepManager.update_walking(changed_pos != Vector2(0, 0))

            if changed_pos != Vector2(0, 0):  # if movement detected
                self.compute_server(self.on_movement, tuple(changed_pos))

    def server_interaction(self):
        """Server-side: attempt to interact with a nearby object."""
        room_key = tuple(self.current_room_key.value)
        nearby_item = ITEM_MANAGER.get_nearby_item(self.rect, room_key)

        # Priority order for one press of the interact key:
        #   1. Something used in place right next to the player (stairs, hiding spot).
        #   2. The held item.
        #   3. Picking up a nearby item (refused if the hands are full, see ROItem._do_pickup).
        # Before, a held item always came first and the function returned even when the item could not be used
        # (garlic necklace: never; heal: at full HP). The player was then stuck: no stairs, no hiding, no pickups.

        # 1. Stairs / hiding spots
        if nearby_item is not None and nearby_item.is_used_in_place:
            nearby_item.on_interacted(self)
            return

        # 2. Use the held item
        if self.held_item is not None:
            if self.held_item.on_use(self):  # Check if the usage of the object is allowed
                self.held_item = None  # Disappear after usage
                self.held_item_image_path.value = ""
                self.held_item_name.value = ""
            return

        # 3. Pick up a nearby item
        if nearby_item is not None:
            nearby_item.on_interacted(self)

    def _send_footstep_sound_to_others(self):
        # Other nearby/visible clients hear this player's footsteps; the owner already plays them locally.
        now = time.monotonic()
        if now < self._next_remote_footstep_at:
            return

        self._next_remote_footstep_at = now + FOOTSTEP_REMOTE_INTERVAL_SECONDS
        GameplaySoundManager.play_sound_in_room(self, FOOTSTEP_SOUND_NAME)

    def _send_dash_sound_to_others(self):
        # Dash is charge-limited, so it only needs the optimized audible-player send path.
        GameplaySoundManager.play_sound_in_room(self, DASH_SOUND_NAME)

    def server_stop_interaction(self):
        """Server-side: notify current nearby item that interaction stopped."""
        room_key = tuple(self.current_room_key.value)
        nearby_item = ITEM_MANAGER.get_nearby_item(self.rect, room_key)
        if nearby_item is not None and hasattr(nearby_item, "stop_interact"):
            nearby_item.stop_interact(self)

    def on_try_interact(self, keys: dict[int, bool]):
        """Check for interact key pressed/held"""
        if not self.is_owner():
            return

        interact_pressed = keys[pygame.key.key_code(SETTINGS.key_binds["interact"])]
        room_key = self.current_room_key.value
        nearby_item = ITEM_MANAGER.get_nearby_item(self.rect, tuple(room_key))

        # Trigger only on the frame the key goes DOWN (one interaction per press).
        # This used to fire every frame while the key was held (~60 times per second), which:
        #   - used an item the frame after picking it up,
        #   - toggled hiding / carrying a teammate on and off every frame,
        #   - bounced players up and down the stairs (each staircase lands on the other one).
        # `_interact_was_pressed` was already tracked for this (also while paused) but never checked.
        just_pressed = interact_pressed and not self._interact_was_pressed

        if just_pressed:
            if nearby_item is not None and not nearby_item.pickable:
                # Call on client for immediate hold/feedback
                is_busy = nearby_item.on_interacted(self)
                self.is_interacting = bool(is_busy)
            
            # Authoritative server call
            self.compute_server(self.server_interaction)
        elif not interact_pressed:
            if self.is_interacting:
                self.is_interacting = False
                self.compute_server(self.server_stop_interaction)

        self._interact_was_pressed = interact_pressed

    def debug_draw(self, screen, camera):
        """Draw dash charges on top of the player."""
        if self.player_character == "vampire":
            max_charges = VAMPIRE_DASH_CHARGES
            recharge_time = VAMPIRE_DASH_RECHARGE
        else:
            max_charges = HUMAN_DASH_CHARGES
            recharge_time = HUMAN_DASH_RECHARGE

        for i in range(max_charges):
            r = pygame.Rect(self.rect.x + i * 12, self.rect.y - 10, 8, 8)

            if i < self.dash_charges:
                colour = (0, 220, 255, 120)
                surf = pygame.Surface((8, 8), pygame.SRCALPHA)
                surf.fill(colour)
                screen.blit(surf, camera.world_to_screen(r.x, r.y))
            else:
                # Calculate progress for the charge currently recharging
                charge_index = i - self.dash_charges
                if 0 <= charge_index < len(self._dash_recharge_timers):
                    timer = self._dash_recharge_timers[charge_index]
                    progress = min(1.0, timer.get_elapsed_time() / recharge_time)

                    # Background
                    bg_surf = pygame.Surface((8, 8), pygame.SRCALPHA)
                    bg_surf.fill((40, 60, 80, 120))
                    screen.blit(bg_surf, camera.world_to_screen(r.x, r.y))

                    # Fill
                    fill_h = int(8 * progress)
                    if fill_h > 0:
                        fill_surf = pygame.Surface((8, fill_h), pygame.SRCALPHA)
                        fill_surf.fill((0, 220, 255, 120))
                        screen.blit(fill_surf, camera.world_to_screen(r.x, r.y + (8 - fill_h)))
                else:
                    bg_surf = pygame.Surface((8, 8), pygame.SRCALPHA)
                    bg_surf.fill((40, 60, 80, 120))
                    screen.blit(bg_surf, camera.world_to_screen(r.x, r.y))
