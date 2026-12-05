from __future__ import annotations

import time
from warnings import warn

import pygame
from colorama import Fore, Back, Style
from pygame import Rect, Surface, Vector2
from pyreverb.reverb import ReverbObject, ReverbManager, SyncVar

from src.config import TILE_SIZES
from src.music_and_sound import GameplaySoundManager


DEFAULT_PICKUP_SOUND = "objects/Pick-up_object.mp3"


def send_sound_effect_to_player(player, sound_name: str | None) -> None:
    # Sound playback is client-side, so the server sends the effect only to the owner of this player.
    GameplaySoundManager.play_sound_for_player(player, sound_name)
from src.items.item_manager import ITEM_MANAGER


# ItemFunctionality

class ItemFunctionality:
    """
    Base class for pickable item logic.
    Subclass this and override on_pickup / on_use to implement final items.

    on_pickup : called server-side the moment a player picks the item up.
    on_use    : called server-side when the player presses the interact key while this item is in their held_item slot.
    """

    def __init__(
            self,
            item_name: str = "item",
            pickup_sound: str | None = DEFAULT_PICKUP_SOUND,
            use_sound: str | None = None,
            goes_in_hand: bool = True,
    ):
        """
        :param goes_in_hand: True for items the player carries (heal, salt, garlic...). False for things used
                             where they stand that never go into the player's hand (e.g. hiding spots).
        """
        self.item_name = item_name
        self.pickup_sound = pickup_sound
        self.use_sound = use_sound
        self.goes_in_hand = goes_in_hand

    def on_pickup(self, player) -> bool:
        """
        Called once when the player picks this item from the ground.
        :param player: The Player that picked up the item.
        """
        self.print_item(f"{player.player_character} picked up '{self.item_name}'")
        return True

    def on_use(self, player) -> bool:
        """
        Called each time the player presses the interact key while holding this item.
          Override to implement the item effect.
        :param player: The Player that is using the item.
        """
        self.print_item(f"{player.player_character} used '{self.item_name}'")
        return True

    def print_item(self, msg):
        print(f"{Back.LIGHTYELLOW_EX + Fore.RED}[{Fore.RESET}ITEM{Fore.RED}]{Style.RESET_ALL} {msg}")

    def play_pickup_sound(self, player) -> None:
        # This is called only from the pickable item pickup path, not every interact action.
        send_sound_effect_to_player(player, self.pickup_sound)

    def play_use_sound(self, player) -> None:
        # Usable items can opt into use sounds without duplicating networking code.
        send_sound_effect_to_player(player, self.use_sound)

    def can_be_picked_up_by(self, player) -> bool:
        # Most pickable items can be picked up by every player type.
        return True

# ROItem - the networked and renderable world item/interactable


