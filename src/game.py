import os
import socket

import pygame
from colorama.ansi import Fore, Back, Style
from pyreverb.reverb import ReverbManager
from pyreverb.reverb_kernel import client_event_registry

from src.config import *
from src.entities.ghost import Ghost
from src.entities.player import Player
from src.entities.vampire import Vampire
from src.entities.human import Human
from src.room import ROOM_MANAGER, Room, load_room_manager
from src.settings import SETTINGS


def print_game(msg):
    print(f"{Back.LIGHTRED_EX + Fore.RED}[{Fore.RESET}GAME{Fore.RED}]{Style.RESET_ALL} {msg}")


class Camera:

    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.x = 0
        self.y = 0
        self.blit_count = 0
        self.init_time = pygame.time.get_ticks()

    def follow(self, target_x, target_y):
        self.x = target_x - self.width // 2
        self.y = target_y - self.height // 2

    def world_to_screen(self, x, y):
        return x - self.x, y - self.y

    def draw(self, screen, surface, x, y):
        screen_pos = self.world_to_screen(x, y)
        screen.blit(surface, screen_pos)
        self.blit_count += 1

    def draw_rect(self, screen, color, rect):
        x, y = self.world_to_screen(rect.x, rect.y)
        pygame.draw.rect(screen, color, (x, y, rect.width, rect.height))

    def get_mean_blit_count(self) -> float:
        """
        Get the mean blit count per second
        :return: The mean blit count per second
        """
        current_time = pygame.time.get_ticks()
        return self.blit_count / (current_time - self.init_time)


class HealthHUD:
    """
    Displays all Human players' health portraits stacked in the top-left corner.
    Visible to every client.

    HP → sprite:
      2 → fullhp
      1 → halfhp
      0 → dead
    """

    PADDING  = 8
    BASE_POS = (16, 16)

    def __init__(self):
        # { human.uid: { "images": {int: Surface}, "pos": (x, y) } }
        self._portraits: dict[str, dict] = {}

    def _load_portrait(self, human, index: int) -> dict:
        images = {}
        for hp, state in [(2, "fullhp"), (1, "halfhp"), (0, "dead")]:
            path = f"assets/textures/ui/health_charac/{human.player_character}-{state}.png"
            try:
                images[hp] = pygame.image.load(path).convert_alpha()
            except FileNotFoundError:
                print(f"[HealthHUD] Missing sprite: {path}")
                surf = pygame.Surface((64, 64), pygame.SRCALPHA)
                surf.fill((255, 0, 255, 180))
                images[hp] = surf

        portrait_height = images[2].get_height()
        pos = (self.BASE_POS[0], self.BASE_POS[1] + index * (portrait_height + self.PADDING))

        return {"images": images, "pos": pos}

    def update(self):
        humans = ReverbManager.get_all_ro_by_type(Human)

        current_uids = {h.uid for h in humans}

        for gone_uid in set(self._portraits) - current_uids:
            del self._portraits[gone_uid]

        for i, human in enumerate(humans):
            if human.uid not in self._portraits:
                self._portraits[human.uid] = self._load_portrait(human, i)
            else:
                # Update position in case order changed (optional, but good for consistency)
                portrait_height = self._portraits[human.uid]["images"][2].get_height()
                self._portraits[human.uid]["pos"] = (self.BASE_POS[0],
                                                     self.BASE_POS[1] + i * (portrait_height + self.PADDING))

    def draw(self, screen: pygame.Surface):
        humans = {h.uid: h for h in ReverbManager.get_all_ro_by_type(Human)}

        for uid, portrait in self._portraits.items():
            if uid not in humans:
                continue

            hp  = max(0, min(humans[uid].hp.value, 2))
            screen.blit(portrait["images"][hp], portrait["pos"])


class GameRenderer:
    """
    This class will handle the core of the game.
    """
    running = True

    def __init__(self):
        load_room_manager()

        os.environ['SDL_VIDEO_CENTERED'] = '1'  # Center the window
        self.screen = pygame.display.set_mode(SETTINGS.screen_size,
                                              pygame.RESIZABLE | pygame.FULLSCREEN if SETTINGS.fullscreen else 0)
        self.camera = Camera(*SETTINGS.screen_size)
        pygame.display.set_caption(f"Haunted Spot: {'Host' if ReverbManager.IS_HOST else 'Client'}")
        self.clock = pygame.time.Clock()
        self.health_hud = HealthHUD()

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
        # TilesManager.ALL_SPRITES_GROUP.update()

    def draw(self):
        self.screen.fill("black")
        local_player: Player = None
        if local_player is None:
            for p in ReverbManager.get_all_ro_by_type(Player):
                if p.is_owner():
                    local_player = p

        if local_player:
            self.camera.follow(local_player.rect.x, local_player.rect.y)

            # Draw visible rooms of the local player
            for visible_room in local_player.visible_room_keys.value:
                if visible_room:  # Check if the room is not None
                    room: Room = ROOM_MANAGER.rooms.get(tuple(visible_room))
                    self.camera.draw(self.screen, room.scaled_surface, *room.position)
                    from src.items import ITEM_MANAGER
                    ITEM_MANAGER.draw_room_items(tuple(visible_room), self.screen, self.camera)

            # DRAW PLAYER
            for p in ReverbManager.get_all_ro_by_type(Player):
                if p.current_room_key.value in local_player.visible_room_keys.value:
                    self.camera.draw(self.screen, p.image, *p.rect.topleft)

                    # Draw attack image if it's a vampire attacking
                    if isinstance(p, Vampire) and p.attack_image is not None:
                        attack_x = p.rect.centerx - p.attack_image.get_width() // 2
                        attack_y = p.rect.centery - p.attack_image.get_height() // 2
                        self.camera.draw(self.screen, p.attack_image, attack_x, attack_y)

                if hasattr(p, "debug_draw"):
                    p.debug_draw(self.screen, self.camera)

            for g in ReverbManager.get_all_ro_by_type(Ghost):
                if not g.is_active:
                    continue
                g.client_update()

                # Draw ghost sprite
                self.camera.draw(self.screen, g.image, *g.rect.topleft)
                # Draw the vision of the ghost
                if g.cone_surface and False:
                    self.camera.draw(self.screen, g.cone_surface, *g.rect.topleft)

                # Debug overlay (optional)
                g.debug_draw(self.screen, self.camera)

            if isinstance(local_player, Human):
                self.health_hud.update()
                self.health_hud.draw(self.screen)


        elif len(ReverbManager.get_all_ro_by_type(Player)) != 0:
            print_game("DIDN'T FIND LOCAL PLAYER!")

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
            # print(f"Blit/sec: {self.camera.get_mean_blit_count()}") # Debug blit/sec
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
