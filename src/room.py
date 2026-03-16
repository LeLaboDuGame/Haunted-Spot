import base64
import json
import os

import pygame
from pygame import Rect, Surface
from pygame.math import Vector2

from src.config import TILESIZE

DOOR_THRESHOLD = 2  # how many tiles from the edge count as a door zone


class Collider:
    def __init__(self, rect: Rect, col_id: int, room_pos: Vector2, tile_x: int, tile_y: int):
        """
        :param rect: The Rectangle that represents this collider
        :param col_id: The id of the collider
        :param room_pos: The position of this collider's room
        :param tile_x: This collider is the xth tile on the x-axis in the room
        :param tile_y: This collider is the yth tile on the y-axis in the room
        """
        self.rect = rect
        self.col_id = col_id
        self.room_pos = room_pos
        self.tile_x = tile_x
        self.tile_y = tile_y

    def get_world_rect(self) -> Rect:
        """
        This function will return the world rect of this collider.
        :return: World rect of this collider
        """
        return self.rect.move(int(self.room_pos.x), int(self.room_pos.y))

    def scale(self, scale_by: float) -> "Collider":
        """
        This will return a new collider that has the exact same attributes as self but scaled by scale_by
        :param scale_by: A float to scale the self collider
        :return: Scaled collider
        """
        scaled_rect = Rect(
            int(self.rect.x * scale_by),
            int(self.rect.y * scale_by),
            int(self.rect.width * scale_by),
            int(self.rect.height * scale_by)
        )
        return Collider(scaled_rect, self.col_id, Vector2(self.room_pos), self.tile_x, self.tile_y)


class DoorCollider(Collider):
    def __init__(self, rect: Rect, col_id: int, room_pos: Vector2, tile_x: int, tile_y: int):
        """
        :param rect: The rect that represents this collider
        :param col_id: The ID of this collider, should be 2 because it's a door collider
        :param room_pos: The position of this collider's room
        :param tile_x: This collider is on the xth column of tiles in its room
        :param tile_y: This collider is on the yth row of tiles in its room
        """
        super().__init__(rect, col_id, room_pos, tile_x, tile_y)
        self.room_a: tuple[int, int] | None = None  # One of the two rooms
        self.room_b: tuple[int, int] | None = None  # One of the two rooms
        # We get rooms by int tuples because if we just
        # get the Room class itself it will be circular (maybe causing errors)
        # room_a.doorCollider.room_a.doorCollider.room_a for example

    def link(self, room_a: tuple[int, int], room_b: tuple[int, int]):
        """
        This function will link two rooms to a DoorCollider
        :param room_a: An int tuple representing the first room to link
        :param room_b: An int tuple representing the second room to link
        """
        self.room_a = room_a
        self.room_b = room_b

    def get_neighbor_room_key(self, current_room: tuple[int, int]) -> tuple[int, int] | None:
        """
        This function will return the room that doesn't match the given room in parameters of a door collider
        :param current_room: The room we don't want to get
        :return: The int tuple that represents the other room | None if none was found
        """
        if self.room_a == current_room:
            return self.room_b
        if self.room_b == current_room:
            return self.room_a
        return None

    def scale(self, scale_by: float) -> "DoorCollider":
        """
        This is the exact same function as Collider.scale but for a DoorCollider
        :param scale_by: The scalar to scale the collider by
        :return: Scaled DoorCollider
        """
        scaled_rect = Rect(
            int(self.rect.x * scale_by),
            int(self.rect.y * scale_by),
            int(self.rect.width * scale_by),
            int(self.rect.height * scale_by)
        )
        new_door = DoorCollider(scaled_rect, self.col_id, Vector2(self.room_pos), self.tile_x, self.tile_y)
        new_door.room_a = self.room_a
        new_door.room_b = self.room_b
        return new_door


