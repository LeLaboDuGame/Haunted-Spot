import random
import socket
import subprocess
import threading
import time
from warnings import warn
from pathlib import Path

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
TITLE_FONT_PATH = "assets/fonts/AmaticSC-Regular.ttf"
NORMAL_FONT_PATH = "assets/fonts/AmaticSC-Regular.ttf"
AMATIC_FONT_PATH = "assets/fonts/AmaticSC-Regular.ttf"


pygame.init()  # init pygame
pygame.display.set_caption("Haunted Spot: Launcher")  # set the title
pygame.display.set_icon(pygame.image.load("assets/textures/icons/launcher_logo.ico"))

TEXT_FONT = pygame.font.Font(NORMAL_FONT_PATH, 40)
BIG_TEXT_FONT = pygame.font.Font(NORMAL_FONT_PATH, 45)
SMALL_TEXT_FONT = pygame.font.Font(NORMAL_FONT_PATH, 30)
BTN_FONT = pygame.font.Font(NORMAL_FONT_PATH, 50)
TITLE_FONT = pygame.font.Font(TITLE_FONT_PATH, 60)

MAINMENU_BTN_FONT = pygame.font.Font(AMATIC_FONT_PATH, 60)  # adjust size if needed

PORT = 62626

def load_ui_logo(path: str, size: tuple[int, int]) -> pygame.Surface:
    img = pygame.image.load(path).convert_alpha()
    return pygame.transform.smoothscale(img, size)

def _load_title_image(rect: pygame.Rect) -> tuple[pygame.Surface, pygame.Rect]:
    """
    Loads the launcher title image (used instead of the 'Haunted Spot' text titles).
    Falls back to rendered text if the image is missing.
    """
    logo_path = Path("assets/textures/ui/haunted_spot_logo.png")
    try:
        if not logo_path.exists():
            raise FileNotFoundError(f"Missing logo file: {logo_path}")

        img = pygame.image.load(str(logo_path)).convert_alpha()

        max_w = int(rect.width * 0.45)
        if img.get_width() > max_w:
            scale = max_w / img.get_width()
            img = pygame.transform.smoothscale(
                img, (int(img.get_width() * scale), int(img.get_height() * scale))
            )

        img_rect = img.get_rect(midtop=(rect.centerx, 40))
        return img, img_rect
    except Exception:
        try:
            font = pygame.font.Font(AMATIC_FONT_PATH, 96)
        except Exception:
            font = pygame.font.SysFont(None, 96)

        fallback = font.render("Haunted Spot", True, (240, 240, 240))
        fallback_rect = fallback.get_rect(midtop=(rect.centerx, 40))
        return fallback, fallback_rect

@client_event_registry.on_event("server_start_the_game")
def on_server_start_the_game(clt: socket.socket):
    Launcher.is_launched = False
    Launcher.launch_the_game = True