@ReverbManager.reverb_object_attribute
class ROItem(ReverbObject):
    """
    A static ReverbObject representing either:
        - a pickable item lying on the ground  (pickable=True), or
        - a static interactable object         (pickable=False, e.g. a chest).

    No SyncVars are used because position never changes.


    Server-side instantiation example::

        item = ROItem(
            image_path="assets/textures/items/heal.png",
            pos_x=320, pos_y=192,
            room_key=(0, 0),
            pickable=True,
            functionality=HealItem(heal_amount=1),
            belonging_membership=0,
        )
        ReverbManager.add_new_reverb_object(item)

    Destruction (removes from all clients automatically):

        ReverbManager.remove_reverb_object(item.uid)
    """

    def __init__(
            self,
            image_path: str,
            pos_x: int,
            pos_y: int,
            room_key: tuple[int, int],
            pickable: bool = True,
            functionality: ItemFunctionality | None = None,
            interaction_radius: int = TILE_SIZES / 2,
            scale: float = 1.0,
            belonging_membership: int = 0,
    ):
        """
        :param image_path:          Path to the item sprite.
        :param pos_x:               World X position in pixels.
        :param pos_y:               World Y position in pixels.
        :param room_key:            (rx, ry) room this item stays in.
        :param pickable:            True  : picked up on interact, destroys self.
                                    False : stays alive, calls on_interact().
        :param functionality:       ItemFunctionality instance (server-side only). Ignored when pickable=False.
        :param interaction_radius:  Distance in pixels within which a player can interact with this item.
        :param belonging_membership: PyReverb membership (None = server-owned).
        """
        self.scale = scale
        self.image_path = image_path
        self.pos_x = pos_x
        self.pos_y = pos_y
        self.room_key = tuple(room_key)
        self.pickable = pickable
        self.functionality: ItemFunctionality | None = functionality
        self.interaction_radius = interaction_radius

        self.image: Surface | None = None

        self.rect = Rect(pos_x, pos_y, TILE_SIZES, TILE_SIZES)

        ITEM_MANAGER._register(self)

        self.is_on_ground = SyncVar(True)
        # init_args are sent to clients as JSON so they can rebuild this object, so they must be JSON-serializable.
        # `functionality` is a Python object that only exists on the server (pickup/use logic), so clients receive
        # None in its slot. Sending the object itself makes json.dumps raise and crashes server_sync().
        self.init_args = [image_path, pos_x, pos_y, list(room_key), pickable, None, interaction_radius, scale]

        super().__init__(
            init_args=self.init_args,
            sync_vars={"is_on_ground": self.is_on_ground},
            belonging_membership=belonging_membership,
        )

    def on_init_from_client(self) -> None:
        """Load the sprite on the client after the RO is replicated remotely."""
        self._load_image()

    def on_init_from_server(self):
        from src.entities.player import Player

        while self.is_alive:
            for player in ReverbManager.get_all_ro_by_type(Player):
                # tuple(): room keys can arrive as lists (JSON has no tuples) and [0, 1] != (0, 1) in Python.
                if tuple(player.current_room_key.value) == self.room_key:
                    player_center: Vector2 = Vector2(*player.rect.center)
                    if player_center.distance_to((self.pos_x, self.pos_y)) <= self.interaction_radius:
                        self.on_collide_with_player(player)
            time.sleep(1 / 15)  # Low check to avoid lag

    def on_collide_with_player(self, player):
        """
        - Called when a player collides with the item
        - Override this function
        """
        pass

    def _load_image(self) -> None:
        try:
            self.image = pygame.image.load(self.image_path).convert_alpha()
            self.image = pygame.transform.scale(self.image, (TILE_SIZES, TILE_SIZES)).convert_alpha()
        except Exception as e:
            warn(f"[ROItem] Could not load image '{self.image_path}': {e}")
            self.image = pygame.Surface((TILE_SIZES, TILE_SIZES), pygame.SRCALPHA)
            self.image.fill((255, 165, 0, 200))

        self.rect = self.image.get_rect()
        self.rect.x = self.pos_x
        self.rect.y = self.pos_y

    # Server-side interaction, called by player.on_try_interact in ITEM_MANAGER.get_nearby_item

    @property
    def is_used_in_place(self) -> bool:
        """
        - Server side (functionality only exists on the server)
        True for things used where they stand (stairs, hiding spots), False for items that go into the hand.
        Player.server_interaction gives these priority over the held item.
        """
        if not self.pickable:
            return True
        return self.functionality is not None and not self.functionality.goes_in_hand

    def on_interacted(self, player) -> None:
        """
        Server Side normally
        Called by player.on_try_interact when this item is the nearest item within range.

        - pickable=True  : runs on_pickup, gives functionality to player, then destroys this RO.
        - pickable=False : runs on_interact, item stays alive.
        """
        if not self.is_alive:
            return

        if self.pickable:
            self._do_pickup(player)
        else:
            self.on_interact(player)

    def _do_pickup(self, player) -> None:
        """
        Server Side normally
        Handle pickup for pickable items.
        """
        if self.functionality is not None:
            # Hands full: one held item at a time. Swapping is not allowed because the old item would be
            # dropped without cleanup. The garlic necklace, for example, would keep protecting the player
            # through its on_damage handler while no longer shown as held.
            if self.functionality.goes_in_hand and player.held_item is not None:
                return

            if self.functionality.on_pickup(player):
                # Replaces any previously held item
                player.held_item = self.functionality
                player.held_item_name.value = self.functionality.item_name
                player.held_item_image_path.value = self.image_path
                self.functionality.play_pickup_sound(player)

                self.destroy()


    def on_interact(self, player) -> None:
        """
        Called server-side when a player interacts with a non-pickable ROItem.
        Override this in a subclass to implement chest-opening, lever-pulling, etc.
        :param player: The Player that interacted.
        """
        print(f"[ROItem] interacted with non-pickable item at ({self.pos_x}, {self.pos_y})"
              f" — override on_interact() to add logic!")

    def destroy(self):
        """
        Destroy this ROItem.
        """
        # Clean up before destruction so draw loops never see a zombie entry
        ITEM_MANAGER._unregister(self)

        # Destroy this RO — PyReverb propagates removal to all clients
        ReverbManager.remove_reverb_object(self.uid)