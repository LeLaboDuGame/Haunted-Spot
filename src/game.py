import socket

import pygame
from colorama.ansi import Fore, Back, Style
from pygame import Vector2
from pyreverb.reverb import ReverbManager
from pyreverb.reverb_kernel import client_event_registry

from src.config import *
from src.entities.player import Player
from src.settings import SETTINGS


def print_game(msg):
    print(f"{Back.LIGHTRED_EX + Fore.RED}[{Fore.RESET}GAME{Fore.RED}]{Style.RESET_ALL} {msg}")


class Camera:

    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.x = 0
        self.y = 0

    def follow(self, target_x, target_y):
        self.x = target_x - self.width // 2
        self.y = target_y - self.height // 2

    def world_to_screen(self, x, y):
        return x - self.x, y - self.y

    def draw(self, screen, surface, x, y):
        screen_pos = self.world_to_screen(x, y)
        screen.blit(surface, screen_pos)

    def draw_rect(self, screen, color, rect):
        x, y = self.world_to_screen(rect.x, rect.y)
        pygame.draw.rect(screen, color, (x, y, rect.width, rect.height))



class GameRenderer:
    """
    This class will handle the core of the game.
    """
    running = True

    def __init__(self):
        self.screen = pygame.display.set_mode(SETTINGS.screen_size,
                                              pygame.RESIZABLE | pygame.FULLSCREEN if SETTINGS.fullscreen else 0)
        self.camera = Camera(*SETTINGS.screen_size)
        pygame.display.set_caption(f"Haunted Spot: {'Host' if ReverbManager.IS_HOST else 'Client'}")
        self.clock = pygame.time.Clock()

        from src.room import RoomManager
        import os
        self.room_manager = RoomManager()
        rooms_dir = "assets/rooms/"
        for file_name in os.listdir(rooms_dir):
            if file_name.endswith(".fdy"):
                name = file_name.replace(".fdy", "")
                rx, ry = map(int, name.split("_"))
                self.room_manager.add_room(RoomManager.load_room_from_fdy(rx, ry, file_name, scale=3.0))
        self.room_manager.build()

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
        local_player: Player = None
        if local_player is None:
            for p in ReverbManager.get_all_ro_by_type(Player):
                if p.is_owner():
                    local_player = p

        if local_player is not None:
            self.camera.follow(local_player.rect.x, local_player.rect.y)
        else:
            print_game("DIDN'T FIND LOCAL PLAYER!")

        self.screen.fill("black")
        local_player = next((p for p in ReverbManager.get_all_ro_by_type(Player) if p.is_owner()), None)
        if local_player:
            room_key = tuple(local_player.current_room.get())
            current_room = self.room_manager.rooms.get(room_key)

            if current_room:
                rooms_to_draw = set()

                for door in current_room.get_door_colliders():
                    if local_player.rect.colliderect(door.get_world_rect()):
                        neighbor_key = door.get_other_room(room_key)
                        if neighbor_key:
                            rooms_to_draw.add(neighbor_key)

                for door in current_room.get_door_colliders():
                    neighbor_key = door.get_other_room(room_key)
                    if neighbor_key and neighbor_key in self.room_manager.rooms:
                        neighbor_room = self.room_manager.rooms[neighbor_key]
                        for neighbor_door in neighbor_room.get_door_colliders():
                            if neighbor_door.get_other_room(neighbor_key) == room_key:
                                if local_player.rect.colliderect(neighbor_door.get_world_rect()):
                                    rooms_to_draw.add(neighbor_key)

                for key in rooms_to_draw:
                    self.camera.draw(self.screen, self.room_manager.rooms[key].scaled_surface, *self.room_manager.rooms[key].position)

                self.camera.draw(self.screen, current_room.scaled_surface,
                                 *current_room.position)

        for p in ReverbManager.get_all_ro_by_type(Player):
            self.camera.draw(self.screen, p.image, *p.rect.topleft)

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
