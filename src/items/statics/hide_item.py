import threading
import time
from typing import TYPE_CHECKING

from src.config import HIDE_MAX_TIME
from src.entities import player
from src.items.items import ItemFunctionality, ROItem
from src.utils.timer import Timer

if TYPE_CHECKING:
    from src.entities.player import Player

INTERACTION_RADIUS = 32


class HideItemFunctionality(ItemFunctionality):
    """A static item to hide"""

    def __init__(self):
        self.player_hide: "Player | None" = None
        self.timer: threading.Timer = None
        self.is_hiding = False
        super().__init__(item_name="Hide")

    def _hide(self, player: "Player"):
        if not player:
            return
        self.is_hiding = True
        self.player_hide = player
        player.allow_movement = False
        player.is_visible.value = False
        self.timer = threading.Timer(HIDE_MAX_TIME, self.on_max_hiding_time)
        self.timer.start()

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

    def on_pickup(self, player: "Player") -> bool:
        if not self.player_hide:
            self.print_item(f"[{self.item_name}] A player is hiding")
            self._hide(player)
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
                  interaction_radius=INTERACTION_RADIUS)
