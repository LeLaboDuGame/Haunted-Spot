import random
import socket
import subprocess
import threading
import time
from warnings import warn

import pygame.image
from colorama.ansi import Fore, Back, Style
from pyreverb.reverb import ReverbManager, start_distant, stop_subprocess, client_event_registry, ReverbSide
from pyreverb.reverb_kernel import Client
from src.game import start_game
from src.ui import *

COLOR_STYLE_BTN = ("white", (13, 19, 33, 0), "light grey", (62, 92, 118, 0), (100, 100, 100), (29, 45, 68, 0))
COLOR_STYLE_BTN_WITH_BG = ("white", (13, 19, 33, 255), "light grey", (62, 92, 118, 255), (100, 100, 100),
                           (29, 45, 68, 255))
""" - text_color: The color text
- bg_color: The bg color
- text_hover_color: The text color when the mouse hover the btn
- bg_hover_color: The bg color when the mouse hover the btn
- text_click_color: The text color when the mouse click the btn
- bg_click_color: The bg color when the mouse click the btn"""
TITLE_COLOR = 102, 21, 21
TITLE_FONT_PATH = "resources/fonts/unutterable-regular.ttf"
NORMAL_FONT_PATH = "resources/fonts/black-pixel.ttf"

pygame.init()  # init pygame
pygame.display.set_caption("Haunted Spot: Launcher")  # set the title
pygame.display.set_icon(pygame.image.load("resources/textures/icons/launcher_logo.ico"))

TEXT_FONT = pygame.font.Font(NORMAL_FONT_PATH, 40)
BIG_TEXT_FONT = pygame.font.Font(NORMAL_FONT_PATH, 45)
SMALL_TEXT_FONT = pygame.font.Font(NORMAL_FONT_PATH, 30)
BTN_FONT = pygame.font.Font(NORMAL_FONT_PATH, 50)
TITLE_FONT = pygame.font.Font(TITLE_FONT_PATH, 60)

PORT = 8080

@client_event_registry.on_event("server_start_the_game")
def on_server_start_the_game(clt: socket.socket):
    Launcher.is_launched = False
    Launcher.launch_the_game = True

def resize_center(rect: pygame.Rect, reference_rect: pygame.Rect, width: int = None, height: int = None):
    if width is None:
        width = reference_rect.width
        left = 0
    else:
        left = width / 2

    if height is None:
        height = reference_rect.height
        top = 0
    else:
        top = height / 2

    rect.update(width / reference_rect.width * left, height / reference_rect.height * top, width,
                height)
    return rect


class MainMenu(Menu):
    def __init__(self, manager: MenuManager, rect: pygame.Rect):
        super().__init__(manager)

        self.rect = rect
        self.btn_groups = pygame.sprite.Group()

        self.btn_groups.add(UIButton(self.rect.center, (200, 75), "Join", BTN_FONT, *COLOR_STYLE_BTN,
                                     callback_pressed=self.on_join_btn))  # Play btn
        self.btn_groups.add(UIButton(self.rect.center + Vector2(0, 100), (200, 75), "Host", BTN_FONT, *COLOR_STYLE_BTN,
                                     callback_pressed=self.on_host_btn))
        self.btn_groups.add(
            UIButton(self.rect.center + Vector2(0, 200), (200, 75), "Credit", BTN_FONT, *COLOR_STYLE_BTN,
                     callback_pressed=self.on_credit_btn))  # Credit btn

        self.title_text = UIText("Haunted Spot", TITLE_FONT, self.rect.center - Vector2(0, 300), align="center",
                                 anchor="center", color=(120, 6, 6))

    def on_join_btn(self):
        self.manager.set_menu("join")

    def on_host_btn(self):
        self.manager.set_menu("host")

    def on_credit_btn(self):
        self.manager.set_menu("credit")

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.manager.set_menu("quit")
        self.btn_groups.update(event)

    def draw(self, surface: pygame.Surface):
        self.title_text.draw(surface)
        self.btn_groups.draw(surface)


