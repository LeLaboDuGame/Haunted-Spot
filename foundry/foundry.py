"""
Foundry is the map creator!
"""
import base64
import json
import os
import random

import numpy as np
import pygame
from pygame import Vector2

from foundry_config import FoundryConfig
from src.ui import UIButton, UIText, UIAnchor

TEXT_FONT: pygame.font.Font = None
TITLE_TEXT_FONT: pygame.font.Font = None
GRID_TEXT_FONT: pygame.font.Font = None
WORKING_DIR = os.path.dirname(os.path.abspath(__file__))
print(f"{WORKING_DIR=}")

LABEL_CIRCLE_RADIUS   = 6          # radius of the white dot drawn on the map
LABEL_FONT_SIZE       = 14         # pt size for the name text above the dot
LABEL_DELETE_DISTANCE = 24         # px (in tile-surface space) to snap-delete
LABEL_TEXT_COLOR      = (255, 255, 255)
LABEL_CIRCLE_COLOR    = (255, 255, 255)
LABEL_PENDING_COLOR   = (180, 220, 255)   # tint while typing


class SideMenu:
    def __init__(self, fdconfig: FoundryConfig, screen: pygame.Surface):
        self.screen = screen
        self.tile_selection_factor = 1 / 4
        self.fdconfig = fdconfig
        self.starting_pos_x = self.screen.get_size()[0] - self.screen.get_size()[0] / 4

        self.image = pygame.Surface((self.screen.get_size()[0] / 4, self.screen.get_size()[1]))
        rect_pos = (self.starting_pos_x, 0)
        self.rect = self.image.get_rect(**{"topleft": rect_pos})

        # TEXT
        self.btn_groups = pygame.sprite.Group()
        tools_anchor = UIAnchor(Vector2(0, 0))
        self.title_text = UIText("Foundry Settings:", TITLE_TEXT_FONT, 40, pos=tools_anchor.next_low_pos(5), align="center")
        self.btn_groups.add(UIButton(tools_anchor.next_low_pos(30), (75, 25), "Toggle Grid", TEXT_FONT, 20,
                                     callback_pressed=self.on_toggle_grid, anchor="topleft",
                                     global_pos=rect_pos + tools_anchor.actual))
        self.toggle_randomize_rot_btn = UIButton(tools_anchor.next_right_pos(80), (115, 25), "Randomize (No)",
                                                 TEXT_FONT, 20,
                                                 callback_pressed=self.on_toggle_randomize, anchor="topleft",
                                                 global_pos=rect_pos + tools_anchor.actual)
        self.btn_groups.add(self.toggle_randomize_rot_btn)

        self.toggle_rotate_tile_btn = UIButton(tools_anchor.next_right_pos(120), (75, 25), "Rotate (0°)",
                                               TEXT_FONT, 20,
                                               callback_pressed=self.on_toggle_rotate, anchor="topleft",
                                               global_pos=rect_pos + tools_anchor.actual)
        self.btn_groups.add(self.toggle_rotate_tile_btn)
        self.toggle_layer_btn = UIButton(tools_anchor.go_bottom_reset(30), (125, 25), "Show Layer (Yes)",
                                         TEXT_FONT, 20,
                                         callback_pressed=self.on_toggle_layer, anchor="topleft",
                                         global_pos=rect_pos + tools_anchor.actual)
        self.btn_groups.add(self.toggle_layer_btn)

        self.toggle_labels_btn = UIButton(tools_anchor.go_bottom_reset(30), (125, 25), "Labels (Off)",
                                          TEXT_FONT, 20,
                                          callback_pressed=self.on_toggle_labels, anchor="topleft",
                                          global_pos=rect_pos + tools_anchor.actual)
        self.btn_groups.add(self.toggle_labels_btn)

        self.layer_text = UIText("Actual Layer ID: 0", TEXT_FONT, 20, pos=tools_anchor.go_bottom_reset(30), align="center")

        tile_size = self.fdconfig.size
        max_tile_by_line = self.rect.size[0] // 64
        self.tile_area_start_y = int(tools_anchor.actual.y)
        self.tile_scroll_offset = 0
        self.tile_buttons = []
        tiles_x = 0
        tiles_y = 0
        for i in range(len(self.fdconfig.tiles)):
            image: pygame.Surface = self.fdconfig.tiles[i]["image"]
            image = pygame.transform.scale(pygame.transform.scale(image, (tile_size, tile_size)), (64, 64))
            btn = UIButton(
                Vector2(tiles_x * 64, self.tile_area_start_y + tiles_y * 64),
                (64, 64), image, anchor="topleft",
                global_pos=rect_pos + Vector2(tiles_x * 64, self.tile_area_start_y + tiles_y * 64),
                callback_pressed=self.on_tile_click,
                callback_args=[i]
            )
            self.tile_buttons.append(btn)
            tiles_x += 1
            if tiles_x >= max_tile_by_line:
                tiles_x = 0
                tiles_y += 1

        self.show_grid = True
        self.randomize_rot = False
        self.fill = False
        self.rot = 0
        self.actual_tile_id: int = 0
        self.layer_id: int = 0
        self.show_layer = True
        self.labels_mode: bool = False

    def on_toggle_layer(self):
        self.show_layer = not self.show_layer
        self.toggle_layer_btn.content = f"Show Layer ({'Yes' if self.show_layer else 'No'})"

    def on_toggle_grid(self):
        self.show_grid = not self.show_grid

    def on_toggle_randomize(self):
        self.randomize_rot = not self.randomize_rot
        self.toggle_randomize_rot_btn.content = f"Randomize ({'Yes' if self.randomize_rot else 'No'})"

    def on_toggle_rotate(self):
        self.rot += 90
        if self.rot == 360:
            self.rot = 0
        self.toggle_rotate_tile_btn.content = f"Rotate ({self.rot}°)"

    def on_tile_click(self, tile_id):
        self.actual_tile_id = tile_id

    def on_toggle_labels(self):
        self.labels_mode = not self.labels_mode
        self.toggle_labels_btn.content = f"Labels ({'On' if self.labels_mode else 'Off'})"

    def update(self, event):
        self.btn_groups.update(event)

        if event.type == pygame.MOUSEWHEEL:
            mouse_x, mouse_y = pygame.mouse.get_pos()
            if mouse_x >= self.starting_pos_x:
                self.tile_scroll_offset = max(0, self.tile_scroll_offset - event.y * 20)

        for btn in self.tile_buttons:
            scrolled_y = int(self.tile_area_start_y + (btn.rect.y - self.tile_area_start_y) - self.tile_scroll_offset)
            btn.collider_rect.y = int(self.rect.y + scrolled_y)
            btn.update(event)

    def draw_side_menu(self):
        self.image.fill("gray13")
        self.title_text.draw(self.image)
        self.layer_text.draw(self.image)
        self.btn_groups.draw(self.image)
        self.layer_text.set_text(f"Actual Layer ID: {self.layer_id}")
        self.layer_text.set_color(Foundry.COLOR_ID[self.layer_id])

        # Draw scrollable tile buttons
        for btn in self.tile_buttons:
            scrolled_y = int(self.tile_area_start_y + (btn.rect.y - self.tile_area_start_y) - self.tile_scroll_offset)
            if self.tile_area_start_y <= scrolled_y < self.image.get_height():
                self.image.blit(btn.image, (btn.rect.x, scrolled_y))

        self.screen.blit(self.image, self.rect)


