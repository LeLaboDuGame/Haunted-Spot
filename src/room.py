import base64
import json
import os
import random

import pygame
from pygame import Rect, Surface
from pygame.math import Vector2
from pyreverb.reverb import ReverbManager

from src.config import TILE_SIZES




DOOR_THRESHOLD = 2  # how many tiles from the edge count as a door zone

BUILDER_MAP = None

def _get_builder_map() -> dict:
    global BUILDER_MAP
    # Sorry Adrien, there is a circular import if I don't do it like that
    from src.items.heal_item import build_heal_item
    from src.items.debug_item import build_debug_item
    from src.items.saltcellar_item import build_saltcellar_item
    from src.items.garlic_necklace_item import build_garlic_necklace_item
    from src.items.statics.hide_item import build_hide_item
    from src.items.statics.non_interactable_item import build_non_interactable_item
    if BUILDER_MAP is None:
        BUILDER_MAP = {
            "build_heal_item": build_heal_item,
            "build_debug_item": build_debug_item,
            "build_saltcellar_item": build_saltcellar_item,
            "build_garlic_necklace_item": build_garlic_necklace_item,
            "build_hide_item": build_hide_item,
            "build_non_interactable_item": build_non_interactable_item,
            # Add new builders here as you create them
        }
    return BUILDER_MAP


