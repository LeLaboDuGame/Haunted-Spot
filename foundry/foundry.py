"""
Foundry is the map creator!
"""
import base64
import json
import os

import numpy as np
import pygame
from pygame import Vector2


FONT:pygame.font.Font = None



class Palette:
    def __init__(self, file_path):
        self.contents = json.load(open(f"resources/foundry/palettes/{file_path}"))
        self.tiles = self.contents["tiles"]
        self.size = self.contents["size"]
        if len(self.tiles) == 0:
            raise Exception("The palette is empty !")
        self.actual_tiles = 0

        print("Preloading palette...")
        # Preloading tiles
        for i in range(len(self.tiles)):
            self.tiles[i]["image"] = pygame.image.load(self.tiles[i]["file"])

    def get_actual(self) -> pygame.Surface:
        """
        :return: Return the actual tile from the palette as an image Surface
        """
        return self.get_tile_image_with_transform(self.tiles[self.actual_tiles])

    def get_tile_image_with_transform(self, tile):
        return pygame.transform.scale(pygame.transform.rotate(tile["image"],
                                                              tile["orient"]),
                                      (self.size, self.size))

    def next_tile(self):
        """
        Go to the next tile
        """
        if self.actual_tiles == len(self.tiles) - 1:
            self.actual_tiles = 0
        else:
            self.actual_tiles += 1

    def get_actual_id(self):
        return self.tiles[self.actual_tiles]["id"]

    def get_tile_by_id(self, id):
        for t in self.tiles:
            if t["id"] == id:
                return self.get_tile_image_with_transform(t)


class SideMenu(pygame.sprite.Sprite):
    def __init__(self, palette: Palette, screen:pygame.Surface):
        super().__init__()
        self.screen = screen
        self.tile_selection_factor = 1 / 4
        self.palette = palette
        self.starting_pos_x = self.screen.get_size()[0] - self.screen.get_size()[0] / 4

        self.image = pygame.Surface((self.screen.get_size()[0] / 4, self.screen.get_size()[1]))
        self.rect = self.image.get_rect(**{"topleft": (self.starting_pos_x, 0)})


    def draw_side_menu(self):
        self.image.fill("white")
        self.screen.blit(self.image, self.rect)

class Foundry:
    def __init__(self, screen_size=(1280, 720), grid_size=(20, 20), working_dir="./", saving_folder="./resources/rooms/"):
        self.working_dir = working_dir
        self.saving_folder = saving_folder
        self.grid_size = grid_size
        self.grid = np.zeros(self.grid_size)
        self.tile_size = 64
        self.screen_size = screen_size
        self.is_launched = False
        self.screen: pygame.Surface = None
        self.rect: pygame.Rect = None
        self.palette: Palette = None

        self.grid_surface: pygame.Surface = None
        self.tiles_surface: pygame.Surface = None

        self.offset = Vector2(0, 0)
        self.zoom = 1

        self.init_mouse_pos = Vector2(0, 0)
        self.init_offset = Vector2(0, 0)
        self.file_name = ""
        self.mods_status = {"left_mouse": False, "ctrl": False, "right_mouse": False, "middle_mouse": False}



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
        :return: return a list of all palettes file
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
                surface.blit(self.palette.get_tile_by_id(self.grid[x, y]),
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
                self.palette.next_tile()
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



    def start(self):
        self.is_launched = True

        choice = int(input("1-New\n2-Edit\n>>> "))

        # Init the palette
        print("\nChoose your palette:")
        file_palette_list = self.list_all_all_file_in_folder(f"{self.working_dir}./resources/foundry/palettes/")
        for i, f in enumerate(file_palette_list):
            print(f"{i} - {f}")

        id_palette = input("\nChoose the index of the palette >>> ")
        if id_palette == "":
            id_palette = 0
        id_palette = int(id_palette)
        palette_name = file_palette_list[id_palette]
        self.palette = Palette(palette_name)

        self.tile_size = self.palette.size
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

        side_menu = SideMenu(self.palette, self.screen)
        while self.is_launched:
            actual_tile = self.palette.get_actual()
            mouse_on_grid_pos = self.get_tile_pos_by_mouse_pos()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.is_launched = False
                    print("Quitting...")

                self.on_event(event)


            if self.mods_status["left_mouse"]:
                # check if on the bound of the grid
                if 0 <= mouse_on_grid_pos.x < self.grid_size[0] and 0 <= mouse_on_grid_pos.y < self.grid_size[1]:
                    self.grid[int(mouse_on_grid_pos.x), int(mouse_on_grid_pos.y)] = self.palette.get_actual_id()
                    self.tiles_surface.blit(actual_tile, (
                            mouse_on_grid_pos * self.tile_size))  # show tile on the grid at the cursor pos

            self.screen.fill("black")
            self.grid_surface.fill((0, 0, 0, 0))  # background transparent

            self.draw_grid(self.grid_surface)

            self.grid_surface.blit(actual_tile, (
                    mouse_on_grid_pos * self.tile_size))  # show tile on the grid at the cursor pos

            self.screen.blit(pygame.transform.smoothscale_by(self.tiles_surface, self.zoom), self.offset)
            self.screen.blit(pygame.transform.smoothscale_by(self.grid_surface, self.zoom), self.offset)
            side_menu.draw_side_menu()
            pygame.display.flip()


if __name__ == "__main__":
    pygame.init()
    FONT = pygame.font.Font(None, 40)
    pygame.display.set_caption("Foundry")
    pygame.display.set_icon(pygame.image.load("./resources/foundry/Icon.png"))
    foundry = Foundry(grid_size=(3, 3), screen_size=(1280, 720), saving_folder="./resources/rooms/")
    foundry.start()