class Foundry:
    COLOR_ID = [(0, 0, 0, 0), "white", "yellow", "orange", "red", "purple", "blue",  "cyan", "green"]

    def __init__(self, screen_size=(1280, 720), grid_size=(20, 20), fdconfigs_path="./config/",
                 resources_path="./resources", saving_folder="./resources/rooms/"):
        self.fdconfigs_path = fdconfigs_path
        self.resources_path = resources_path
        self.saving_folder = saving_folder
        self.grid_size = grid_size
        self.grid = np.zeros(self.grid_size, dtype=int).T
        print(self.grid.shape, self.grid_size)
        self.tile_size = 64
        self.screen_size = screen_size
        self.is_launched = False
        self.screen: pygame.Surface = None
        self.rect: pygame.Rect = None
        self.fdconfig: FoundryConfig = None

        self.grid_surface: pygame.Surface = None
        self.tiles_surface: pygame.Surface = None
        self.layer_surface: pygame.Surface = None

        self.offset = Vector2(0, 0)
        self.zoom = 64 / self.tile_size * 3

        self.init_mouse_pos = Vector2(0, 0)
        self.init_offset = Vector2(0, 0)
        self.file_name = ""
        self.mods_status = {"left_mouse": False, "ctrl": False, "right_mouse": False, "middle_mouse": False,
                            "shift": False}

        self.side_menu: SideMenu = None

        # Each label is a dict: {"name": str, "x": float, "y": float}
        self.labels: list[dict] = []

        # Pending label: position chosen, waiting for the user to type a name.
        self._pending_label: dict | None = None   # {"x": float, "y": float, "text": str}
        self._label_font: pygame.font.Font = None  # initialised in start()


    def _mouse_to_surface_pos(self) -> Vector2:
        """Convert current mouse position to tile-surface pixel coordinates."""
        return (Vector2(pygame.mouse.get_pos()) - self.offset) * (1 / self.zoom)


    def _draw_label(self, surface: pygame.Surface, label: dict,
                    circle_color=LABEL_CIRCLE_COLOR, text_color=LABEL_TEXT_COLOR):
        """Draw a single label (dot + name) directly onto surface in surface-space."""
        pos = (int(label["x"]), int(label["y"]))
        pygame.draw.circle(surface, circle_color, pos, LABEL_CIRCLE_RADIUS)
        name_surf = self._label_font.render(label["name"], True, text_color)
        name_rect = name_surf.get_rect(midbottom=(pos[0], pos[1] - LABEL_CIRCLE_RADIUS - 2))
        surface.blit(name_surf, name_rect)

    def _draw_labels_overlay(self):
        """
        Blit all confirmed labels (and the pending one, if any) on the screen.
        Labels live in tile-surface space so we apply the same zoom + offset that
        the other surfaces use.
        """
        # We draw into a transparent overlay the same size as the tile surfaces so
        # we can apply zoom+offset in one go, same pattern as grid_surface.
        label_overlay = pygame.Surface(
            (self.grid_size[0] * self.tile_size, self.grid_size[1] * self.tile_size),
            pygame.SRCALPHA
        )

        for label in self.labels:
            self._draw_label(label_overlay, label)

        # Pending label (waiting for text input)
        if self._pending_label is not None:
            display_name = self._pending_label["text"] + "|"   # blinking-cursor feel
            pending_as_label = {
                "name": display_name if display_name.strip("|") else "|",
                "x": self._pending_label["x"],
                "y": self._pending_label["y"],
            }
            self._draw_label(label_overlay, pending_as_label,
                             circle_color=LABEL_PENDING_COLOR,
                             text_color=LABEL_PENDING_COLOR)

        self.screen.blit(pygame.transform.scale_by(label_overlay, self.zoom), self.offset)


    def save(self, name, grid: list[list[int]], image: pygame.Surface):
        print("Saving...")

        if name.endswith(".fdy"):
            name = name.replace(".fdy", "")
        os.makedirs(self.saving_folder, exist_ok=True)
        image_bytes = pygame.image.tobytes(image, "RGBA")
        for label in self.labels:
            label["x"] = int(label["x"])
            label["y"] = int(label["y"])

        json.dump(
            {
                "image": base64.b64encode(image_bytes).decode("utf8"),
                "image_size": [image.get_width(), image.get_height()],  # ← cette ligne
                "grid": grid,
                "labels": self.labels,
            },
            open(os.path.join(self.saving_folder, f"{name}.fdy"), "w")
        )
        print(f"File: '{name}' saved in {self.saving_folder}{name}.fdy | {image.get_size()=}")

    def load(self):
        file_room_list = self.list_all_all_file_in_folder(self.saving_folder)
        for i, f in enumerate(file_room_list):
            print(f"{i} - {f}")

        id_room = int(input("\nChoose the index of the room >>> "))
        self.file_name = file_room_list[id_room]
        print("Loading the room...")
        content = json.load(open(f"{self.saving_folder}/{self.file_name}"))

        self.grid = np.array(content["grid"])

        if "image_size" in content:
            img_w, img_h = content["image_size"]
        else:
            img_w = self.grid.shape[0] * self.tile_size
            img_h = self.grid.shape[1] * self.tile_size

        self.grid_size = (img_w // self.tile_size, img_h // self.tile_size)

        self.tiles_surface = pygame.image.fromstring(
            base64.b64decode(content["image"]),
            (img_w, img_h),
            "RGBA"
        )

        self.labels = content.get("labels", [])

        surf_size = (img_w, img_h)
        self.grid_surface = pygame.Surface(surf_size, pygame.SRCALPHA)
        self.layer_surface = pygame.Surface(surf_size, pygame.SRCALPHA)

        for y in range(self.grid.shape[0]):  # shape[0] = H
            for x in range(self.grid.shape[1]):  # shape[1] = W
                if self.grid[y, x] == 0:
                    continue
                pygame.draw.circle(
                    self.layer_surface,
                    Foundry.COLOR_ID[self.grid[y, x]],
                    (Vector2(x, y) * self.tile_size + Vector2(1, 1) * self.tile_size // 2),
                    self.tile_size // 4
                )
    def _find_nearest_label_index(self, surface_pos: Vector2) -> int | None:
        """
        Return the index of the closest label within LABEL_DELETE_DISTANCE of
        *surface_pos* (tile-surface pixel space), or None if none is close enough.
        """
        best_idx = None
        best_dist = LABEL_DELETE_DISTANCE
        for i, label in enumerate(self.labels):
            dx = label["x"] - surface_pos.x
            dy = label["y"] - surface_pos.y
            dist = (dx * dx + dy * dy) ** 0.5
            if dist < best_dist:
                best_dist = dist
                best_idx = i
        return best_idx

    def _is_mouse_on_side_menu(self) -> bool:
        mouse_x = pygame.mouse.get_pos()[0]
        return mouse_x >= self.side_menu.starting_pos_x


    def on_event(self, event):
        self.side_menu.update(event)

        labels_mode = self.side_menu.labels_mode

        if labels_mode and self._pending_label is not None:
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_RETURN:
                    name = self._pending_label["text"].strip()
                    if name:  # reject empty / blank
                        self.labels.append({
                            "name": name,
                            "x": self._pending_label["x"],
                            "y": self._pending_label["y"],
                        })
                    self._pending_label = None
                elif event.key == pygame.K_BACKSPACE:
                    self._pending_label["text"] = self._pending_label["text"][:-1]
                elif event.unicode and event.unicode.isprintable():
                    self._pending_label["text"] += event.unicode
            return

        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                self.mods_status["left_mouse"] = True
            if event.button == 2:
                self.init_mouse_pos = Vector2(pygame.mouse.get_pos())
                self.init_offset = self.offset
                self.mods_status["middle_mouse"] = True
            if event.button == 3:
                self.mods_status["right_mouse"] = True

        if event.type == pygame.MOUSEBUTTONUP:
            if event.button == 1:
                self.mods_status["left_mouse"] = False
            if event.button == 2:
                self.mods_status["middle_mouse"] = False
            if event.button == 3:
                self.mods_status["right_mouse"] = False

        if event.type == pygame.KEYUP:
            if event.key == pygame.K_LCTRL:
                self.mods_status["ctrl"] = False
            if event.key == pygame.K_LSHIFT:
                self.mods_status["shift"] = False

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_LCTRL:
                self.mods_status["ctrl"] = True
            if event.key == pygame.K_LSHIFT:
                self.mods_status["shift"] = True
            if event.key == pygame.K_m:
                self.save(self.file_name, self.grid.tolist(), self.tiles_surface)
                print("Save finished!")
            if event.key == pygame.K_r:
                self.side_menu.on_toggle_rotate()

        if event.type == pygame.MOUSEWHEEL:
            if self.mods_status["ctrl"]:
                factor_min_max = 64 / self.tile_size
                self.zoom = sorted((0.1 * factor_min_max, self.zoom + event.y / 10, 2 * factor_min_max))[1]
            elif not labels_mode:
                # Layer cycling only when NOT in labels mode
                self.side_menu.layer_id = sorted((0, self.side_menu.layer_id + event.y, len(Foundry.COLOR_ID) - 1))[1]

        if pygame.key.get_pressed()[pygame.K_LCTRL] and self.mods_status["middle_mouse"]:
            mouse_pos = Vector2(pygame.mouse.get_pos())
            diff = mouse_pos - self.init_mouse_pos
            self.offset = self.init_offset + diff

        if labels_mode and not self._is_mouse_on_side_menu():
            surface_pos = self._mouse_to_surface_pos()

            if event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    # Start a new pending label at the clicked position
                    self._pending_label = {
                        "x": surface_pos.x,
                        "y": surface_pos.y,
                        "text": "",
                    }

                elif event.button == 3:
                    # Delete nearest label within a certain distance
                    idx = self._find_nearest_label_index(surface_pos)
                    if idx is not None:
                        removed = self.labels.pop(idx)
                        print(f"Label '{removed['name']}' deleted.")


    @staticmethod
    def list_all_all_file_in_folder(path) -> list[str]:
        return os.listdir(path)

    def get_tile_pos_by_mouse_pos(self) -> Vector2:
        mouse_pos = (Vector2(pygame.mouse.get_pos()) - self.offset) * (1 / self.zoom)
        mouse_by_grid = (mouse_pos // self.tile_size)
        return mouse_by_grid

    def draw_grid(self, surface: pygame.Surface):
        for x in range(self.grid_size[0]):
            pygame.draw.line(surface, "white", (x * self.tile_size, 0),
                             (x * self.tile_size, self.grid_size[1] * self.tile_size))
        for y in range(self.grid_size[1]):
            pygame.draw.line(surface, "white", (0, y * self.tile_size),
                             (self.grid_size[0] * self.tile_size, y * self.tile_size))


    def start(self):
        pygame.init()
        global TEXT_FONT, TITLE_TEXT_FONT
        TEXT_FONT = None
        TITLE_TEXT_FONT = None
        pygame.display.set_caption("Foundry")
        pygame.display.set_icon(pygame.image.load(f"foundry/resources/Icon.png"))
        self.is_launched = True

        self._label_font = pygame.font.SysFont(None, LABEL_FONT_SIZE)

        choice = int(input("1-New\n2-Edit\n>>> "))

        # Init the fdconfig
        print("\nChoose your fdconfig:")
        file_fdconfig_list = self.list_all_all_file_in_folder(self.fdconfigs_path)
        for i, f in enumerate(file_fdconfig_list):
            print(f"{i} - {f}")

        id_fdconfig = input("\nChoose the index of the fdconfig >>> ")
        if id_fdconfig == "":
            id_fdconfig = 0
        id_fdconfig = int(id_fdconfig)
        fdconfig_name = file_fdconfig_list[id_fdconfig]
        self.fdconfig = FoundryConfig(f"{self.fdconfigs_path}/{fdconfig_name}")

        self.tile_size = self.fdconfig.size

        self.file_name = ""

        if choice == 1:
            self.grid_surface = pygame.Surface(Vector2(self.grid_size) * self.tile_size, pygame.SRCALPHA)
            self.tiles_surface = pygame.Surface(Vector2(self.grid_size) * self.tile_size, pygame.SRCALPHA)
            self.layer_surface = pygame.Surface(Vector2(self.grid_size) * self.tile_size, pygame.SRCALPHA)
            self.file_name = input("Enter the name >>> ")

        if choice == 2:
            self.load()
            print("Room loaded!")

        self.screen = pygame.display.set_mode(self.screen_size)
        self.rect   = self.screen.get_rect()

        self.side_menu = SideMenu(self.fdconfig, self.screen)

        while self.is_launched:
            labels_mode = self.side_menu.labels_mode

            actual_tile = self.fdconfig.get_actual()
            mouse_on_grid_pos = self.get_tile_pos_by_mouse_pos()
            actual_tile = pygame.transform.rotate(actual_tile, self.side_menu.rot)

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.is_launched = False
                    print("Quitting...")

                self.on_event(event)

            self.fdconfig.actual_tiles = self.side_menu.actual_tile_id

            # ── Tile painting & collider placement blocked in labels mode ──────
            if not labels_mode:
                if self.mods_status["left_mouse"]:
                    if 0 <= mouse_on_grid_pos.x < self.grid_size[0] and 0 <= mouse_on_grid_pos.y < self.grid_size[1]:
                        new_rot = 0
                        if self.side_menu.randomize_rot:
                            new_rot = [0, 90, 180, 270][random.randint(0, 3)]
                        rotated_tile = pygame.transform.rotate(actual_tile, new_rot)
                        self.tiles_surface.blit(rotated_tile, (mouse_on_grid_pos * self.tile_size))

                if self.mods_status["right_mouse"]:
                    if 0 <= mouse_on_grid_pos.x < self.grid_size[0] and 0 <= mouse_on_grid_pos.y < self.grid_size[1]:
                        self.grid[int(mouse_on_grid_pos.y), int(mouse_on_grid_pos.x)] = self.side_menu.layer_id
                        pygame.draw.circle(self.layer_surface, Foundry.COLOR_ID[self.side_menu.layer_id],
                                           (mouse_on_grid_pos * self.tile_size + Vector2(1, 1) * self.tile_size // 2),
                                           self.tile_size // 4)

            self.screen.fill("black")
            self.grid_surface.fill((0, 0, 0, 0))

            if self.side_menu.show_grid:
                self.draw_grid(self.grid_surface)

            # Only show the tile cursor ghost when not in labels mode
            if not labels_mode:
                self.grid_surface.blit(actual_tile, (mouse_on_grid_pos * self.tile_size))

            self.screen.blit(pygame.transform.scale_by(self.tiles_surface, self.zoom), self.offset)
            self.screen.blit(pygame.transform.scale_by(self.grid_surface,  self.zoom), self.offset)

            if self.side_menu.show_layer:
                self.screen.blit(pygame.transform.scale_by(self.layer_surface, self.zoom), self.offset)

            if labels_mode:
                self._draw_labels_overlay()

            self.side_menu.draw_side_menu()
            pygame.display.flip()


if __name__ == "__main__":
    foundry = Foundry(grid_size=(16, 14), screen_size=(1280, 720),
                      fdconfigs_path=f"{WORKING_DIR}/config/",
                      resources_path=f"{WORKING_DIR}/../resources",
                      saving_folder=f"{WORKING_DIR}/../assets/rooms/")
    foundry.start()