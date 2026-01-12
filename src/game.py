import pygame
from config import *
from sprites import *
from ghost import *
import sys

class Game:
    """
    This class will handle the core of the game.
    """
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        self.clock = pygame.time.Clock()
        self.running = True



        self.dt = 0

        # Spritesheets - This part will be working after getting the tilesets
        # self.character_spritesheet = Spritesheet("path/to/spritesheet.png")
        # self.terrain_spritesheet = Spritesheet("path/to/terrain/tileset.png")

    def load_tile_map(self) -> None:
        """
        This is a function that will take the <tilemap> from ./config.py
            and will check the IDs of the tiles/objects to create
            instances of them in the game.
        """
        for i, row in enumerate(tilemap):
            for j, column in enumerate(row):
                Ground(self, j, i) # This is to fill the whole map with a default ground tile, it can be changed if needed, we will create multiple <tilemap> for each layer in ./config.py.
                if column == 'W':
                    Block(self, j, i)
                if column == 'P':
                    self.player1 = Player(self, j, i)  # need access of player for ghost
                if column == 'G':
                    self.ghost1 = Ghost(self, j, i)  # spawn ghost

    def new(self):
        """
        Starts a new game
        """
        self.playing = True

        self.all_sprites = pygame.sprite.LayeredUpdates()
        self.blocks = pygame.sprite.LayeredUpdates()
        self.entities = pygame.sprite.LayeredUpdates()
        self.attacks = pygame.sprite.LayeredUpdates()

        self.load_tile_map()

    def events(self):
        """
        This will check for events happening and handle them.
            For example, if we Quit the game it quits the game
        """
        for events in pygame.event.get():
            if events.type == pygame.QUIT:
                self.playing = False
                self.running = False

    def update(self):
        """
        This will update the game by calling the update function
            of each sprite in the game.
        """
        # self.player_was_seen = False  was for breadcrumb

        self.all_sprites.update()

    def draw(self):
        """
        This will draw the game & sprites on the screen
        """
        self.screen.fill(BLACK)
        self.all_sprites.draw(self.screen)
        self.ghost1.draw(self.screen)  # DEBUGGING GHOST

        pygame.display.update()

    def main(self):
        """
        Game loop - Calling all functions to run the game
        """
        while self.playing:
            self.dt = self.clock.tick(FPS)  # 60 FPS
            self.events()
            self.update()
            self.draw()
        self.running = False

    def game_over(self):
        """
        This will make a player leave the game after loosing
            and will show a game over screen
        """
        pass

    def intro_screen(self):
        """
        This will display the intro screen and the loading screen just after the launcher,
            the first function to be executed when creating a new game.
        """
        pass


game = Game()
game.intro_screen()
game.new()
while game.running:
    game.main()
    game.game_over()

pygame.quit()
sys.exit()