class MainMenu(Menu):
    def __init__(self, manager: MenuManager, rect: pygame.Rect):
        super().__init__(manager)

        self.rect = rect
        self.btn_groups = pygame.sprite.Group()

        anchor = UIAnchor(Vector2(self.rect.center) - Vector2(700, -30))

        BTN_SIZE = (300, 75)
        PAD = 60

        self.btn_groups.add(
            UIButton(anchor.actual, BTN_SIZE, "Start Game", MAINMENU_BTN_FONT, *COLOR_STYLE_BTN,
                     callback_pressed=self.on_join_btn, text_align="left", text_padding=PAD)
        )
        self.btn_groups.add(
            UIButton(anchor.next_low_pos(100), BTN_SIZE, "Options", MAINMENU_BTN_FONT, *COLOR_STYLE_BTN,
                     callback_pressed=self.on_options_btn, text_align="left", text_padding=PAD)
        )
        self.btn_groups.add(
            UIButton(anchor.next_low_pos(100), BTN_SIZE, "Credit", MAINMENU_BTN_FONT, *COLOR_STYLE_BTN,
                     callback_pressed=self.on_credit_btn, text_align="left", text_padding=PAD)
        )
        self.btn_groups.add(
            UIButton(anchor.next_low_pos(100), BTN_SIZE, "Quit", MAINMENU_BTN_FONT, *COLOR_STYLE_BTN,
                     callback_pressed=self.on_quit_btn, text_align="left", text_padding=PAD)
        )

        # Always define logo_image/logo_rect so draw() can't crash.
        # Try to load an image; if it fails, render a text fallback.
        self.logo_image = None
        self.logo_rect = None

        logo_path = Path("assets/textures/ui/haunted_spot_logo.png")
        try:
            if logo_path.exists():
                img = pygame.image.load(str(logo_path)).convert_alpha()
                max_w = int(self.rect.width * 0.30)
                if img.get_width() > max_w:
                    scale = max_w / img.get_width()
                    img = pygame.transform.smoothscale(
                        img, (int(img.get_width() * scale), int(img.get_height() * scale))
                    )
                self.logo_image = img
            else:
                raise FileNotFoundError(f"Missing logo file: {logo_path}")
        except Exception:
            try:
                font = pygame.font.Font(MAINMENU_BTN_FONT, 96)
            except Exception:
                font = pygame.font.SysFont(None, 96)
            self.logo_image = font.render("Haunted Spot", True, (240, 240, 240))

        self.logo_rect = self.logo_image.get_rect(midtop=(self.rect.centerx -600, 420))

    def on_join_btn(self):
        self.manager.set_menu("Start Game")

    def on_options_btn(self):
        self.manager.set_menu("options")

    def on_credit_btn(self):
        self.manager.set_menu("credit")

    def on_quit_btn(self):
        self.manager.set_menu("quit")

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.manager.set_menu("quit")
        self.btn_groups.update(event)

    def draw(self, surface: pygame.Surface):
        surface.blit(self.logo_image, self.logo_rect)
        self.btn_groups.draw(surface)


