from typing import TYPE_CHECKING

from pyreverb.reverb import ReverbManager

from src.entities.human import Human
from src.entities.vampire import Vampire
from src.items.items import ItemFunctionality, ROItem

if TYPE_CHECKING:
    from src.entities.player import Player

INTERACTION_RADIUS = 32


class SaltcellarItemFunctionality(ItemFunctionality):
    """An item that place salt on the ground. When the vampire walk into the salt he is slow"""

    def __init__(self):
        super().__init__(item_name="Saltcellar")

    def on_pickup(self, player: "Player") -> bool:
        if isinstance(player, Human):
            super().on_pickup(player)
            return True
        return False

    def on_use(self, player: "Player") -> bool:
        # Place salt on the ground
        x, y = player.pos.value
        ReverbManager.add_new_reverb_object(
            SaltROItem("assets/textures/items/salt.png", x, y, player.current_room_key.value))
        return True


@ReverbManager.reverb_object_attribute
class SaltROItem(ROItem):
    def __init__(
            self, image_path: str, pos_x: int, pos_y: int, room_key: tuple[int, int], pickable: bool = False,
            functionality: ItemFunctionality | None = None,
            interaction_radius: int = 64,
            belonging_membership: int = 0):
        super().__init__(image_path, pos_x, pos_y, room_key, pickable, functionality, interaction_radius, 1.0, belonging_membership)
        # Same rule as ROItem: init_args go over the network as JSON, so never send the functionality object.
        # Salt never has one anyway; the None keeps the argument order matching __init__.
        self.init_args = [image_path, pos_x, pos_y, list(room_key), pickable, None, interaction_radius]

    def on_collide_with_player(self, player: "Player"):
        if isinstance(player, Vampire):
            vampire: Vampire = player
            # On collision with vampire, slow down the vampire
            vampire.apply_slow()
            self.destroy()



def build_saltcellar_item(pos_x: int, pos_y: int, room_key: tuple[int, int]) -> ROItem:
    return ROItem("assets/textures/items/saltcellar_item.png", pos_x=pos_x, pos_y=pos_y, room_key=room_key,
                  functionality=SaltcellarItemFunctionality(),
                  interaction_radius=INTERACTION_RADIUS)
