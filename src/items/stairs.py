from typing import TYPE_CHECKING
import pygame
from pygame import Vector2
from pyreverb.reverb import ReverbManager

from src.items.items import ROItem

if TYPE_CHECKING:
    from src.entities.player import Player

@ReverbManager.reverb_object_attribute
class StairsROItem(ROItem):
    """
    An interactable item that teleports a player to a destination room and position.
    """
    def __init__(
            self,
            image_path: str,
            pos_x: int,
            pos_y: int,
            room_key: tuple[int, int],
            destination_room_key: tuple[int, int],
            destination_pos: Vector2 | tuple[int, int],
            interaction_radius: int = 64
    ):
        # Stairs are NOT pickable
        super().__init__(
            image_path=image_path,
            pos_x=pos_x,
            pos_y=pos_y,
            room_key=room_key,
            pickable=False,
            interaction_radius=interaction_radius
        )
        self.destination_room_key = tuple(destination_room_key)
        self.destination_pos = Vector2(*destination_pos)

    def on_interact(self, player: "Player") -> None:
        """
        Teleports the player to the destination.
        """
        print(f"[Stairs] Teleporting {player} to {self.destination_room_key} at {self.destination_pos}")
        
        # Update player position and room key
        player.pos.value = list(self.destination_pos)
        player.current_room_key.value = list(self.destination_room_key)
        
        # Update player's internal state
        player.update_rect()
        player.check_current_room()
        player.check_visible_room()
