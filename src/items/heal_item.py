from src.entities.human import Human
from src.entities.player import Player
from src.items.items import ItemFunctionality, ROItem

INTERACTION_RADIUS = 32


class HealItem(ItemFunctionality):
    """A healing item."""

    def __init__(self, heal_amount: int = 1):
        super().__init__(item_name="heal_potion")
        self.heal_amount = heal_amount

    def on_pickup(self, player: Player) -> bool:
        if isinstance(player, Human):
            super().on_pickup(player)
            return True
        return False

    def on_use(self, player) -> bool:
        human: Human = player
        if 2 > human.hp.value > 0:
            human.hp.value += self.heal_amount
            super().on_use(player)
            return True
        return False


def build_heal_item(pos_x: int, pos_y: int, room_key: tuple[int, int]) -> ROItem:
    return ROItem("assets/textures/items/heal_item.png", pos_x=pos_x, pos_y=pos_y, room_key=room_key,
                  functionality=HealItem(1),
                  interaction_radius=INTERACTION_RADIUS)
