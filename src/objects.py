import pygame
from pygame import Rect, Surface, Vector2

from src.config import TILESIZE


class Object:
    """
    Represents a static object placed in a room.
    Objects can be purely decorative or interactable.
    They are not ReverbObjects — they are static world elements that don't need network sync.
    """

    def __init__(
            self,
            image_path: str,
            belonging_room_key: tuple[int, int],
            pos_x: int,
            pos_y: int,
            interactable: bool = False,
            interaction_radius: int = TILESIZE * 2,
            object_id: str = None,
    ):
        """
        :param image_path: Path to the sprite image
        :param belonging_room_key: The (rx, ry) room key this object belongs to
        :param pos_x: World X position in pixels
        :param pos_y: World Y position in pixels
        :param interactable: Whether a player can interact with this object
        :param interaction_radius: Distance in pixels within which interaction is possible
        :param object_id: Optional unique string ID to identify this object (e.g. "chest_01")
        """
        self.belonging_room_key = belonging_room_key
        self.interactable = interactable
        self.interaction_radius = interaction_radius
        self.object_id = object_id

        self.image: Surface = pygame.image.load(image_path)#.convert_alpha()
        self.rect: Rect = self.image.get_rect()
        self.rect.x = pos_x
        self.rect.y = pos_y

    def is_in_range(self, player_rect: Rect) -> bool:
        """
        Check whether a player is close enough to interact with this object.
        Uses the center distance between the player and the object.

        :param player_rect: The pygame Rect of the player
        :return: True if the player is within interaction_radius
        """
        player_center = Vector2(player_rect.centerx, player_rect.centery)
        object_center = Vector2(self.rect.centerx, self.rect.centery)
        return player_center.distance_to(object_center) <= self.interaction_radius

    def on_interact(self):
        """
        Called when a player interacts with this object.
        Override this or make it work here depending on a new type variable.
        """
        print(f"Interacting with object... (id={self.object_id!r})")

    def draw(self, screen: Surface, camera):
        """
        Draw this object using the game camera.

        :param screen: The pygame surface to draw on
        :param camera: The Camera instance from game.py
        """
        camera.draw(screen, self.image, self.rect.x, self.rect.y)


class ObjectManager:
    """
    Manages all objects placed in the world.
    Organizes them by room key for efficient lookup.

    Client: draws objects in visible rooms.
    Server: checks interactions when a player presses the interact key.
    """

    def __init__(self):
        # { (rx, ry): [Object, ...] }
        self._objects: dict[tuple[int, int], list[Object]] = {}

    def add_object(self, obj: Object):
        """
        Register an object into the manager under its room key.

        :param obj: The Object instance to add
        """
        key = obj.belonging_room_key
        if key not in self._objects:
            self._objects[key] = []
        self._objects[key].append(obj)

    def get_objects_in_room(self, room_key: tuple[int, int]) -> list[Object]:
        """
        Return all objects that belong to a given room.

        :param room_key: The (rx, ry) key of the room
        :return: List of Object instances in that room
        """
        return self._objects.get(room_key, [])

    def draw_room_objects(self, room_key: tuple[int, int], screen: Surface, camera):
        """
        Draw all objects in a given room.
        Call this from GameRenderer.draw() for each visible room.

        :param room_key: The room to draw objects for
        :param screen: The pygame surface
        :param camera: The Camera instance
        """
        for obj in self.get_objects_in_room(room_key):
            obj.draw(screen, camera)

    def try_interact(self, player_rect: Rect, room_key: tuple[int, int]) -> Object | None:
        """
        Check if any interactable object in the player's current room is close enough
        to interact with. If found, call its on_interact() and return it.
        Server-side only.

        :param player_rect: The player's current rect
        :param room_key: The player's current room key
        :return: The Object that was interacted with, or None
        """
        for obj in self.get_objects_in_room(room_key):
            if obj.interactable and obj.is_in_range(player_rect):
                obj.on_interact()
                return obj
        return None


# Global singleton, same way used by ROOM_MANAGER
OBJECT_MANAGER: ObjectManager = ObjectManager()