# ========= ROOM =========
class Room:
    """
    Represents a single room in the world.
    A room contains an image and a set of colliders generated from a grid.
    The room can be scaled and positioned in world coordinates.
    """

    def __init__(
            self,
            x: int,
            y: int,
            surface: Surface,
            colliders: list[Collider],
            scale_by: float = 1.0,
            grid_width: int = 0,
            grid_height: int = 0
    ):
        """
        Room constructor.

        :param x: Room X coordinate in the room grid
        :param y: Room Y coordinate in the room grid
        :param surface: Base (unscaled) room image surface
        :param colliders: List of base colliders generated from the .fdy grid
        :param scale_by: Scale factor applied to the room (zoom in / out)
        :param grid_width: The width of the grid counted by tile (just to store it)
        :param grid_height: The height of the grid counted by tile (just to store it)
        """

        # Room grid position (not pixel position)
        self.x = x
        self.y = y

        # Room grid size (not pixel size)
        self.grid_width = grid_width
        self.grid_height = grid_height

        # Base (unscaled) data
        self.base_surface = surface
        self.base_colliders = colliders

        # Runtime attributes
        self.scale_by = scale_by
        self.position = Vector2(0, 0)


        self.scaled_surface: Surface = None
        self.scaled_colliders: list[Collider] = []

        # Apply initial scale
        self._apply_scale()

    def _apply_scale(self):
        """
        Scale the room image and colliders together.
        This guarantees perfect alignment between visuals and collisions.
        """

        self.scaled_surface = pygame.transform.scale_by(
            self.base_surface, self.scale_by
        )

        # Scale colliders
        self.scaled_colliders = []
        for collider in self.base_colliders:
            self.scaled_colliders.append(
                collider.scale(self.scale_by)
            )



    def set_position(self, x: int, y: int):
        """
        Set the world position of the room.

        :param x: X position in world coordinates (pixels)
        :param y: Y position in world coordinates (pixels)
        """

        self.position.x = x
        self.position.y = y

        for collider in self.scaled_colliders:
            collider.room_pos = Vector2(x, y)

    # ========= CLIENT =========

    def draw(self, screen: Surface):
        """
        Draw the room on the screen.
        Client-side only.

        :param screen: The pygame surface where the room will be rendered
        """

        screen.blit(self.scaled_surface, self.position)

    # ========= SERVER =========

    def get_colliders_rect(self, id=-1) -> list[Rect]:
        """
        Get the room's colliders' rect in world coordinates.
        Server-side only, used for collision checks.
        :param id: The ID of the collider to get. If -1, returns all colliders.
        :return: An array filled with Colliders' world rects
        """

        col = []
        for collider in self.scaled_colliders:
            if id == -1:
                col.append(collider.get_world_rect())
            elif collider.col_id == id:
                col.append(collider.get_world_rect())

        return col

    def get_colliders(self, id=-1) -> list[Collider]:
        """
        Get the room's wall colliders.
        Server-side only, used for collision checks.
        :param id: The ID of the collider to get. If -1, returns all colliders.
        :return: An array filled with Colliders
        """

        if id == -1:
            return self.scaled_colliders

        col = []
        for collider in self.scaled_colliders:
            if collider.col_id == id:
                col.append(collider)
        return col


# ========= ROOM MANAGER =========

