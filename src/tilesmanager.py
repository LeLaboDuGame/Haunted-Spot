import pygame

from src.config import TILEMAP
from src.sprites import Ground, Block


class TilesManager:
    ALL_SPRITES_GROUP = pygame.sprite.LayeredUpdates()
    BLOCKS_GROUP = pygame.sprite.LayeredUpdates()
    ENTITIES_GROUP = pygame.sprite.LayeredUpdates()

    @staticmethod
    def load_tile_map() -> None:
        """
        This is a function that will take the <tilemap> from ./config.py
            and will check the IDs of the tiles/objects to create
            instances of them in the game.

        :param do_create_image: Boolean to know if we want to create the image or not
        """
        for y, row in enumerate(TILEMAP):
            for x, column in enumerate(row):
                if column == ".":
                    Ground(x, y, TilesManager.ALL_SPRITES_GROUP)
                elif column == 'W':
                    Block(x, y, TilesManager.ALL_SPRITES_GROUP, TilesManager.BLOCKS_GROUP)
                else:
                    print(f"This tile is unknown! in ({x=}, {y=})")

