from typing import TYPE_CHECKING

from src.entities.human import Human
from src.entities.vampire import Vampire
from src.items.items import ItemFunctionality, ROItem
from src.room import ROOM_MANAGER

if TYPE_CHECKING:
    from src.entities.player import Player

INTERACTION_RADIUS = 32


class GarlicNecklaceFunctionality(ItemFunctionality):
    """An item that place salt on the ground. When the vampire walk into the salt he is slow"""

    def __init__(self):
        super().__init__(item_name="Garlic Necklace")
        self.ref = None

    def on_pickup(self, player: "Player") -> bool:
        if isinstance(player, Human):
            super().on_pickup(player)
            human: Human = player
            self.ref = self.check_for_vampire_attack
            human.on_damage.append(self.ref)
            return True
        return False

    def check_for_vampire_attack(self, human: "Human", damager: "Human | Vampire | None", damage: int):
        if damager and isinstance(damager, Vampire):
            self.print_item(f"[{self.item_name}] Cancel attack of the vampire fear him!")
            human.hp.value += damage  # rectify the damage
            # tp the vampire away
            vampire: "Vampire" = damager
            room, _ = ROOM_MANAGER.get_random_room()
            # fit_size: pick a spot where the whole vampire fits without overlapping a wall.
            pos = ROOM_MANAGER.get_random_pos_in_room(room, fit_size=vampire.rect.size)
            # get_random_pos_in_room returns None if no free spot is found. Skip the teleport then
            # (the hit is still cancelled) instead of crashing on `pos.x`.
            if pos is not None:
                vampire.current_room_key.value = room
                vampire.pos.value = (pos.x, pos.y)
                # Refresh everything derived from the position, like the stairs do. Otherwise
                # `visible_room_keys` still lists the old room, and the vampire's screen draws the
                # wrong (black) room until they move.
                vampire.update_rect()
                vampire.check_visible_room()

            # destroy this item
            human.held_item = None
            human.held_item_name.value = ""
            human.held_item_image_path.value = ""

            human.on_damage.remove(self.ref)

    def on_use(self, player: "Player") -> bool:
        return False


def build_garlic_necklace_item(pos_x: int, pos_y: int, room_key: tuple[int, int]) -> ROItem:
    return ROItem("assets/textures/items/garlic_necklace_item.png", pos_x=pos_x, pos_y=pos_y, room_key=room_key,
                  functionality=GarlicNecklaceFunctionality(),
                  interaction_radius=INTERACTION_RADIUS)
