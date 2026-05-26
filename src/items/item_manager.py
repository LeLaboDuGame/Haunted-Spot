# ItemManager singleton

from typing import TYPE_CHECKING

from pygame import Surface, Rect, Vector2

from src.config import TILE_SIZES

if TYPE_CHECKING:
    # Import ROItem
    from src.items.items import ROItem


class ItemManager:
    """
    Tracks every live ROItem in the world, by room.
    """

    def __init__(self):

        # { (rx, ry): [ROItem, …] }
        self._items: dict[tuple[int, int], list["ROItem"]] = {}

    # Registrations

    def _register(self, item: "ROItem") -> None:
        key = item.room_key
        if key not in self._items:
            self._items[key] = []
        self._items[key].append(item)

    def _unregister(self, item: "ROItem") -> None:
        key = item.room_key
        if key in self._items and item in self._items[key]:
            self._items[key].remove(item)

    # Get methods (server-side, called from player.py)

    def get_items_in_room(self, room_key: tuple[int, int]) -> list["ROItem"]:
        """Return a list of all live ROItems in a room."""
        return list(self._items.get(room_key, []))

    def get_nearby_item(self, player_rect: Rect, room_key: tuple[int, int]) -> "ROItem | None":
        """
        Return the closest live ROItem in the circle of radius pixels of the player center, or None.
        Called by player.on_try_interact() on the server.
        """

        player_center = Vector2(player_rect.centerx, player_rect.centery)
        best: "ROItem | None" = None
        best_dist = float("inf")

        for item in self.get_items_in_room(room_key):
            # continue if the item is not alive
            if not item.is_alive:
                continue

            item_center = Vector2(item.rect.centerx, item.rect.centery)
            dist = player_center.distance_to(item_center)
            if dist <= item.interaction_radius and dist < best_dist:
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
