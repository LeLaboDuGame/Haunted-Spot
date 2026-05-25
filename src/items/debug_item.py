from typing import TYPE_CHECKING

from src.items.items import ItemFunctionality, ROItem
if TYPE_CHECKING:
    from src.entities.player import Player
INTERACTION_RADIUS = 32


class DebugItemFunctionality(ItemFunctionality):
    """A debug item. To debug lol
    I am genius
    I have created an item just to debug
    lol
    xd
    ptdr
    c'est vrmt une dinguerie"""

    def __init__(self):
        super().__init__(item_name="Debug Item")

    def on_pickup(self, player: "Player") -> bool:
        super().on_pickup(player)
        return True

    def on_use(self, player: "Player") -> bool:
        super().on_use(player)
        return True


def build_debug_item(pos_x: int, pos_y: int, room_key: tuple[int, int]) -> ROItem:
    return ROItem("assets/textures/items/debug_item.png", pos_x=pos_x, pos_y=pos_y, room_key=room_key,
                  functionality=DebugItemFunctionality(),
                  interaction_radius=INTERACTION_RADIUS)
