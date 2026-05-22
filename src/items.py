from __future__ import annotations

import pygame
from pygame import Rect, Surface, Vector2
from pyreverb.reverb import ReverbObject, ReverbManager, SyncVar

from src.config import TILE_SIZES
from src.entities.vampire import Vampire
from src.entities.human import Human

from src.settings import SETTINGS

# ItemFunctionality - pure logic, no networking

class ItemFunctionality:
    """
    Base class for item logic.
    Override on_pickup / on_use for pickable items.
    Override on_interact for static interactables.
    """

    def __init__(self, item_name: str = "item"):
        self.item_name = item_name

    def on_pickup(self, player) -> None:
        print(f"[ItemFunctionality] picked up '{self.item_name}'")

    def on_use(self, player) -> None:
        print(f"[ItemFunctionality] used '{self.item_name}' - override on_use to add logic!")

    def on_interact(self, player, coffin_ro: "ROItem") -> None:
        print(f"[ItemFunctionality] interacted with '{self.item_name}' - override on_interact to add logic!")


# Random items placeholders

class HealItem(ItemFunctionality):
    """Restores player HP when used. (Placeholder - no HP system yet.)"""

    def __init__(self, heal_amount: int = 1):
        super().__init__(item_name="heal_potion")
        self.heal_amount = heal_amount

    def on_use(self, player) -> None:
        print(f"[HealItem] healed for {self.heal_amount} HP!")


class TrapItem(ItemFunctionality):
    """Places a trap RO at the player position when used. (Placeholder.)"""

    def __init__(self):
        super().__init__(item_name="trap")

    def on_use(self, player) -> None:
        print(f"[TrapItem] placed a trap!")


# CoffinItem

class CoffinItem(ItemFunctionality):
    """
    A coffin with two independent slots: one for a human, one for a vampire.

    Slot rules:
      - A human can enter if the human slot is empty.
      - A vampire can enter if the vampire slot is empty.
      - Each exits by interacting again while inside.

    Immunity rule:
      - A human inside the coffin is immune ONLY if the vampire is NOT
        also inside. If both are inside, the vampire can attack normally.
      - Outside the coffin, normal attack rules apply.
    """

    def __init__(self):
        super().__init__(item_name="coffin")
        self.human_uid: str | None = None    # uid of the human inside
        self.vampire_uid: str | None = None  # uid of the vampire inside

    def on_pickup(self, player) -> None:
        pass

    def on_use(self, player) -> None:
        pass

    # Main dispatcher

    def on_interact(self, player, coffin_ro: "ROItem") -> None:


        # Already inside → exit
        if self.human_uid == player.uid or self.vampire_uid == player.uid:
            self._exit(player, coffin_ro)
            return

        # Enter the correct slot
        if isinstance(player, Vampire) and self.vampire_uid is None:
            self._enter(player, coffin_ro, slot="vampire")
        elif isinstance(player, Human) and self.human_uid is None:
            if player.is_phantom:
                return  # phantoms can't hide
            self._enter(player, coffin_ro, slot="human")
        # else: slot already occupied, do nothing

    # Enter / Exit

    def _enter(self, player, coffin_ro: "ROItem", slot: str) -> None:
        if slot == "human":
            self.human_uid = player.uid
        else:
            self.vampire_uid = player.uid

        coffin_ro.is_occupied.value = (
            self.human_uid is not None or self.vampire_uid is not None
        )

        player.pos.value = (coffin_ro.pos_x, coffin_ro.pos_y)
        player.update_rect()
        player.is_hidden.value = True

        print(f"[CoffinItem] {player.player_character} entered "
              f"the coffin ({slot} slot).")

    def _exit(self, player, coffin_ro: "ROItem") -> None:
        if self.human_uid == player.uid:
            self.human_uid = None
        elif self.vampire_uid == player.uid:
            self.vampire_uid = None

        coffin_ro.is_occupied.value = (
            self.human_uid is not None or self.vampire_uid is not None
        )

        offset_x, offset_y = self._get_exit_offset()
        player.pos.value = (coffin_ro.pos_x + offset_x,
                            coffin_ro.pos_y + offset_y)
        player.update_rect()
        player.is_hidden.value = False

        print(f"[CoffinItem] {player.player_character} exited the coffin.")

    # Immunity check - called by human.take_damage

    def is_human_immune(self) -> bool:
        """
        Human is immune if inside the coffin AND the vampire is NOT also inside.
        """
        return self.human_uid is not None and self.vampire_uid is None


    @staticmethod
    def _get_exit_offset() -> tuple[int, int]:
        try:
            keys = pygame.key.get_pressed()
            if keys[pygame.key.key_code(SETTINGS.key_binds["left"])]:
                return -TILE_SIZES, 0
            if keys[pygame.key.key_code(SETTINGS.key_binds["right"])]:
                return TILE_SIZES, 0
            if keys[pygame.key.key_code(SETTINGS.key_binds["up"])]:
                return 0, -TILE_SIZES
            if keys[pygame.key.key_code(SETTINGS.key_binds["down"])]:
                return 0, TILE_SIZES
        except Exception:
            pass
        return 0, TILE_SIZES

# ItemManager singleton