class CreditMenu(Menu):
    def __init__(self, manager: MenuManager, rect: pygame.Rect):
        super().__init__(manager)

        self.rect = rect

        anchor = UIAnchor(self.rect.center - Vector2(0, 300))

        self.btn_groups = pygame.sprite.Group()
        self.title_text = UIText("Haunted Spot", TITLE_FONT, anchor.actual, align="center",
                                 anchor="center", color=(120, 6, 6))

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
        scroll_rect.width = 800
        scroll_rect.height = 400
        scroll_rect.center = anchor.next_low_pos(300)

        self.credit_text = UIText(self.credit_text, SMALL_TEXT_FONT, pos=Vector2(scroll_rect.width // 2, 200), color="white",
                                  max_width=600,
                                  align="center", anchor="center")

        self.scrollable = UIScrollableZone([self.credit_text.rect],
                                           scroll_rect, bg_color=(0, 0, 0, 100), scroll_limit=(0, 2000))

        self.btn_groups.add(
            UIButton(anchor.next_low_pos(300), (200, 75), "Go Back", BTN_FONT, *COLOR_STYLE_BTN,
                     callback_pressed=self.manager.quit_menu))  # Quit btn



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

        anchor = UIAnchor(self.rect.center - Vector2(0, 300))

        self.title_text = UIText("Haunted Spot", TITLE_FONT, anchor.actual , align="center",
                                 anchor="center", color=(120, 6, 6))
        self.text = UIText("Are you sure that you want to quit? I'm sad...", TEXT_FONT, anchor.next_low_pos(300),
                           align="center", color="yellow", anchor="center")

        self.btn_groups = pygame.sprite.Group()
        self.btn_groups.add(
            UIButton(anchor.next_low_pos(300), (100, 50), "Quit", BTN_FONT, *COLOR_STYLE_BTN,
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

        client_event_registry.add_event(self.on_room_error, "room_error")
        client_event_registry.add_event(self.on_players_pseudo_update, "update_players_pseudo")
        client_event_registry.add_event(self.on_player_default_pseudo, "give_default_pseudo")
        client_event_registry.add_event(self.on_server_stop, "server_stop")
        client_event_registry.add_event(self.on_ip_not_found, "ip_not_found")
        client_event_registry.add_event(self.on_time_out, "connection_timeout")
        client_event_registry.add_event(self.on_connection_unreachable, "connection_refused")
        client_event_registry.add_event(self.on_connected, "connection")

        # TODO: Problem with the fact that even if the ip input field is not draw we can write as he was active.
        # TODO: The button connect never change to "disconect"
        # TODO: When we click on Go Back btn we dont disconnect the client if we were connected.
        # TODO: When the Host close the server, we dont disconnect the client

        self.rect = rect

        upper_anchor = UIAnchor(Vector2(self.rect.center) - (0, 300))

        self.title_text = UIText("Haunted Spot", TITLE_FONT, upper_anchor.actual, align="center",
                                 anchor="center", color=(120, 6, 6))

        # LABELS
        upper_anchor.next_low_pos(75)
        self.label_ip_text = UIText("Enter IP:", SMALL_TEXT_FONT,  upper_anchor.next_left_pos(160),
                                    align="center", color="white", anchor="midleft")

        self.label_pseudo_text = UIText("Enter pseudo:", SMALL_TEXT_FONT, upper_anchor.actual,
                                        align="center", color="white")

        # INPUT-FIELDS
        self.ip_input_field = UIInputField(SMALL_TEXT_FONT, upper_anchor.go_bottom_reset(50), (300, 50),
                                           default_text="localhost", bg_text="Enter the IP...", confirmation_callback=self.on_change_pseudo)


        self.pseudo_input_field = UIInputField(SMALL_TEXT_FONT, upper_anchor.actual, (300, 50),
                                               bg_text="Enter your pseudo...")

        # BTN
        self.change_pseudo_btn = UIButton(upper_anchor.next_left_pos(210), (100, 50), "Set", BTN_FONT,
                                          *COLOR_STYLE_BTN_WITH_BG,
                                          callback_pressed=self.on_change_pseudo, anchor="midright")

        # PLAYERS LIST
        self.players_pseudo_text = UIText("", SMALL_TEXT_FONT,
                                          upper_anchor.go_bottom_reset(30),
                                          align="center", color="white", anchor="midtop", line_spacing=1)

        # ERROR STATUS TEXT

        self.connecting_status_text = UIText("", SMALL_TEXT_FONT, upper_anchor.next_low_pos(300), align="left",
                                             color="yellow", anchor="center")

        bottom_anchor = UIAnchor(Vector2(self.rect.center) + (0, 300))

        # BTN
        self.btn_groups = pygame.sprite.Group()

        self.btn_groups.add(
            UIButton(bottom_anchor.actual, (200, 75), "Go Back", BTN_FONT, *COLOR_STYLE_BTN,
                     callback_pressed=self.manager.quit_menu))  # Quit btn


        self.connection_btn = UIButton(bottom_anchor.next_high_pos(80), (200, 50), "Connect", BTN_FONT,
                                       *COLOR_STYLE_BTN,
                                       callback_pressed=self.on_connect_btn)
        self.btn_groups.add(self.connection_btn)



        self.client: Client = Client(port=PORT)

    def on_time_out(self, clt):
        self.connecting_status_text.set_text_and_color("Connection TimeOut: Timeout ! Please try later...", "red")
        self.connecting_status_text.set_reset_time(5)
        self.btn_groups.remove(self.change_pseudo_btn)

    def on_connection_unreachable(self, clt):
        self.connecting_status_text.set_text_and_color("Server Unreachable: The server wasn't found!", "red")
        self.connecting_status_text.set_reset_time(5)
        self.btn_groups.remove(self.change_pseudo_btn)

    def on_ip_not_found(self, clt):
        self.connecting_status_text.set_text_and_color("IP Not Found: It seems that you type the wrong IP (hihihi)", "red")
        self.connecting_status_text.set_reset_time(5)
        self.btn_groups.remove(self.change_pseudo_btn)

    def on_room_error(self, clt: socket.socket, error: str):
        self.connecting_status_text.set_text(error)
        self.connecting_status_text.set_reset_time(5)

    def on_players_pseudo_update(self, clt: socket.socket, pseudos: list[str]):
        self.players_pseudo_text.set_text(
            str(list((f"- {p}\n" for p in pseudos))).replace("['", "")
            .replace("', '", "").replace("']", "").replace("\\n", "\n"))

    def on_player_default_pseudo(self, clt: socket.socket, pseudo: str):
        self.pseudo_input_field.text = pseudo

    def on_quit_btn(self):
        self.on_disconnect_btn()
        self.connecting_status_text.set_text("")
        self.manager.quit_menu()


    def on_server_stop(self, clt: socket.socket):
        self.on_disconnect_btn()

    def on_change_pseudo(self):
        self.client.send("change_pseudo", self.pseudo_input_field.text)

    def on_connected(self, clt):
        self.connecting_status_text.set_text_and_color("CONNECTED!", "green")
        self.connecting_status_text.set_reset_time(5)
        self.client.send("joining_server")
        self.connection_btn.text = "Disconnect"
        self.connection_btn.callback_pressed = self.on_disconnect_btn
        self.btn_groups.add(self.change_pseudo_btn)
        ReverbManager.REVERB_SIDE = ReverbSide.CLIENT
        ReverbManager.REVERB_CONNECTION = self.client

    def on_connect_btn(self):
        self.connecting_status_text.set_text_and_color("Connecting...", "yellow")

        self.client.ip = self.ip_input_field.text
        self.client.connect()

    def on_disconnect_btn(self):
        if self.client.is_connected:
            self.client.disconnect()
        self.connection_btn.text = "Connect"
        self.connection_btn.callback_pressed = self.on_connect_btn
        self.btn_groups.remove(self.change_pseudo_btn)

        ReverbManager.REVERB_SIDE = None
        ReverbManager.REVERB_CONNECTION = None

    def handle_event(self, event):
        super().handle_event(event)

        self.btn_groups.update(event)
        if not self.client.is_connected:
            self.ip_input_field.update(event)
        else:
            self.pseudo_input_field.update(event)

    def draw(self, surface: pygame.Surface):
        self.title_text.draw(surface)
        self.btn_groups.draw(surface)

        if not self.client.is_connected:
            self.ip_input_field.draw(surface)
            self.label_ip_text.draw(surface)
        else:
            self.label_pseudo_text.draw(surface)
            self.pseudo_input_field.draw(surface)
            self.players_pseudo_text.draw(surface)

        self.connecting_status_text.draw(surface)


class HostMenu(Menu):
    # ... existing code ...

    def on_opening(self):
        self.serv_process = start_distant("./src/server.py", str(PORT))

        threading.Thread(target=lambda: (time.sleep(0.5), self.client.connect()), daemon=True).start()

class HostMenu(Menu):
    def __init__(self, manager, rect: pygame.Rect, timeout=5):
        super().__init__(manager)

        self.timeout = timeout
        client_event_registry.add_event(self.on_room_error, "room_error")
        client_event_registry.add_event(self.on_players_pseudo_update, "update_players_pseudo")
        client_event_registry.add_event(self.on_player_default_pseudo, "give_default_pseudo")
        client_event_registry.add_event(self.on_time_out, "connection_timeout")
        client_event_registry.add_event(self.on_connection_unreachable, "connection_refused")
        client_event_registry.add_event(self.on_connected, "connection")

        self.rect = rect
        self.btn_groups = pygame.sprite.Group()

        upper_anchor = UIAnchor(Vector2(self.rect.center) - (0, 300))

        self.title_text = UIText("Haunted Spot", TITLE_FONT, upper_anchor.actual, align="center",
                                 anchor="center", color=(120, 6, 6))

        # LABELS
        upper_anchor.next_low_pos(75)

        self.label_pseudo_text = UIText("Enter pseudo:", SMALL_TEXT_FONT, upper_anchor.actual,
                                        align="center", color="white")

        # INPUT-FIELDS
        self.pseudo_input_field = UIInputField(SMALL_TEXT_FONT, upper_anchor.actual, (300, 50),
                                               bg_text="Enter your pseudo...")

        # BTN
        self.change_pseudo_btn = UIButton(upper_anchor.next_left_pos(210), (100, 50), "Set", BTN_FONT,
                                          *COLOR_STYLE_BTN_WITH_BG,
                                          callback_pressed=self.on_change_pseudo)

        # PLAYERS LIST
        self.players_pseudo_text = UIText("", SMALL_TEXT_FONT,
                                          upper_anchor.go_bottom_reset(30),
                                          align="center", color="white", anchor="midtop", line_spacing=1)

        # ERROR STATUS TEXT

        self.connecting_status_text = UIText("", SMALL_TEXT_FONT, upper_anchor.next_low_pos(350), align="left",
                                             color="yellow", anchor="center")

        bottom_anchor = UIAnchor(Vector2(self.rect.center) + (0, 200))

        # BTN
        self.btn_groups = pygame.sprite.Group()

        self.btn_groups.add(
            UIButton(bottom_anchor.actual, (400, 50), "Start the game", BTN_FONT, *COLOR_STYLE_BTN,
                     callback_pressed=self.on_start_game_btn))
        self.btn_groups.add(
            UIButton(bottom_anchor.next_low_pos(80), (200, 75), "Go Back", BTN_FONT, *COLOR_STYLE_BTN,
                     callback_pressed=self.manager.quit_menu))  # Quit btn



        self.client = Client(port=PORT)

        self.serv_process = None

    def on_change_pseudo(self):
        self.client.send("change_pseudo", self.pseudo_input_field.text)

    def on_room_error(self, clt: socket.socket, error: str):
        self.connecting_status_text.set_text_and_color(error, "red")
        self.connecting_status_text.set_reset_time(5)

    def on_players_pseudo_update(self, clt: socket.socket, pseudos: list[str]):
        self.players_pseudo_text.set_text(
            str(list((f"- {p}\n" for p in pseudos))).replace("['", "")
            .replace("', '", "").replace("']", "").replace("\\n", "\n"))

    def on_player_default_pseudo(self, clt: socket.socket, pseudo: str):
        self.pseudo_input_field.text = pseudo

    def on_quit_btn(self):
        self.manager.quit_menu()

    def on_time_out(self, clt):
        self.connecting_status_text.set_text_and_color("Connection TimeOut: Go back and restart the server!", "red")
        self.connecting_status_text.set_reset_time(5)
        self.btn_groups.remove(self.change_pseudo_btn)

    def on_connection_unreachable(self, clt):
        self.connecting_status_text.set_text_and_color("Server Unreachable: Go back and restart the server!", "red")
        self.connecting_status_text.set_reset_time(5)
        self.btn_groups.remove(self.change_pseudo_btn)

    def on_connected(self, clt):
        self.connecting_status_text.set_text_and_color("CONNECTED!", "green")
        self.connecting_status_text.set_reset_time(5)
        self.btn_groups.add(self.change_pseudo_btn)
        ReverbManager.IS_HOST = True
        ReverbManager.REVERB_SIDE = ReverbSide.CLIENT
        ReverbManager.REVERB_CONNECTION = self.client
        self.client.send("joining_server")

    def on_opening(self):
        self.serv_process = start_distant("./src/server.py", str(random.randint(1000, 9999)))

        threading.Thread(target=lambda : (time.sleep(0.5), self.client.connect()), daemon=True).start()



    def on_quitting(self):
        ReverbManager.IS_HOST = False
        self.client.disconnect()
        try:
            self.serv_process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            warn("THE SERVER FAILED TO EXIT ON HIS OWN! KILLING THE SERVER...")
            stop_subprocess(self.serv_process)

        self.serv_process = None
        self.connecting_status_text.set_text("")
        self.pseudo_input_field.text = "Player 0"
        self.players_pseudo_text.set_text("")

        ReverbManager.REVERB_SIDE = None
        ReverbManager.REVERB_CONNECTION = None

    def on_start_game_btn(self):
        if self.client.is_connected:
            print("Starting the game...")
            self.client.send("start_game")
        else:
            print("Server not started ! Or server crash...")
            self.connecting_status_text.set_text_and_color("The server is not open yet or it crashed!\n"
                                                 "Please wait few seconds before trying again...", "yellow")
            self.connecting_status_text.reset_time(5)

    def handle_event(self, event):
        super().handle_event(event)
        if event.type == pygame.QUIT and self.serv_process:
            self.on_quitting()
        self.pseudo_input_field.update(event)
        self.btn_groups.update(event)

    def draw(self, surface: pygame.Surface):
        self.title_text.draw(surface)
        self.players_pseudo_text.draw(surface)
        self.btn_groups.draw(surface)
        self.pseudo_input_field.draw(surface)
        self.players_pseudo_text.draw(surface)
        self.connecting_status_text.draw(surface)

class OptionsMenu(Menu):
    def __init__(self, manager: MenuManager, rect: pygame.Rect):
        super().__init__(manager)
        self.rect = rect

        anchor = UIAnchor(self.rect.center - Vector2(0, 300))

        self.title_text = UIText("Options", TITLE_FONT, anchor.actual, align="center",
                                 anchor="center", color=(120, 6, 6))

        self.btn_groups = pygame.sprite.Group()
        self.btn_groups.add(
            UIButton(anchor.next_low_pos(500), (200, 75), "Go Back", BTN_FONT, *COLOR_STYLE_BTN,
                     callback_pressed=self.manager.quit_menu)
        )

    def handle_event(self, event):
        super().handle_event(event)
        self.btn_groups.update(event)

    def draw(self, surface: pygame.Surface):
        self.title_text.draw(surface)
        self.btn_groups.draw(surface)

class Launcher:
    is_launched = False
    launch_the_game = False
    def __init__(self, screen_size=(1920, 1080)):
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

        self.screen = pygame.display.set_mode(self.screen_size, pygame.FULLSCREEN)
        self.rect = self.screen.get_rect()

        self.menu_manager.add_menu("main", MainMenu(self.menu_manager, self.screen.get_rect()))
        self.menu_manager.add_menu("options", OptionsMenu(self.menu_manager, self.screen.get_rect()))
        self.menu_manager.add_menu("credit", CreditMenu(self.menu_manager, self.screen.get_rect()))
        self.menu_manager.add_menu("quit", QuitMenu(self.menu_manager, self.screen.get_rect()))
        self.menu_manager.add_menu("join", PlayMenu(self.menu_manager, self.screen.get_rect()))
        self.menu_manager.add_menu("host", HostMenu(self.menu_manager, self.screen.get_rect()))

        self.menu_manager.set_default("main")
        self.menu_manager.set_menu("main")

        bg_frames_dir = Path("assets/textures/ui/main_menu_bg_frames")
        bg_frame_paths = sorted(bg_frames_dir.glob("frame_*.png"))

        main_menu_frames: list[pygame.Surface] = []
        for p in bg_frame_paths:
            frame = pygame.image.load(str(p)).convert()
            frame = pygame.transform.scale(frame, self.screen_size)
            main_menu_frames.append(frame)

        video_fps = 30
        frame_ms = int(1000 / video_fps)
        next_frame_switch_ms = pygame.time.get_ticks()
        frame_index = 0

        static_bg = pygame.transform.scale(
            pygame.image.load("assets/textures/ui/credit_menu_background.jpg").convert(),
            self.screen_size
        )

        while Launcher.is_launched:
            for event in pygame.event.get():
                self.menu_manager.handle_event(event)
                if event.type == pygame.QUIT:
                    Launcher.is_launched = False

            self.screen.fill("black")

            if self.menu_manager.current_name == "main" and main_menu_frames:
                now = pygame.time.get_ticks()
                if now >= next_frame_switch_ms:
                    frame_index = (frame_index + 1) % len(main_menu_frames)
                    next_frame_switch_ms = now + frame_ms
                self.screen.blit(main_menu_frames[frame_index], (0, 0))
            else:
                self.screen.blit(static_bg, (0, 0))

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
