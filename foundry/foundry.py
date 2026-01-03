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
TITLE_FONT: pygame.font.Font = None
WORKING_DIR = os.path.dirname(os.path.abspath(__file__))
print(f"{WORKING_DIR=}")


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
        self.title_text = UIText("Foundry Settings:", TITLE_FONT, pos=tools_anchor.next_low_pos(5), align="center")
        self.btn_groups.add(UIButton(tools_anchor.next_low_pos(30), (75, 25), "Toggle Grid", TEXT_FONT,
                                     callback_pressed=self.on_toggle_grid, anchor="topleft",
                                     global_pos=rect_pos + tools_anchor.actual))
        self.toggle_randomize_rot_btn = UIButton(tools_anchor.next_right_pos(80), (115, 25), "Randomize (No)",
                                                 TEXT_FONT,
                                                 callback_pressed=self.on_toggle_randomize, anchor="topleft",
                                                 global_pos=rect_pos + tools_anchor.actual)
        self.btn_groups.add(self.toggle_randomize_rot_btn)

        self.toggle_rotate_tile_btn = UIButton(tools_anchor.next_right_pos(120), (75, 25), "Rotate (0°)",
                                               TEXT_FONT,
                                               callback_pressed=self.on_toggle_rotate, anchor="topleft",
                                               global_pos=rect_pos + tools_anchor.actual)
        self.btn_groups.add(self.toggle_rotate_tile_btn)
        self.toggle_fill_btn = UIButton(tools_anchor.go_bottom_reset(30), (60, 25), "Fill (No)",
                                        TEXT_FONT,
                                        callback_pressed=self.on_toggle_fill, anchor="topleft",
                                        global_pos=rect_pos + tools_anchor.actual)
        self.btn_groups.add(self.toggle_fill_btn)

        tile_size = self.fdconfig.size
        tiles_anchor = UIAnchor(Vector2(0, self.image.get_size()[1]))
        tile_factor = self.image.get_size()[1] / tile_size
        for i in range(len(self.fdconfig.tiles)):
            if i % tile_factor == 0:
                tiles_anchor.go_top_reset(tile_size)
            image: pygame.Surface = self.fdconfig.tiles[i]["image"]
            pygame.transform.scale(image, (tile_size, tile_size))
            self.btn_groups.add(UIButton(tiles_anchor.actual, (tile_size, tile_size), image, anchor="topleft",
                                         global_pos=rect_pos + tiles_anchor.actual, callback_pressed=self.on_tile_click, callback_args=[i]))
            tiles_anchor.next_right_pos(tile_size)
        self.show_grid = True
        self.randomize_rot = False
        self.fill = False
        self.rot = 0
        self.actual_tile_id: int = 0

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

    def on_toggle_fill(self):
        self.fill = not self.fill
        self.toggle_fill_btn.content = f"Fill ({'Yes' if self.fill else 'No'})"

    def on_tile_click(self, tile_id):
        self.actual_tile_id = tile_id

    def update(self, event):
        self.btn_groups.update(event)

    def draw_side_menu(self):
        self.image.fill("gray13")
        self.title_text.draw(self.image)
        self.btn_groups.draw(self.image)

        # Blit the menu on the main screen
        self.screen.blit(self.image, self.rect)


