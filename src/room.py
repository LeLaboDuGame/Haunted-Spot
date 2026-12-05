import base64
import json
import os
import random

import pygame
from pygame import Rect, Surface
from pygame.math import Vector2
from pyreverb.reverb import ReverbManager, ReverbSide
from src.config import TILE_SIZES

DOOR_THRESHOLD = 2  # how many tiles from the edge count as a door zone

# ========= FLOORS =========
# Rooms are named "rx_ry_offsetX_offsetY.fdy". Second-floor rooms use room keys with ry <= -10
# (see assets/rooms/size notes). Their offsets were authored in the same coordinate space as floor 1, so
# both floors used to sit on top of each other in world coordinates. That broke everything rect-based:
# room detection put players on the wrong floor, the vampire could bite through floors, ghosts could see
# and touch players on the other floor.
SECOND_FLOOR_MAX_RY = -10

# Each floor is shifted by this many tiles when loaded, so floors can never overlap or collide in the world.
# Players only ever see the rooms they are in (and the ones through a door), so the gap is never visible.
# 1000 tiles = 64 000 px: far beyond any vision/attack radius, and still small enough for pygame Rects.
FLOOR_WORLD_OFFSET_TILES = {
    1: (0, 0),
    2: (0, 1000),
}


def get_floor(room_key: tuple[int, int]) -> int:
    """
    Return the floor (1 or 2) a room key belongs to.
    :param room_key: (rx, ry) room key
    """
    return 2 if room_key[1] <= SECOND_FLOOR_MAX_RY else 1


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
            grid_height: int = 0,
            labels: list[str] = [],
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
        # Load labels
        self.labels = labels
        # filter out stairs labels if we don't want them drawn as static items
        self.labels_to_draw = [label for label in labels if not label["name"].startswith("stairs:")]
        if ReverbManager.REVERB_SIDE == ReverbSide.CLIENT:
            self.load_labels(surface)

        self.base_colliders = colliders
        self.room_rect: Rect = None


        # Runtime attributes
        self.scale_by = scale_by
        self.position = Vector2(x, y)
        self.scaled_surface: Surface = None
        self.scaled_colliders: list[Collider] = []

        # Apply initial scale
        self._apply_scale()

    def load_labels(self, surface: pygame.Surface):
        """
        Load labels images
        """

        # STATIC ITEM PATH
        STATIC_ITEM_PATH = "assets/textures/items/static/"

        for label in self.labels_to_draw:
            if "|" not in label["name"]:
                # Load the image
                image = pygame.image.load(STATIC_ITEM_PATH + label["name"]).convert_alpha()
                image = pygame.transform.scale_by(image, 2)

                # Draw image on surface
                surface.blit(image, (label["x"], label["y"]))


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
                elif value == 3:
                    colliders.append(
                        Collider(
                            Rect(
                                x * TILE_SIZES,
                                y * TILE_SIZES,
                                TILE_SIZES,
                                TILE_SIZES
                            ),
                            3,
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
            grid_height=len(grid),
            labels=content["labels"]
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

        # The neighbour behind a door is found by POSITION, not by room-key arithmetic.
        # The old code assumed "top door -> (rx, ry - 1)", but the room offsets put ry + 1 ABOVE (e.g. (0, 1) sits
        # at y = -12 tiles), so every vertical door was linked the wrong way. Floor-2 keys also don't follow a
        # neighbour grid at all (e.g. (-1, -11)'s right door leads to (0, -12)). 26 of 44 door groups were wrong.
        # Players still got through because check_current_room() falls back to scanning every room, but they
        # could not see the next room through the door, and on overlapping floors they landed on the wrong floor.
        for room_key, room in self.rooms.items():
            doors: list[DoorCollider] = room.get_colliders(2)
            for door in doors:
                dist_left = door.tile_x
                dist_right = room.grid_width - 1 - door.tile_x
                dist_top = door.tile_y
                dist_bottom = room.grid_height - 1 - door.tile_y

                min_dist = min(dist_left, dist_right, dist_top, dist_bottom)

                if min_dist > DOOR_THRESHOLD:
                    continue

                # Probe a point just OUTSIDE the room edge the door faces, in line with the door tile
                # (world pixels). The room containing that point is the one behind the door.
                door_center = Vector2(door.get_world_rect().center)
                half_tile = TILE_SIZES // 2
                if min_dist == dist_top:
                    probe = (door_center.x, room.room_rect.top - half_tile)
                elif min_dist == dist_bottom:
                    probe = (door_center.x, room.room_rect.bottom + half_tile)
                elif min_dist == dist_left:
                    probe = (room.room_rect.left - half_tile, door_center.y)
                else:
                    probe = (room.room_rect.right + half_tile, door_center.y)

                neighbor_key = self._find_room_at(probe, exclude=room_key, floor=get_floor(room_key))
                if neighbor_key is not None:
                    door.link(room_key, neighbor_key)

    def _find_room_at(self, world_pos: tuple[float, float], exclude: tuple[int, int] | None = None,
                      floor: int | None = None) -> tuple[int, int] | None:
        """
        Return the key of the room containing a world position, or None.
        :param world_pos: (x, y) in world pixels
        :param exclude: A room key to ignore (e.g. the room the door belongs to)
        :param floor: If given, only rooms on this floor are considered (doors never lead to another floor)
        """
        for key, room in self.rooms.items():
            if key == exclude:
                continue
            if floor is not None and get_floor(key) != floor:
                continue
            if room.room_rect.collidepoint(world_pos):
                return key
        return None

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
    rooms_dir = os.path.join("./assets/rooms/")
    for file_name in os.listdir(rooms_dir):
        if file_name.endswith(".fdy"):
            name = file_name.replace(".fdy", "")
            rx, ry, offset_x, offset_y = map(int, name.split("_"))

            # Shift each floor into its own area of the world (see FLOOR_WORLD_OFFSET_TILES). The .fdy files and
            # the Foundry editor keep the authored offsets; only the in-game world position changes.
            floor_dx, floor_dy = FLOOR_WORLD_OFFSET_TILES[get_floor((rx, ry))]
            offset_x += floor_dx
            offset_y += floor_dy

            room = RoomManager.load_room_from_fdy(Vector2(offset_x, offset_y), file_name, scale=1.0, only_rect=only_rect)
            ROOM_MANAGER.add_room(room, rx, ry)
    ROOM_MANAGER.build()
