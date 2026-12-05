import threading
from typing import TYPE_CHECKING

from src.config import HIDE_MAX_TIME
from src.entities.human import Human
from src.entities.vampire import Vampire
from src.items.items import ItemFunctionality, ROItem

if TYPE_CHECKING:
    from src.entities.player import Player

INTERACTION_RADIUS = 32


class HideItemFunctionality(ItemFunctionality):
    """A static item to hide"""

    def __init__(self):
        self.player_hide: "Player | None" = None
        self.timer: threading.Timer = None
        self.is_hiding = False
        self.ref = self.check_for_vampire_attack
        # A hiding spot is used where it stands and never goes into the player's hand. This gives it priority
        # over a held item, and lets players hide while holding something.
        super().__init__(item_name="Hide", goes_in_hand=False)

    def _hide(self, player: "Player"):
        if not player:
            return
        self.is_hiding = True
        self.player_hide = player
        player.allow_movement = False
        player.is_visible.value = False
        self.timer = threading.Timer(HIDE_MAX_TIME, self.on_max_hiding_time)
        self.timer.start()

    def check_for_vampire_attack(self, human: "Human", damager: "Human | Vampire | None", damage: int):
        if damager and isinstance(damager, Vampire):
            self.print_item(f"[{self.item_name}] Cancel attack of the vampire!")
            human.hp.value += damage  # rectify the damage

    def _unhide(self, player: "Player"):
        if not player:
            return

        if self.timer:
            self.timer.cancel()
        self.timer = None
        self.is_hiding = False
        self.player_hide = None
        player.allow_movement = True
        player.is_visible.value = True

        # Stop cancelling vampire damage once the player leaves the hiding spot.
        # This handler used to stay registered forever, so the player stayed invulnerable after hiding once.
        # Hiding again added a second copy, and with two copies each bite gave hp back (a vampire bite HEALED).
        if isinstance(player, Human) and self.ref in player.on_damage:
            player.on_damage.remove(self.ref)

    def on_pickup(self, player: "Player") -> bool:
        if not self.player_hide:
            self.print_item(f"[{self.item_name}] A player is hiding")
            self._hide(player)
            if isinstance(player, Human):
                super().on_pickup(player)
                human: Human = player
                self.ref = self.check_for_vampire_attack
                # Never register the handler twice (removed again in _unhide).
                if self.ref not in human.on_damage:
                    human.on_damage.append(self.ref)
        elif self.player_hide == player:
            self.print_item(f"[{self.item_name}] A player is not hiding anymore")
            self._unhide(player)
        return False

    def on_max_hiding_time(self):
        self.print_item(f"[{self.item_name}] max hiding time reached. The player is not hiding anymore")
        self._unhide(self.player_hide)

    def on_use(self, player: "Player") -> bool:
        return False


def build_hide_item(texture: str, pos_x: int, pos_y: int, room_key: tuple[int, int]) -> ROItem:
    return ROItem(texture, pos_x=pos_x, pos_y=pos_y, room_key=room_key,
                  functionality=HideItemFunctionality(),
                  interaction_radius=INTERACTION_RADIUS, scale=2)
