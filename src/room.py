import json
import pygame
from pygame import Rect, Surface
from pygame.math import Vector2

from src.config import TILESIZE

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
        colliders: list[Rect],
        scale: float = 1.0
    ):
        """
        Room constructor.

        :param x: Room X coordinate in the room grid
        :param y: Room Y coordinate in the room grid
        :param surface: Base (unscaled) room image surface
        :param colliders: List of base colliders generated from the .fdy grid
        :param scale: Scale factor applied to the room (zoom in / out)
        """

        # Room grid position (not pixel position)
        self.x = x
        self.y = y

        # Base (unscaled) data
        self.base_surface = surface
        self.base_colliders = colliders

        # Runtime attributes
        self.scale = scale
        self.position = Vector2(0, 0)

        self.scaled_surface: Surface | None = None
        self.scaled_colliders: list[Rect] = []

        # Apply initial scale
        self._apply_scale()

    def _apply_scale(self):
        """
        Scale the room image and colliders together.
        This guarantees perfect alignment between visuals and collisions.
        """

        width = int(self.base_surface.get_width() * self.scale)
        height = int(self.base_surface.get_height() * self.scale)

        # High-quality scaling
        self.scaled_surface = pygame.transform.smoothscale(
            self.base_surface, (width, height)
        )

        # Scale colliders
        self.scaled_colliders = []
        for rect in self.base_colliders:
            self.scaled_colliders.append(
                Rect(
                    int(rect.x * self.scale),
                    int(rect.y * self.scale),
                    int(rect.width * self.scale),
                    int(rect.height * self.scale)
                )
            )

    def set_position(self, x: int, y: int):
        """
        Set the world position of the room.

        :param x: X position in world coordinates (pixels)
        :param y: Y position in world coordinates (pixels)
        """

        self.position.x = x
        self.position.y = y

    # ========= CLIENT =========

    def draw(self, screen: Surface):
        """
        Draw the room on the screen.
        Client-side only.

        :param screen: The pygame surface where the room will be rendered
        """

        screen.blit(self.scaled_surface, self.position)

    # ========= SERVER =========

    def get_world_colliders(self) -> list[Rect]:
        """
        Get the room colliders in world coordinates.
        Server-side only, used for collision checks.

        :return: List of pygame.Rect representing world-space colliders
        """

        world_colliders = []
        for rect in self.scaled_colliders:
            world_colliders.append(
                rect.move(self.position.x, self.position.y)
            )
        return world_colliders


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
        self.player_rooms: dict[int, tuple[int, int]] = {}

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

        path = f"../assets/rooms/{file_name}"

        with open(path, "r") as f:
            content = json.load(f)

        grid = content["grid"]
        image_path = content["image"]

        # Load room image
        surface = pygame.image.load(image_path).convert_alpha()

        # Generate colliders from grid
        colliders: list[Rect] = []
        for y, row in enumerate(grid):
            for x, value in enumerate(row):
                if value != 0:
                    colliders.append(
                        Rect(
                            x * TILESIZE,
                            y * TILESIZE,
                            TILESIZE,
                            TILESIZE
                        )
                    )

        return Room(
            x=room_x,
            y=room_y,
            surface=surface,
            colliders=colliders,
            scale=scale
        )

    def add_room(self, room: Room):
        """
        Add a room to the manager.

        :param room: Room instance to add
        """

        self.rooms[(room.x, room.y)] = room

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

    # ========= SERVER =========

    def set_player_room(self, player_id: int, room_x: int, room_y: int):
        """
        Assign a player to a room.
        Server-side only.

        :param player_id: Unique identifier of the player
        :param room_x: Room X coordinate
        :param room_y: Room Y coordinate
        """

        self.player_rooms[player_id] = (room_x, room_y)

    def get_player_room(self, player_id: int) -> Room | None:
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

    def get_player_colliders(self, player_id: int) -> list[Rect]:
        """
        Get the colliders of the room a player is currently in.
        Server-side only.

        :param player_id: Unique identifier of the player
        :return: List of world-space colliders
        """

        room = self.get_player_room(player_id)
        if room is None:
            return []
        return room.get_world_colliders()

    # ========= CLIENT =========

    def draw_player_room(self, screen: Surface, player_id: int):
        """
        Draw the room of a specific player.
        Client-side only.

        :param screen: Pygame surface to render the room on
        :param player_id: Unique identifier of the player
        """

        room = self.get_player_room(player_id)
        if room:
            room.draw(screen)
