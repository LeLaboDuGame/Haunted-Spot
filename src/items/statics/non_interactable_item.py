from typing import TYPE_CHECKING

from src.items.items import ROItem

if TYPE_CHECKING:
    from src.entities.player import Player


def build_non_interactable_item(texture: str, pos_x: int, pos_y: int, room_key: tuple[int, int]) -> ROItem:
    return ROItem(
        image_path=texture,
        pos_x=pos_x,
        pos_y=pos_y,
        room_key=room_key,
        pickable=False,
        functionality=None,
        interaction_radius=0,
    )