class CreditMenu(Menu):
    def __init__(self, manager: MenuManager, rect: pygame.Rect):
        super().__init__(manager)

        self.rect = rect

        self.btn_groups = pygame.sprite.Group()
        self.title_text = UIText("Haunted Spot", TITLE_FONT, self.rect.center - Vector2(0, 300), align="center",
                                 anchor="center", color=(120, 6, 6))
        self.btn_groups.add(
            UIButton(self.rect.center + Vector2(0, 300), (200, 75), "Go Back", BTN_FONT, *COLOR_STYLE_BTN,
                     callback_pressed=self.manager.quit_menu))  # Quit btn

        self.credit_text = ("- CREDIT -\n\n"
                            "- Adrien Dumontet (Developper/Marketing)\n"
                            "- Naomi Ivanissevich Machado Zhao (Graphist/UI/Music)\n"
                            "- Julien Allane-Allion (Music/SE/Lore)\n"
                            "- Marwan Yousef (Developper/Marketing)\n"
                            "- Marin Parent (Graphist/Lore)"
                            "\n\nWe are glad to see you in our game!" + "\n" * 50 +
                            "Wow you scroll down until here !\n"
                            "You are a big big fan. Thank you!\n"
                            "This was the easter eggs (1)")

        scroll_rect = self.rect.copy()
        scroll_rect = resize_center(scroll_rect, self.rect, 800, 400)

        self.credit_text = UIText(self.credit_text, SMALL_TEXT_FONT, pos=(scroll_rect.width // 2, 200), color="white",
                                  max_width=600,
                                  align="center", anchor="center")

        self.scrollable = UIScrollableZone([self.credit_text.rect],
                                           scroll_rect, bg_color=(0, 0, 0, 100), scroll_limit=(0, 2000))

    def handle_event(self, event):
        super().handle_event(event)
        self.scrollable.on_event(event)
        self.btn_groups.update(event)

    def draw(self, surface: pygame.Surface):
        self.scrollable.draw([self.credit_text], surface)
        self.title_text.draw(surface)
        self.btn_groups.draw(surface)


class QuitMenu(Menu):
    def __init__(self, manager, rect: pygame.Rect):
        super().__init__(manager)
        self.rect = rect
        self.title_text = UIText("Haunted Spot", TITLE_FONT, self.rect.center - Vector2(0, 300), align="center",
                                 anchor="center", color=(120, 6, 6))
        self.text = UIText("Are you sure that you want to quit? I'm sad...", TEXT_FONT, self.rect.center,
                           align="center", color="yellow", anchor="center")

        self.btn_groups = pygame.sprite.Group()
        self.btn_groups.add(
            UIButton(self.rect.center + Vector2(0, 300), (100, 50), "Quit", BTN_FONT, *COLOR_STYLE_BTN,
                     callback_pressed=self.on_quit_btn))  # Quit btn

    def on_quit_btn(self):
        Launcher.is_launched = False

    def handle_event(self, event):
        super().handle_event(event)
        self.btn_groups.update(event)

    def draw(self, surface: pygame.Surface):
        self.btn_groups.draw(surface)
        self.text.draw(surface)
        self.title_text.draw(surface)


class PlayMenu(Menu):
    def __init__(self, manager, rect: pygame.Rect):
        super().__init__(manager)

        client_event_registry.add_event(self.on_error, "room_error")
        client_event_registry.add_event(self.on_players_pseudo_update, "update_players_pseudo")
        client_event_registry.add_event(self.on_player_default_pseudo, "give_default_pseudo")
        client_event_registry.add_event(self.on_server_stop, "server_stop")

        self.rect = rect
        self.title_text = UIText("Haunted Spot", TITLE_FONT, self.rect.center - Vector2(0, 300), align="center",
                                 anchor="center", color=(120, 6, 6))
        self.players_pseudo_text = UIText("", SMALL_TEXT_FONT,
                                          self.rect.center + Vector2(0, -100),
                                          align="center", color="white", anchor="midtop", line_spacing=1)
        ip_pos = self.rect.center - Vector2(0, 200)

        self.label_ip_text = UIText("Enter IP:", SMALL_TEXT_FONT, ip_pos + Vector2(-150, 0),
                                    align="center", color="white", anchor="midleft")

        self.change_pseudo_btn = UIButton(self.rect.center + Vector2(-160, -200), (100, 50), "Set", BTN_FONT,
                                          *COLOR_STYLE_BTN_WITH_BG,
                                          callback_pressed=self.on_change_pseudo, anchor="midright")

        self.ip_input_field = UIInputField(SMALL_TEXT_FONT, ip_pos + Vector2(0, 40), (300, 50),
                                           default_text="localhost", bg_text="Enter the IP...")

        pseudo_pos = self.rect.center - Vector2(0, 200)

        self.label_pseudo_text = UIText("Enter pseudo:", SMALL_TEXT_FONT, pseudo_pos + Vector2(-150, 0),
                                        align="center", color="white", anchor="midleft")
        self.pseudo_input_field = UIInputField(SMALL_TEXT_FONT, pseudo_pos + Vector2(0, 40), (300, 50),
                                               bg_text="Enter your pseudo...")

        self.connecting_status_text = UIText("", SMALL_TEXT_FONT, self.rect.center + Vector2(0, 150), align="left",
                                             color="yellow", anchor="center")

        self.btn_groups = pygame.sprite.Group()
        self.connection_btn = UIButton(self.rect.center + Vector2(0, 200), (200, 50), "Connect", BTN_FONT,
                                       *COLOR_STYLE_BTN,
                                       callback_pressed=self.on_connect_btn)
        self.btn_groups.add(self.connection_btn)

        self.btn_groups.add(
            UIButton(self.rect.center + Vector2(0, 300), (200, 75), "Go Back", BTN_FONT, *COLOR_STYLE_BTN,
                     callback_pressed=self.manager.quit_menu))  # Quit btn

        self.client: Client = Client(port=PORT)

    def on_error(self, clt: socket.socket, error: str):
        self.connecting_status_text.set_text(error)
        self.connecting_status_text.set_reset_time(5)

    def on_players_pseudo_update(self, clt: socket.socket, pseudos: list[str]):
        self.players_pseudo_text.set_text(
            str(list((f"- {p}\n" for p in pseudos))).replace("['", "")
            .replace("', '", "").replace("']", "").replace("\\n", "\n"))

    def on_player_default_pseudo(self, clt: socket.socket, pseudo: str):
        self.pseudo_input_field.text = pseudo

    def on_quit_btn(self):
        self.manager.quit_menu()
        self.connecting_status_text.set_text("")

    def on_server_stop(self, clt: socket.socket):
        self.on_quit_serv()

    def on_change_pseudo(self):
        self.client.send("change_pseudo", self.pseudo_input_field.text)

    def on_connect_btn(self):
        self.connecting_status_text.set_color("yellow")
        self.connecting_status_text.set_text("Connecting...")

        self.client.ip = self.ip_input_field.text
        self.client.connect()

        if not self.client.is_connected:
            self.connecting_status_text.set_color("red")
            self.connecting_status_text.set_text("CONNECTION ERROR!")
            self.connecting_status_text.set_reset_time(5)
            self.btn_groups.remove(self.change_pseudo_btn)
        else:
            self.connecting_status_text.set_color("green")
            self.connecting_status_text.set_text("CONNECTED!")
            self.connecting_status_text.set_reset_time(5)
            self.client.send("joining_server")
            self.connection_btn.text = "Disconnect"
            self.connection_btn.callback_pressed = self.on_quit_serv
            self.btn_groups.add(self.change_pseudo_btn)

        ReverbManager.REVERB_SIDE = ReverbSide.CLIENT
        ReverbManager.REVERB_CONNECTION = self.client

    def on_quit_serv(self):
        if self.client.is_connected:
            self.client.disconnect()
        self.connection_btn.text = "Connect"
        self.connection_btn.callback_pressed = self.on_connect_btn

        ReverbManager.REVERB_SIDE = None
        ReverbManager.REVERB_CONNECTION = None

    def handle_event(self, event):
        super().handle_event(event)

        self.btn_groups.update(event)

        self.ip_input_field.update(event)

        self.pseudo_input_field.update(event)

    def draw(self, surface: pygame.Surface):
        self.title_text.draw(surface)
        self.btn_groups.draw(surface)

        if not self.client.is_connected:
            self.ip_input_field.draw(surface)
            self.label_ip_text.draw(surface)
        else:
            self.players_pseudo_text.draw(surface)

        self.connecting_status_text.draw(surface)


class HostMenu(Menu):
    def __init__(self, manager, rect: pygame.Rect, timeout=5):
        super().__init__(manager)

        self.timeout = timeout
        client_event_registry.add_event(self.on_error, "room_error")
        client_event_registry.add_event(self.on_players_pseudo_update, "update_players_pseudo")
        client_event_registry.add_event(self.on_player_default_pseudo, "give_default_pseudo")

        self.rect = rect
        self.btn_groups = pygame.sprite.Group()

        self.btn_groups.add(
            UIButton(self.rect.center + Vector2(-160, -200), (100, 50), "Set", BTN_FONT,
                     *COLOR_STYLE_BTN_WITH_BG,
                     callback_pressed=self.on_change_pseudo, anchor="midright"))

        self.pseudo_input_field = UIInputField(SMALL_TEXT_FONT, self.rect.center + Vector2(0, -200), (300, 50),
                                               default_text="Player ", bg_text="Enter your pseudo...",
                                               anchor="center")

        self.title_text = UIText("Haunted Spot", TITLE_FONT, self.rect.center - Vector2(0, 300), align="center",
                                 anchor="center", color=(120, 6, 6))

        self.hosting_label = UIText("You are hosting:", BIG_TEXT_FONT, self.rect.center + Vector2(0, -140),
                                    align="center", color="white", anchor="center")

        self.players_pseudo_text = UIText("", SMALL_TEXT_FONT,
                                          self.rect.center + Vector2(0, -100),
                                          align="center", color="white", anchor="midtop", line_spacing=1)

        self.error_text = UIText("", SMALL_TEXT_FONT, self.rect.midbottom + Vector2(0, -100),
                                 align="center", color="red", anchor="center")

        self.btn_groups.add(
            UIButton(self.rect.center + Vector2(0, 150), (400, 50), "Start the game", BTN_FONT, *COLOR_STYLE_BTN,
                     callback_pressed=self.on_start_game_btn))

        self.btn_groups.add(
            UIButton(self.rect.center + Vector2(0, 300), (200, 75), "Go Back", BTN_FONT, *COLOR_STYLE_BTN,
                     callback_pressed=self.manager.quit_menu))  # Quit btn

        self.client = Client(port=PORT)

        self.serv_process = None

    def on_change_pseudo(self):
        self.client.send("change_pseudo", self.pseudo_input_field.text)

    def on_error(self, clt: socket.socket, error: str):
        self.error_text.set_color("red")
        self.error_text.set_text(error)
        self.error_text.set_reset_time(5)

    def on_players_pseudo_update(self, clt: socket.socket, pseudos: list[str]):
        print(list((f"- {p}\n" for p in pseudos)))
        self.players_pseudo_text.set_text(
            str(list((f"- {p}\n" for p in pseudos))).replace("['", "")
            .replace("', '", "").replace("']", "").replace("\\n", "\n"))

    def on_player_default_pseudo(self, clt: socket.socket, pseudo: str):
        self.pseudo_input_field.text = pseudo

    def on_quit_btn(self):
        self.manager.quit_menu()

    def on_opening(self):
        ReverbManager.IS_HOST = True
        self.serv_process = start_distant("./src/server.py", str(random.randint(1000, 9999)))

        def wait_the_connection():
            time.sleep(0.5)
            self.client.connect()
            self.client.send("joining_server")
            if self.client.is_connected:
                self.error_text.set_color("green")
                self.error_text.set_text("CONNECTED!")
                self.error_text.set_reset_time(5)

            else:
                self.error_text.set_color("red")
                self.error_text.set_text("CONNECTION ERROR! (go back and click on the host btn again)")
                self.error_text.set_reset_time(5)

        ReverbManager.REVERB_SIDE = ReverbSide.CLIENT
        ReverbManager.REVERB_CONNECTION = self.client

        # wait 1 sec into a thread to avoid the main thread to freez
        threading.Thread(target=wait_the_connection).start()

    def on_quitting(self):
        ReverbManager.IS_HOST = False
        self.client.disconnect()
        try:
            self.serv_process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            warn("THE SERVER FAILED TO EXIT ON HIS OWN! KILLING THE SERVER...")
            stop_subprocess(self.serv_process)

        self.serv_process = None
        self.error_text.set_text("")
        self.pseudo_input_field.text = "Player 0"
        self.players_pseudo_text.set_text("")

        ReverbManager.REVERB_SIDE = None
        ReverbManager.REVERB_CONNECTION = None

    def on_start_game_btn(self):
        print("Starting the game...")
        self.client.send("start_game")


    def handle_event(self, event):
        super().handle_event(event)
        if event.type == pygame.QUIT and self.serv_process:
            self.on_quitting()
        self.pseudo_input_field.update(event)
        self.btn_groups.update(event)

    def draw(self, surface: pygame.Surface):
        self.hosting_label.draw(surface)
        self.title_text.draw(surface)
        self.players_pseudo_text.draw(surface)
        self.btn_groups.draw(surface)
        self.pseudo_input_field.draw(surface)
        self.players_pseudo_text.draw(surface)
        self.error_text.draw(surface)


class Launcher:
    is_launched = False
    launch_the_game = False
    def __init__(self, screen_size=(1280, 720)):
        self.screen_size = screen_size
        self.clock = pygame.time.Clock()
        self.screen: pygame.Surface = None
        self.rect = None
        self.color_style = None

        self.menu_manager = MenuManager()

        Launcher.print_launcher("Launcher is init!")

    @staticmethod
    def print_launcher(msg):
        """
        - Print a message with the Launcher style
        :param msg: The message
        """
        print(f"{Back.LIGHTMAGENTA_EX + Fore.RED}[{Fore.RESET}LAUNCHER{Fore.RED}]{Style.RESET_ALL} {msg}")

    def start(self):
        """
        Call to start the Launcher
        """
        self._main()

    def _main(self):
        """
        Main loop of the Launcher
        """
        Launcher.is_launched = True

        self.screen = pygame.display.set_mode(self.screen_size)
        self.rect = self.screen.get_rect()

        self.menu_manager.add_menu("main", MainMenu(self.menu_manager, self.screen.get_rect()))
        self.menu_manager.add_menu("credit", CreditMenu(self.menu_manager, self.screen.get_rect()))
        self.menu_manager.add_menu("quit", QuitMenu(self.menu_manager, self.screen.get_rect()))
        self.menu_manager.add_menu("join", PlayMenu(self.menu_manager, self.screen.get_rect()))
        self.menu_manager.add_menu("host", HostMenu(self.menu_manager, self.screen.get_rect()))

        self.menu_manager.set_default("main")
        self.menu_manager.set_menu("main")

        while Launcher.is_launched:
            for event in pygame.event.get():
                self.menu_manager.handle_event(event)
                if event.type == pygame.QUIT:
                    Launcher.is_launched = False

            self.screen.fill("black")
            image_bg = pygame.transform.scale(pygame.image.load("resources/textures/ui/main_menu_background"),
                                              self.screen_size)
            self.screen.blit(image_bg, image_bg.get_rect())

            self.menu_manager.update()
            self.menu_manager.draw(self.screen)

            self.clock.tick(60)
            pygame.display.flip()
        pygame.quit()
        Launcher.print_launcher("Goodbye! See you later!")

        if Launcher.launch_the_game:
            threading.Thread(target=start_game).start()
            print("OK")
            time.sleep(1)


launcher = Launcher()
launcher.start()