class ItemManager:
    """
    Tracks every live ROItem in the world, keyed by room.
    ROItem self-registers on __init__ and self-unregisters before destruction.
    """

    def __init__(self):
        self._items: dict[tuple[int, int], list[ROItem]] = {}

    # Registration

    def _register(self, item: ROItem) -> None:
        key = item.room_key
        if key not in self._items:
            self._items[key] = []
        self._items[key].append(item)

    def _unregister(self, item: ROItem) -> None:
        key = item.room_key
        if key in self._items and item in self._items[key]:
            self._items[key].remove(item)

    # Server-side

    def get_items_in_room(self, room_key: tuple[int, int]) -> list[ROItem]:
        return list(self._items.get(room_key, []))

    def get_nearby_item(self,
                        player_rect: Rect,
                        room_key: tuple[int, int]) -> ROItem | None:
        """
        Return the closest live ROItem within its own interaction_radius,
        or None. Each item uses its own radius.
        """
        player_center = Vector2(player_rect.centerx, player_rect.centery)
        best: ROItem | None = None
        best_dist = float("inf")

        for item in self.get_items_in_room(room_key):
            if not item.is_alive:
                continue
            item_center = Vector2(item.rect.centerx, item.rect.centery)
            dist = player_center.distance_to(item_center)
            if dist <= item.interaction_radius and dist < best_dist:
                best_dist = dist
                best = item

        return best


    # Rendering (client-side)

    def draw_room_items(self,
                        room_key: tuple[int, int],
                        screen: Surface,
                        camera) -> None:
        for item in self.get_items_in_room(room_key):
            if item.is_alive and item.image is not None:
                camera.draw(screen, item.image, item.rect.x, item.rect.y)


# Singleton
ITEM_MANAGER: ItemManager = ItemManager()


# ROItem

@ReverbManager.reverb_object_attribute
class ROItem(ReverbObject):
    """
    A static ReverbObject representing either:
      - a pickable item on the ground  (pickable=True), or
      - a static interactable object   (pickable=False, ex. a coffin).

    SyncVars:
      is_on_ground  - True while the item exists on the ground (always True
                      for pickable items until destroyed).
      is_occupied   - Only meaningful for non-pickable items like the coffin.
                      True when a player is inside. Clients can use this to
                      change the sprite or add a visual indicator.

    Server-side instantiation example (coffin)::

        coffin = ROItem(
            image_path="assets/textures/items/coffin.png",
            pos_x=320, pos_y=192,
            room_key=(0, 0),
            pickable=False,
            functionality=CoffinItem(),
            belonging_membership=0,
        )
        ReverbManager.add_new_reverb_object(coffin)
    """

    def __init__(
            self,
            image_path: str,
            pos_x: int,
            pos_y: int,
            room_key: tuple[int, int],
            pickable: bool = True,
            functionality: ItemFunctionality | None = None,
            interaction_radius: int = TILE_SIZES,
            has_collider: bool = False,
            belonging_membership: int = 0,
    ):
        self.image_path = image_path
        self.pos_x = pos_x
        self.pos_y = pos_y
        self.room_key = tuple(room_key)
        self.pickable = pickable
        self.functionality: ItemFunctionality | None = functionality
        self.interaction_radius = interaction_radius
        self.has_collider = has_collider

        self.image: Surface | None = None
        self.rect = Rect(pos_x, pos_y, TILE_SIZES, TILE_SIZES)

        ITEM_MANAGER._register(self)

        # SyncVars
        self.is_on_ground = SyncVar(True)
        self.is_occupied = SyncVar(False)

        super().__init__(
            init_args=[image_path, pos_x, pos_y, list(room_key),
                       pickable, None, interaction_radius, has_collider],
            sync_vars={
                "is_on_ground": self.is_on_ground,
                "is_occupied": self.is_occupied,
            },
            belonging_membership=belonging_membership,
        )

    # PyReverb

    def on_init_from_client(self) -> None:
        self._load_image()

    def _load_image(self) -> None:
        try:
            self.image = pygame.image.load(self.image_path).convert_alpha()
        except Exception as e:
            print(f"[ROItem] Could not load image '{self.image_path}': {e}")
            self.image = pygame.Surface((TILE_SIZES, TILE_SIZES), pygame.SRCALPHA)
            self.image.fill((255, 165, 0, 200))

        self.rect = self.image.get_rect()
        self.rect.x = self.pos_x
        self.rect.y = self.pos_y

    # Server-side interaction 

    def on_interacted(self, player) -> None:
        """
        Called by player.server_interaction when this is the nearest item.

        - pickable=True  : pick up, hand functionality to player, destroy RO.
        - pickable=False : delegate to functionality.on_interact.
        """
        if not self.is_alive:
            return

        if self.pickable:
            self._do_pickup(player)
        else:
            self.on_interact(player)

    def _do_pickup(self, player) -> None:
        if self.functionality is not None:
            self.functionality.on_pickup(player)
        player.held_item = self.functionality
        ITEM_MANAGER._unregister(self)
        ReverbManager.remove_reverb_object(self.uid)

    def on_interact(self, player) -> None:
        """
        Delegates to functionality.on_interact, passing self so the
        functionality can read position and mutate SyncVars.
        """
        if self.functionality is not None:
            self.functionality.on_interact(player, self)
        else:
            print(f"[ROItem] no functionality set on non-pickable item "
                  f"at ({self.pos_x}, {self.pos_y}).")
