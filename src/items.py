from __future__ import annotations

import pygame
from pygame import Rect, Surface, Vector2
from pyreverb.reverb import ReverbObject, ReverbManager, SyncVar

from src.config import TILE_SIZES


DEFAULT_PICKUP_SOUND = "objects/Pick-up_object.mp3"


def send_sound_effect_to_player(player, sound_name: str | None) -> None:
    # Sound playback is client-side, so the server sends the effect only to the owner of this player.
    if sound_name is None or ReverbManager.REVERB_CONNECTION is None:
        return

    player_membership = getattr(player, "belonging_membership", None)
    for client_socket in list(ReverbManager.REVERB_CONNECTION.clients.values()):
        try:
            if client_socket.getpeername()[1] == player_membership:
                ReverbManager.REVERB_CONNECTION.send_to(client_socket, "play_sound_effect", sound_name)
                return
        except OSError:
            continue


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
    ):
        self.item_name = item_name
        self.pickup_sound = pickup_sound
        self.use_sound = use_sound

    def on_pickup(self, player) -> None:
        """
        Called once when the player picks this item from the ground.
        :param player: The Player that picked up the item.
        """
        print(f"[ItemFunctionality] picked up '{self.item_name}'")

    def on_use(self, player) -> None:
        """
        Called each time the player presses the interact key while holding this item.
          Override to implement the item effect.
        :param player: The Player that is using the item.
        """
        print(f"[ItemFunctionality] used '{self.item_name}' — override on_use to add logic!")



    def play_pickup_sound(self, player) -> None:
        # This is called only from the pickable item pickup path, not every interact action.
        send_sound_effect_to_player(player, self.pickup_sound)

    def play_use_sound(self, player) -> None:
        # Usable items can opt into use sounds without duplicating networking code.
        send_sound_effect_to_player(player, self.use_sound)

    def can_be_picked_up_by(self, player) -> bool:
        # Most pickable items can be picked up by every player type.
        return True


# Items placeholders

class HealItem(ItemFunctionality):
    """Random object 1"""

    def __init__(self, heal_amount: int = 1):
        # Heal plays its sound when used, not when picked up.
        super().__init__(item_name="heal_potion", use_sound="objects/Heal.mp3")
        self.heal_amount = heal_amount

    def can_be_picked_up_by(self, player) -> bool:
        # Vampires should not be able to pick up or later use heal items.
        return getattr(player, "player_character", "") != "vampire"

    def on_use(self, player) -> None:
        # Guard use as well as pickup in case an old state gives a heal to a vampire.
        if not self.can_be_picked_up_by(player):
            return

        hp = getattr(player, "hp", None)
        if hp is None:
            return

        old_hp = hp.value
        hp.value = min(2, old_hp + self.heal_amount)
        self.play_use_sound(player)
        print(f"[HealItem] healed from {old_hp} to {hp.value} HP!")


class TrapItem(ItemFunctionality):
    """Random object 2"""

    def __init__(self):
        super().__init__(item_name="trap")

    def on_use(self, player) -> None:
        print(f"[TrapItem] placed a trap!")



# ItemManager singleton


class ItemManager:
    """
    Tracks every live ROItem in the world, by room.
    """

    def __init__(self):
        # { (rx, ry): [ROItem, …] }
        self._items: dict[tuple[int, int], list[ROItem]] = {}

    # Registrations

    def _register(self, item: ROItem) -> None:
        key = item.room_key
        if key not in self._items:
            self._items[key] = []
        self._items[key].append(item)

    def _unregister(self, item: ROItem) -> None:
        key = item.room_key
        if key in self._items and item in self._items[key]:
            self._items[key].remove(item)


    # Get methods (server-side, called from player.py)


    def get_items_in_room(self, room_key: tuple[int, int]) -> list[ROItem]:
        """Return a list of all live ROItems in a room."""
        return list(self._items.get(room_key, []))

    def get_nearby_item(self, player_rect: Rect, room_key: tuple[int, int], radius: int = TILE_SIZES * 2) -> ROItem | None:
        """
        Return the closest live ROItem in the circle of radius pixels of the player center, or None.
        Called by player.on_try_interact() on the server.
        """
        player_center = Vector2(player_rect.centerx, player_rect.centery)
        best: ROItem | None = None
        best_dist = float("inf")

        for item in self.get_items_in_room(room_key):
            if not item.is_alive:
                continue
            item_center = Vector2(item.rect.centerx, item.rect.centery)
            dist = player_center.distance_to(item_center)
            if dist <= radius and dist < best_dist:
                best_dist = dist
                best = item

        return best


    # Rendering (client-side, called from game.py)


    def draw_room_items(self, room_key: tuple[int, int], screen: Surface, camera) -> None:
        """
        Draw all live ROItems that belong to room_key.
        Called from GameRenderer.draw() for each visible room.
        """
        for item in self.get_items_in_room(room_key):
            if item.is_alive and item.image is not None:
                camera.draw(screen, item.image, item.rect.x, item.rect.y)


# Global singleton - Needs to be imported everywhere
ITEM_MANAGER: ItemManager = ItemManager()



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

        super().__init__(
            init_args=[image_path, pos_x, pos_y, list(room_key), pickable, None, interaction_radius],
            sync_vars={"is_on_ground": self.is_on_ground},
            belonging_membership=belonging_membership,
        )


    def on_init_from_client(self) -> None:
        """Load the sprite on the client after the RO is replicated remotely."""
        self._load_image()

    def _load_image(self) -> None:
        try:
            self.image = pygame.image.load(self.image_path).convert_alpha()
        except Exception as e:
            print(f"[ROItem] Could not load image '{self.image_path}': {e}")
            self.image = pygame.Surface((TILE_SIZES, TILE_SIZES), pygame.SRCALPHA)
            self.image.fill((255, 165, 0, 200))

        self.rect = self.image.get_rect()
        self.rect.x = self.pos_x
        self.rect.y = self.pos_y


    # Server-side interaction, called by player.on_try_interact in ITEM_MANAGER.get_nearby_item


    def on_interacted(self, player) -> None:
        """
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
        """Handle pickup for pickable items."""
        if self.functionality is not None and not self.functionality.can_be_picked_up_by(player):
            return

        if self.functionality is not None:
            self.functionality.on_pickup(player)
            self.functionality.play_pickup_sound(player)

        # Replaces any previously held item
        player.held_item = self.functionality

        # Clean up before destruction so draw loops never see a zombie entry
        ITEM_MANAGER._unregister(self)

        # Destroy this RO — PyReverb propagates removal to all clients
        ReverbManager.remove_reverb_object(self.uid)

    def on_interact(self, player) -> None:
        """
        Called server-side when a player interacts with a non-pickable ROItem.
        Override this in a subclass to implement chest-opening, lever-pulling, etc.

        :param player: The Player that interacted.
        """
        print(f"[ROItem] interacted with non-pickable item at ({self.pos_x}, {self.pos_y})"
              f" — override on_interact() to add logic!")
