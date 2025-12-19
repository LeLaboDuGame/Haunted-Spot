import json

import pygame


class FoundryConfig:
    def __init__(self, file_path):
        self.contents = json.load(open(file_path))
        self.tiles = self.contents["tiles"]
        self.size = self.contents["size"]
        if len(self.tiles) == 0:
            raise Exception("The palette is empty !")
        self.actual_tiles = 0

        print("Preloading palette...")
        # Preloading tiles
        for i in range(len(self.tiles)):
            self.tiles[i]["image"] = pygame.image.load(f"{self.contents["dir_path"]}/{self.tiles[i]["file"]}")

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

    def get_tile_by_id(self, tile_id):
        for t in self.tiles:
            if t["id"] == tile_id:
                return self.get_tile_image_with_transform(t)
        return None
