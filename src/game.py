import pygame
from pyreverb.reverb import ReverbManager
from src.entities.player import Player
from src.sprites import *

from src.tilesmanager import TilesManager


class GameRenderer:
    """
    This class will handle the core of the game.
    """

    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        self.clock = pygame.time.Clock()
        self.running = True

        TilesManager.load_tile_map()

        # Spritesheets - This part will be working after getting the tilesets
        # self.character_spritesheet = Spritesheet("path/to/spritesheet.png")
        # self.terrain_spritesheet = Spritesheet("path/to/terrain/tileset.png")

    def events(self):
        """
        This will check for events happening and handle them.
            For example, if we Quit the game it quits the game
        """
        for events in pygame.event.get():
            if events.type == pygame.QUIT:
                self.running = False

    def update(self):
        """
        This will update the game by calling the update function
            of each sprite in the game.
        """
        TilesManager.ALL_SPRITES_GROUP.update()

    def draw(self):
        """
        This will draw the game & sprites on the screen
        """
        self.screen.fill("black")
        TilesManager.ALL_SPRITES_GROUP.draw(self.screen)
        self.clock.tick(FPS)
        pygame.display.update()

    def main(self):
        """
        Game loop - Calling all functions to run the game
        """
        while self.running:
            self.events()
            self.update()
            self.draw()
        self.running = False

    def game_over(self):
        """
        This will make a player leave the game after losing
            and will show a game over the screen
        """
        print("You are dead.")

    def intro_screen(self):
        """
        This will display the intro screen and the loading screen just after the launcher,
            the first function to be executed when creating a new game.
        """
        print("\n\n"
              "##### Nameless Squad present ##### \n\n")


def start_game():
    print("Starting the game...")

    game = GameRenderer()
    game.intro_screen()
    while game.running:
        game.main()
        game.game_over()

    pygame.quit()
    print("Game close. See you soon :)")
