from typing import TYPE_CHECKING
import pygame
from pygame import Vector2
from pyreverb.reverb import ReverbManager, ReverbSide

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
            interaction_radius: int = 64,
            belonging_membership: int = 0
    ):
        # `belonging_membership` is required: clients rebuild every networked object with
        # `cls(*init_args, belonging_membership=bm)`. Without this parameter, building the stairs on a
        # client raises a TypeError inside the sync handler, so the stairs never appear for players.

        # Stairs are NOT pickable
        super().__init__(
            image_path=image_path,
            pos_x=pos_x,
            pos_y=pos_y,
            room_key=room_key,
            pickable=False,
            interaction_radius=interaction_radius,
            belonging_membership=belonging_membership
        )
        # Must match this __init__'s positional parameters (not ROItem's), since clients call
        # StairsROItem(*init_args). All values are plain lists/ints so they survive JSON.
        self.init_args = [image_path, pos_x, pos_y, list(room_key), list(destination_room_key), list(destination_pos), interaction_radius]
        self.destination_room_key = tuple(destination_room_key)
        self.destination_pos = Vector2(*destination_pos)

    def on_interact(self, player: "Player") -> None:
        """
        Teleports the player to the destination.
        Server-side only.
        """
        # Player.on_try_interact also calls on_interacted() locally on the client for non-pickable items.
        # SyncVar writes are ignored on the client (PyReverb only logs a warning), so the real teleport must
        # happen on the server, which then syncs the new position to everyone.
        if ReverbManager.REVERB_SIDE != ReverbSide.SERVER:
            return

        print(f"[Stairs] Teleporting {player} to {self.destination_room_key} at {self.destination_pos}")

        # Update player position and room key.
        # Store the room key as a tuple, like every other server-side room key: comparisons such as
        # `room_key == item.room_key` are False between a list and a tuple ([0, 1] != (0, 1)), which broke
        # item collisions (e.g. salt) for anyone who had used the stairs.
        player.pos.value = list(self.destination_pos)
        player.current_room_key.value = self.destination_room_key

        # Update player's internal state
        player.update_rect()
        player.check_current_room()
        player.check_visible_room()