class Foundry:
    def __init__(self, screen_size=(1280, 720), grid_size=(20, 20), fdconfigs_path="./config/",
                 resources_path="./resources", saving_folder="./resources/rooms/"):
        self.fdconfigs_path = fdconfigs_path
        self.resources_path = resources_path
        self.saving_folder = saving_folder
        self.grid_size = grid_size
        self.grid = np.zeros(self.grid_size, dtype=int)
        self.tile_size = 64
        self.screen_size = screen_size
        self.is_launched = False
        self.screen: pygame.Surface = None
        self.rect: pygame.Rect = None
        self.fdconfig: FoundryConfig = None

        self.grid_surface: pygame.Surface = None
        self.tiles_surface: pygame.Surface = None

        self.offset = Vector2(0, 0)
        self.zoom = 1

        self.init_mouse_pos = Vector2(0, 0)
        self.init_offset = Vector2(0, 0)
        self.file_name = ""
        self.mods_status = {"left_mouse": False, "ctrl": False, "right_mouse": False, "middle_mouse": False}

        self.side_menu: SideMenu = None

    def draw_grid(self, surface: pygame.Surface):
        for x in range(self.grid_size[0]):
            pygame.draw.line(surface, "white", (x * self.tile_size, 0),
                             (x * self.tile_size, self.grid_size[0] * self.tile_size))
            for y in range(self.grid_size[1]):
                pygame.draw.line(surface, "white", (0, y * self.tile_size),
                                 (self.grid_size[1] * self.tile_size, y * self.tile_size))

    @staticmethod
    def list_all_all_file_in_folder(path) -> list[str]:
        """
        :return: return a list of all config files
        """
        return os.listdir(path)

    def get_tile_pos_by_mouse_pos(self) -> Vector2:
        mouse_pos = (Vector2(pygame.mouse.get_pos()) - self.offset) * (1 / self.zoom)
        mouse_by_grid = (mouse_pos // self.tile_size)
        return mouse_by_grid

    def draw_tile_on_grid(self, surface: pygame.Surface):
        """
        BUGGING
        :param surface:
        :return:
        """
        for x in range(self.grid.shape[0]):
            for y in range(self.grid.shape[1]):
                surface.blit(self.fdconfig.get_tile_by_id(self.grid[x, y]),
                             Vector2(x * self.tile_size + self.offset[0], y * self.tile_size + self.offset[1]) * (
                                     1 / self.zoom))

    def save(self, name, grid: list[list[int]], image: pygame.Surface):
        print("Saving...")

        if name.endswith(".fdy"):
            name = name.replace(".fdy", "")

        image_bytes = pygame.image.tobytes(image, "RGBA")
        json.dump({"image": base64.b64encode(image_bytes).decode("utf8"), "grid": grid},
                  open(self.saving_folder + f"/{name}.fdy", "w"))
        print(f"File: '{name}' save in {self.saving_folder + f" /{name}.fdy"} | {image.get_size()=}")

    def on_event(self, event):
        self.side_menu.update(event)

        if event.type == pygame.MOUSEWHEEL:
            self.zoom = sorted((0.1, self.zoom + event.y / 10, 2))[1]

        # COMPUTING MODS_STATUS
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

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_LCTRL:
                self.mods_status["ctrl"] = True

            if event.key == pygame.K_m:
                self.save(self.file_name, self.grid.tolist(), self.tiles_surface)
                print("Save finished!")

        if pygame.key.get_pressed()[pygame.K_LCTRL] and self.mods_status["middle_mouse"]:
            mouse_pos = Vector2(pygame.mouse.get_pos())
            diff = mouse_pos - self.init_mouse_pos
            self.offset = self.init_offset + diff

    def fill(self, pos: Vector2, tile_id: int, by_tile_id: int, tile: pygame.Surface, surface: pygame.Surface):
        print(pos, tile_id, by_tile_id, self.grid[int(pos.x), int(pos.y)])

        surface.blit(tile, (
                pos * self.tile_size))  # show tile on the grid
        self.grid[int(pos.x), int(pos.y)] = by_tile_id

        try:
            if self.grid[int(pos.x), int(pos.y) + 1] == tile_id:
                self.fill(pos + Vector2(0, 1), tile_id, by_tile_id, tile, surface)
        except IndexError:
            pass

        try:
            if self.grid[int(pos.x) - 1, int(pos.y)] == tile_id and pos.x > 0:
                self.fill(pos + Vector2(-1, 0), tile_id, by_tile_id, tile, surface)
        except IndexError:
            pass

        try:
            if self.grid[int(pos.x), int(pos.y) - 1] == tile_id and pos.y > 0:
                self.fill(pos + Vector2(0, -1), tile_id, by_tile_id, tile, surface)

        except IndexError:
            pass

        try:
            if self.grid[int(pos.x) + 1, int(pos.y)] == tile_id:
                self.fill(pos + Vector2(1, 0), tile_id, by_tile_id, tile, surface)
        except IndexError:
            pass

    def start(self):

        pygame.init()
        global TEXT_FONT, TITLE_FONT
        TEXT_FONT = pygame.font.Font(None, 20)
        TITLE_FONT = pygame.font.Font(None, 40)
        pygame.display.set_caption("Foundry")
        pygame.display.set_icon(pygame.image.load(f"./resources/Icon.png"))
        self.is_launched = True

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
        self.grid_surface = pygame.Surface(Vector2(self.grid_size) * self.tile_size, pygame.SRCALPHA)
        self.tiles_surface = pygame.Surface(Vector2(self.grid_size) * self.tile_size, pygame.SRCALPHA)

        self.file_name = ""

        # New room
        if choice == 1:
            self.file_name = input("Enter the name >>> ")

        # Loading a room
        if choice == 2:
            file_room_list = self.list_all_all_file_in_folder(self.saving_folder)
            for i, f in enumerate(file_room_list):
                print(f"{i} - {f}")

            id_room = int(input("\nChoose the index of the room >>> "))
            self.file_name = file_room_list[id_room]
            print("Loading the room...")
            content = json.load(open(f"{self.saving_folder}/{self.file_name}"))
            self.grid = np.array(content["grid"])
            self.grid_size = self.grid.shape
            self.tiles_surface = pygame.image.fromstring(base64.b64decode(content["image"]),
                                                         (self.grid_size[0] * self.tile_size,
                                                          self.grid_size[1] * self.tile_size),
                                                         "RGBA")
            print("Room loaded!")

        self.screen = pygame.display.set_mode(self.screen_size)
        self.rect = self.screen.get_rect()

        self.side_menu = SideMenu(self.fdconfig, self.screen)

        can_fill = True
        while self.is_launched:
            actual_tile = self.fdconfig.get_actual()
            mouse_on_grid_pos = self.get_tile_pos_by_mouse_pos()
            actual_tile = pygame.transform.rotate(actual_tile, self.side_menu.rot)

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.is_launched = False
                    print("Quitting...")

                self.on_event(event)

            self.fdconfig.actual_tiles = self.side_menu.actual_tile_id # Set the actual tile to the one on the sidemenu

            if self.mods_status["left_mouse"]:
                # check if on the bound of the grid
                if 0 <= mouse_on_grid_pos.x < self.grid_size[0] and 0 <= mouse_on_grid_pos.y < self.grid_size[1]:
                    if not self.side_menu.fill:
                        self.grid[int(mouse_on_grid_pos.x), int(mouse_on_grid_pos.y)] = self.fdconfig.get_actual_id()
                        new_rot = 0
                        if self.side_menu.randomize_rot:
                            new_rot = [0, 90, 180, 270][random.randint(0, 3)]
                        actual_tile = pygame.transform.rotate(actual_tile, new_rot)
                        self.tiles_surface.blit(actual_tile, (
                                mouse_on_grid_pos * self.tile_size))  # show tile on the grid at the cursor pos
                    elif can_fill:
                        self.fill(mouse_on_grid_pos, self.grid[int(mouse_on_grid_pos.x), int(mouse_on_grid_pos.y)],
                                  self.fdconfig.get_actual_id(), actual_tile,
                                  self.tiles_surface)
                        can_fill = False
            else:
                can_fill = True


            self.screen.fill("black")
            self.grid_surface.fill((0, 0, 0, 0))  # background transparent
            if self.side_menu.show_grid:
                self.draw_grid(self.grid_surface)

            self.grid_surface.blit(actual_tile, (
                    mouse_on_grid_pos * self.tile_size))  # show tile on the grid at the cursor pos

            self.screen.blit(pygame.transform.scale_by(self.tiles_surface, self.zoom), self.offset)
            self.screen.blit(pygame.transform.scale_by(self.grid_surface, self.zoom), self.offset)
            self.side_menu.draw_side_menu()
            pygame.display.flip()


if __name__ == "__main__":
    foundry = Foundry(grid_size=(10, 10), screen_size=(1280, 720),
                      fdconfigs_path=f"{WORKING_DIR}/config/",
                      resources_path=f"{WORKING_DIR}/../resources",
                      saving_folder=f"{WORKING_DIR}/../resources/rooms/")
    foundry.start()