def load_objects_from_json(objects_file: str = "assets/rooms/objects.json"):
    """
    Spawn ROItems defined in a JSON file into the world.
    Must be called server-side, after load_room_manager() and after ReverbManager is ready.
    """

    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../", objects_file)

    if not os.path.exists(path):
        print(f"[load_objects_from_json] No objects file found at {path}, skipping.")
        return

    with open(path, "r") as f:
        content = json.load(f)

    builder_map = _get_builder_map()

    for room_entry in content["rooms"]:
        room_key = (room_entry["room_x"], room_entry["room_y"])
        room = ROOM_MANAGER.rooms.get(room_key)

        if room is None:
            print(f"[load_objects_from_json] Room {room_key} not found, skipping.")
            continue

        for obj in room_entry["objects"]:
            builder_name = obj.get("builder")
            if builder_name not in builder_map:
                print(f"[load_objects_from_json] Unknown builder '{builder_name}', skipping.")
                continue

            world_x = int(room.position.x) + obj["tile_x"] * TILE_SIZES
            world_y = int(room.position.y) + obj["tile_y"] * TILE_SIZES

            item = builder_map[builder_name](
                pos_x=world_x,
                pos_y=world_y,
                room_key=room_key,
                **{k: v for k, v in obj.items() if k not in ("builder", "tile_x", "tile_y")}
            )
            ReverbManager.add_new_reverb_object(item)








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

        :param x: Room x position in the room grid
        :param y: Room Y position in the room grid
        :param surface: Base (unscaled) room image surface
        :param colliders: List of base colliders generated from the .fdy grid
        :param scale_by: Scale factor applied to the room (zoom in / out)
        :param grid_width: The width of the grid counted by tile (just to store it)
        :param grid_height: The height of the grid counted by tile (just to store it)
        """

        # Room grid size (not pixel size)
        self.grid_width = grid_width
        self.grid_height = grid_height

        # Base (unscaled) data
        self.base_surface = surface
        self.base_colliders = colliders
        self.room_rect: Rect = None

        # Runtime attributes
        self.scale_by = scale_by
        self.position = Vector2(x, y)
        self.scaled_surface: Surface = None
        self.scaled_colliders: list[Collider] = []

        # Apply initial scale
        self._apply_scale()

    def _apply_scale(self):
        """
        Scale the room image and colliders together.
        This guarantees perfect alignment between visuals and collisions.
        """
        if self.base_surface:  # Check if the base_surface is not None before scaling
            self.scaled_surface = pygame.transform.scale_by(
                self.base_surface, self.scale_by
            ).convert_alpha()

        # Scale colliders
        self.scaled_colliders = []
        for collider in self.base_colliders:
            self.scaled_colliders.append(
                collider.scale(self.scale_by)
            )

        self.room_rect = Rect(*self.position, self.grid_width * TILE_SIZES, self.grid_height * TILE_SIZES)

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
        if self.scaled_surface is None:
            return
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
    def load_room_from_fdy(pos_in_tiles: tuple[int, int] | Vector2,
                           fdy_file: str,
                           scale: float = 1.0, only_rect: bool = False
                           ) -> Room:
        """
        Load a room from a .fdy file.
        :param pos_in_tiles: The position of the room in terms of tile in the world (x, y)
        :param fdy_file: Name of the .fdy file to load
        :param scale: a Scale factor applied to the room
        :param only_rect: If True, only the room's rect will be loaded, not images
        :return: A fully initialized Room object
        """

        path = f"assets/rooms/{fdy_file}"

        with open(path, "r") as f:
            content = json.load(f)

        grid = content["grid"]
        image_data = None
        if not only_rect:
            image_data = base64.b64decode(content["image"])

        # Load room image
        width = len(grid[0]) * TILE_SIZES
        height = len(grid) * TILE_SIZES
        image_surface: pygame.Surface = None
        if not only_rect:
            image_surface = pygame.image.frombytes(image_data, (width, height), "RGBA").convert_alpha()

        # Generate colliders from grid
        colliders: list[Collider] = []
        for y, row in enumerate(grid):
            for x, value in enumerate(row):
                if value == 1:
                    colliders.append(
                        Collider(
                            Rect(
                                x * TILE_SIZES,
                                y * TILE_SIZES,
                                TILE_SIZES,
                                TILE_SIZES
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
                                x * TILE_SIZES,
                                y * TILE_SIZES,
                                TILE_SIZES,
                                TILE_SIZES
                            ),
                            2,
                            Vector2(0, 0),
                            x,
                            y
                        )
                    )
                # TODO: add the col_id == 3 to be able to set a spawn point for the room.

        return Room(
            x=pos_in_tiles.x * TILE_SIZES,
            y=pos_in_tiles.y * TILE_SIZES,
            surface=image_surface,
            colliders=colliders,
            scale_by=scale,
            grid_width=len(grid[0]),
            grid_height=len(grid)
        )

    def add_room(self, actual_room: Room, room_x: int, room_y: int):
        """
        Add a room to the manager.
        :param room_x: Room X coordinate in terms of room position. Exemple: for a room in (0, 0), and (1, 0) is the room at his right
        :param room_y: Room Y coordinate in terms of room position. Exemple: for a room in (0, 0), and (0, 1) is the room at his bottom
        :param actual_room: Room instance to add
        """

        self.rooms[(room_x, room_y)] = actual_room

    def _link_door_colliders(self):
        """
        Link door colliders between adjacent rooms.
        Should be called after all rooms are added and placed.
        """

        for (rx, ry), room in self.rooms.items():
            doors: list[DoorCollider] = room.get_colliders(2)
            for door in doors:
                neighbor_key = None

                dist_left = door.tile_x
                dist_right = room.grid_width - 1 - door.tile_x
                dist_top = door.tile_y
                dist_bottom = room.grid_height - 1 - door.tile_y

                min_dist = min(dist_left, dist_right, dist_top, dist_bottom)

                if min_dist > DOOR_THRESHOLD:
                    continue

                if min_dist == dist_top:
                    neighbor_key = (rx, ry - 1)
                elif min_dist == dist_bottom:
                    neighbor_key = (rx, ry + 1)
                elif min_dist == dist_left:
                    neighbor_key = (rx - 1, ry)
                elif min_dist == dist_right:
                    neighbor_key = (rx + 1, ry)

                if neighbor_key and neighbor_key in self.rooms:
                    door.link((rx, ry), neighbor_key)

    def place_rooms_grid(self):
        """
        Automatically place all rooms next to each other
        based on their grid coordinates.
        """
        for room_key, room in self.rooms.items():
            room.set_position(*room.position)

    def build(self):
        """
        Builds the room.
        You need to add as many rooms as you want, then you call this function to build the map using all the added rooms.
        """
        self.place_rooms_grid()
        self._link_door_colliders()

    def get_random_room(self) -> tuple[tuple[int, int], Room]:
        """
        Get a random room.
        :return: A tuple of (room_key, room)
        """
        key = random.choice(list(self.rooms.keys()))
        return key, self.rooms[key]

    def get_random_pos_in_room(
            self,
            room_key: tuple[int, int],
            avoid_colliders: bool = True,
            fit_size: tuple[int, int] | None = None
    ) -> Vector2 | None:
        """
        Get a random world position inside a room.
        :param room_key: The key of the room to get a position in
        :param avoid_colliders: If True, the position will be on a non-collider field
        :param fit_size: If provided as (width, height), the position will fit a rectangle of that size without
                            overlapping any collider. Implies avoid_colliders.
        :return: A world position Vector2, or None if no valid position was found after many attempts
        """
        room = self.rooms.get(room_key)
        if room is None:
            return None

        check_colliders = avoid_colliders or fit_size is not None
        w, h = fit_size if fit_size else (TILE_SIZES, TILE_SIZES)

        room_x = int(room.position.x)
        room_y = int(room.position.y)
        room_w = room.grid_width * TILE_SIZES
        room_h = room.grid_height * TILE_SIZES

        max_attempts = 200 # You can adapt this if it's not good, it's the time we try to get a random position
        for _ in range(max_attempts):
            x = random.randint(room_x, room_x + room_w - w)
            y = random.randint(room_y, room_y + room_h - h)

            if check_colliders:
                candidate_rect = Rect(x, y, w, h)
                wall_colliders = room.get_colliders_rect(1)
                if any(candidate_rect.colliderect(c) for c in wall_colliders):
                    continue

            return Vector2(x, y)

        return None  # Could not find a valid position after max_attempts times


ROOM_MANAGER: RoomManager = RoomManager()


def load_room_manager(only_rect: bool = False):
    global ROOM_MANAGER

    print("Loading rooms...")
    rooms_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../assets/rooms/")
    for file_name in os.listdir(rooms_dir):
        if file_name.endswith(".fdy"):
            name = file_name.replace(".fdy", "")
            rx, ry, offset_x, offset_y = map(int, name.split("_"))

            room = RoomManager.load_room_from_fdy(Vector2(offset_x, offset_y), file_name, scale=1.0, only_rect=only_rect)
            ROOM_MANAGER.add_room(room, rx, ry)
    ROOM_MANAGER.build()

