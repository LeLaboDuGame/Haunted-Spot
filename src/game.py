import socket

from colorama.ansi import Fore, Back, Style
from pyreverb.reverb import ReverbManager
from pyreverb.reverb_kernel import client_event_registry

from src.entities.player import Player
from src.entities.ghost import Ghost, GhostSprite
from src.sprites import *
from src.utils.tilesmanager import TilesManager


def print_game(msg):
    print(f"{Back.LIGHTRED_EX + Fore.RED}[{Fore.RESET}GAME{Fore.RED}]{Style.RESET_ALL} {msg}")


class GameRenderer:
    """
    This class will handle the core of the game.
    """
    running = True

    def __init__(self):
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption(f"Haunted Spot: {'Host' if ReverbManager.IS_HOST else 'Client'}")
        self.clock = pygame.time.Clock()

        TilesManager.load_tile_map()

        # Spritesheets - This part will be working after getting the tilesets
        # self.character_spritesheet = Spritesheet("path/to/spritesheet.png")
        # self.terrain_spritesheet = Spritesheet("path/to/terrain/tileset.png")

    def events(self):
        """
        This will check for events happening and handle them.
            For example, if we Quit the game, it quits the game
        """
        for events in pygame.event.get():
            if events.type == pygame.QUIT:
                GameRenderer.running = False

    def update(self):
        """
        This will update the game by calling the update function
            of each sprite in the game.
        """
        TilesManager.ALL_SPRITES_GROUP.update()

    def draw(self):
        """
        This will draw the game and sprites on the screen
        """
        self.screen.fill("black")
        TilesManager.ALL_SPRITES_GROUP.draw(self.screen)

        # Draw players
        for p in ReverbManager.get_all_ro_by_type(Player):
            self.screen.blit(p.image, p.rect)

        # Draw debug GhostSprite
        for sprite in TilesManager.ENTITIES_GROUP:
            if hasattr(sprite, "draw"):
                sprite.draw(self.screen)


        self.clock.tick(FPS)
        pygame.display.update()

    def main(self):
        """
        Game loop - Calling all functions to run the game
        """
        ReverbManager.REVERB_CONNECTION.send("game_ready")  # Send game-ready event to the server
        while GameRenderer.running:
            self.events()
            self.update()
            self.draw()
        self.running = False

    def game_over(self):
        """
        This will make a player leave the game after losing
            and will show a game over the screen
        """
        print_game("You are dead.")

    def intro_screen(self):
        """
        This will display the intro screen and the loading screen just after the launcher,
            the first function to be executed when creating a new game.
        """
        print_game("\n\n"
                   "##### Nameless Squad present #####\n\n")


@client_event_registry.on_event("server_close_the_game")
def on_server_close_the_game(clt: socket.socket):
    print_game("Server close the game!")
    GameRenderer.running = False


@client_event_registry.on_event("disconnection")
def on_disconnection(clt: socket.socket):
    print_game("You are disconnected from the server! Closing the game...")
    GameRenderer.running = False


def start_game():
    # Check if the game is in a good state to start
    # Check if the client exists
    if ReverbManager.REVERB_CONNECTION is None:
        print_game("No connection to the server!")
        return

    # Check if the client is connected
    if not ReverbManager.REVERB_CONNECTION.is_connected:
        print_game("Connection to the server is lost!\n"
                   "Please try again! Game closed")
        return

    # Check if pygame is initialized
    if not pygame.get_init():
        print_game("Pygame is not initialized! This means that you didnt start the game from the launcher!\n"
                   "Maybe it is juste a bug, IDK my code dont work each time lol\n"
                   "Anyway, you can't play the game without pygame!\n"
                   "Close your eyes and think very hard that the game is running lol\n\n"
                   "Please try again! Game closed")
        return

    # Start the game
    print_game(f"Starting the game...")
    print_game(f"You are a {'Host' if ReverbManager.IS_HOST else 'Client'}")

    game = GameRenderer()
    game.intro_screen()
    GameRenderer.running = True
    print_game("Game started! Send game-ready event to the server...")

    game.main()
    game.game_over()

    pygame.quit()

    if ReverbManager.REVERB_CONNECTION:
        ReverbManager.REVERB_CONNECTION.disconnect()

    print_game("Game close. See you soon :)")