class RoomManager:
    """
    Manages all rooms in the game.
    Handles room loading, placement, player-room association,
    and server/client responsibilities.
    """

    def __init__(self):
        """
        RoomManager constructor.
        Initializes room storage and player-room mapping.
        """

        self.rooms: dict[tuple[int, int], Room] = {}
        self.player_rooms: dict[str, tuple[int, int]] = {}

    # ========= LOADING =========

    @staticmethod
    def load_room_from_fdy(
            room_x: int,
            room_y: int,
            file_name: str,
            scale: float = 1.0
    ) -> Room:
        """
        Load a room from a .fdy file.

        :param room_x: Room X coordinate in the room grid
        :param room_y: Room Y coordinate in the room grid
        :param file_name: Name of the .fdy file to load
        :param scale: Scale factor applied to the room
        :return: A fully initialized Room object
        """

        path = f"assets/rooms/{file_name}"

        with open(path, "r") as f:
            content = json.load(f)

        grid = content["grid"]
        image_data = base64.b64decode(content["image"])

        # Load room image
        width = len(grid[0]) * TILESIZE
        height = len(grid) * TILESIZE
        image_surface = pygame.image.frombytes(image_data, (width, height), "RGBA")

        # Generate colliders from grid
        colliders: list[Collider] = []
        for y, row in enumerate(grid):
            for x, value in enumerate(row):
                if value == 1:
                    colliders.append(
                        Collider(
                            Rect(
                                x * TILESIZE,
                                y * TILESIZE,
                                TILESIZE,
                                TILESIZE
                            ),
                            1,
                            Vector2(0, 0),
                            x,
                            y
                        )
                    )
                elif value == 2:
                    colliders.append(
                        DoorCollider(
                            Rect(
                                x * TILESIZE,
                                y * TILESIZE,
                                TILESIZE,
                                TILESIZE
                            ),
                            2,
                            Vector2(0, 0),
                            x,
                            y
                        )
                    )
                # TODO: add the col_id == 3 to be able to set a spawn point for the room.

        return Room(
            x=room_x,
            y=room_y,
            surface=image_surface,
            colliders=colliders,
            scale_by=scale,
            grid_width=len(grid[0]),
            grid_height=len(grid)
        )

    def add_room(self, room: Room):
        """
        Add a room to the manager.

        :param room: Room instance to add
        """

        self.rooms[(room.x, room.y)] = room

    def _link_door_colliders(self):
        """
        Link door colliders between adjacent rooms.
        Should be called after all rooms are added and placed.
        """

        for (rx, ry), room in self.rooms.items():
            doors: list[DoorCollider] = room.get_colliders(2)
            for door in doors:
                neighbor_key = None

                if door.tile_x <= DOOR_THRESHOLD:
                    neighbor_key = (rx - 1, ry)
                elif door.tile_x >= room.grid_width - 1 - DOOR_THRESHOLD:
                    neighbor_key = (rx + 1, ry)
                elif door.tile_y <= DOOR_THRESHOLD:
                    neighbor_key = (rx, ry - 1)
                elif door.tile_y >= room.grid_height - 1 - DOOR_THRESHOLD:
                    neighbor_key = (rx, ry + 1)

                if neighbor_key and neighbor_key in self.rooms:
                    door.link((rx, ry), neighbor_key)

    def place_rooms_grid(self):
        """
        Automatically place all rooms next to each other
        based on their grid coordinates.
        """

        for room in self.rooms.values():
            room_width = room.scaled_surface.get_width()
            room_height = room.scaled_surface.get_height()

            room.set_position(
                room.x * room_width,
                room.y * room_height
            )

    def build(self):
        """
        Builds the room.
        You need to add as many rooms as you want, then you call this function to build the map using all the added rooms.
        """
        self.place_rooms_grid()
        self._link_door_colliders()

    def set_player_room(self, player_id: str, room_x: int, room_y: int):
        """
        Assign a player to a room.
        Server-side only.

        :param player_id: Unique identifier of the player
        :param room_x: Room X coordinate
        :param room_y: Room Y coordinate
        """

        self.player_rooms[player_id] = (room_x, room_y)

    def get_player_room(self, player_id: str) -> Room | None:
        """
        Get the room in which a player currently is.
        Server & client safe.

        :param player_id: Unique identifier of the player
        :return: Room instance or None if not found
        """

        key = self.player_rooms.get(player_id)
        if key is None:
            return None
        return self.rooms.get(key)

    def get_player_colliders(self, player_id: str) -> list[Rect]:
        """
        Get the colliders of the room a player is currently in.
        Server-side only.

        :param player_id: Unique identifier of the player
        :return: List of world-space colliders
        """

        current_room_key = self.player_rooms.get(player_id)
        room = self.rooms.get(current_room_key)
        if room is None:
            return []

        colliders = room.get_wall_colliders()

        for door in room.get_door_colliders():
            neighbor_key = door.get_neighbor_room_key(current_room_key)
            if neighbor_key and neighbor_key in self.rooms:
                colliders += self.rooms[neighbor_key].get_wall_colliders()

        return colliders

    def get_character_colliders(self, uid: str) -> list[Rect]:
        """
        Return colliders for characters (Player and Vampire only).
        Avoids circular imports by checking class names.
        """

        from pyreverb.reverb import ReverbManager

        colliders = []

        for obj in ReverbManager.REVERB_OBJECTS.values():

            if obj.uid == uid:
                continue

            if obj.__class__.__name__ in ("Player", "Vampire"): # checks if any player or vampire
                if hasattr(obj, "rect"): # if there is a hitbox
                    colliders.append(obj.rect)

        return colliders

    # ========= CLIENT =========

    def draw_player_room(self, screen: Surface, player_id: str):
        """
        Draw the room of a specific player.
        Client-side only.

        :param screen: Pygame surface to render the room on
        :param player_id: Unique identifier of the player
        """

        room = self.get_player_room(player_id)
        if room:
            room.draw(screen)


ROOM_MANAGER: RoomManager = RoomManager()
print("Loading rooms...")
rooms_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../assets/rooms/")
for file_name in os.listdir(rooms_dir):
    if file_name.endswith(".fdy"):
        name = file_name.replace(".fdy", "")
        rx, ry = map(int, name.split("_"))
        ROOM_MANAGER.add_room(RoomManager.load_room_from_fdy(rx, ry, file_name, scale=3.0))
ROOM_MANAGER.build()
