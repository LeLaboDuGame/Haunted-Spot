from src.entities.player import Player
from src.entities.ghost import Ghost
from src.sprites import *
from src.utils.tilesmanager import TilesManager

from pyreverb.reverb import *

class GameRenderer:
    """
    This class will handle the core of the game.
    """
    running = True

    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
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
        This will draw the game & sprites on the screen
        """
        self.screen.fill("black")
        TilesManager.ALL_SPRITES_GROUP.draw(self.screen)

        # ==========================
        # DEBUG GHOST
        # ==========================
        for sprite in TilesManager.ENTITIES_GROUP:
            if hasattr(sprite, "draw"):
                sprite.draw(self.screen)

        if ReverbManager.REVERB_SIDE == ReverbSide.SERVER: # THIS IS NOT WORKING

            for ghost in ReverbManager.get_all_ro_by_type(Ghost):

                # draw roam node if it exists
                if ghost.roam_node is not None:
                    pygame.draw.circle(
                        self.screen,
                        (0, 0, 255),
                        ghost.roam_node,
                        6,
                        2
                    )
                if ghost.state.get() == "IDLE":
                    pygame.draw.circle(
                        self.screen,
                        (0, 0, 255),
                        ghost.home_pos,
                        ghost.roam_radius,
                        1
                    )
                if ghost.search_timer > 0:
                    pygame.draw.circle(
                        self.screen,
                        (0, 255, 255),
                        ghost.last_player_pos,
                        ghost.search_radius,
                        1
                    )

        # Draw players
        for p in ReverbManager.get_all_ro_by_type(Player):
            self.screen.blit(p.image, p.rect)

        self.clock.tick(FPS)
        pygame.display.update()

    def main(self):
        """
        Game loop - Calling all functions to run the game
        """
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
        print("You are dead.")

    def intro_screen(self):
        """
        This will display the intro screen and the loading screen just after the launcher,
            the first function to be executed when creating a new game.
        """
        print("\n\n"
              "##### Nameless Squad present #####\n\n")


@client_event_registry.on_event("server_close_the_game")
def on_server_close_the_game(clt: socket.socket):
    print("Server close the game!")
    GameRenderer.running = False


def start_game():
    print("Starting the game...")


    game = GameRenderer()
    game.intro_screen()
    GameRenderer.running = True
    ReverbManager.REVERB_CONNECTION.send("game_ready")  # Send game-ready event to the server
    while GameRenderer.running:
        game.main()
        game.game_over()

    pygame.quit()
    if ReverbManager.IS_HOST:
        ReverbManager.REVERB_CONNECTION.send("host_close_the_game")

    ReverbManager.REVERB_CONNECTION.disconnect()
    print("Game close. See you soon :)")
