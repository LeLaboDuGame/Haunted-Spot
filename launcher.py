import random
import socket
import subprocess
from warnings import warn

import pygame.image
from colorama.ansi import Fore, Back, Style
from pyreverb.reverb import ReverbManager, start_distant, stop_subprocess, client_event_registry, ReverbSide
from pyreverb.reverb_kernel import Client

from src.config import SETTINGS_PATH
from src.game import start_game
from src.settings import Settings, SETTINGS
from src.ui import *
from src.utils.animation import Animation, Animator

FAST_START = True  # TODO: Set that to False if you want to have the animation of the main menu

COLOR_STYLE_BTN = ("white", (0, 0, 0, 0), "grey", (0, 0, 0, 0), (50, 50, 50, 255), (0, 0, 0, 0))
COLOR_STYLE_BTN_WITH_BG = ("white", "#000a28", "lightgrey", (62, 92, 118, 255), (100, 100, 100),
                           (29, 45, 68, 255))
""" - text_color: The color text
- bg_color: The bg color
- text_hover_color: The text color when the mouse hover the btn
- bg_hover_color: The bg color when the mouse hover the btn
- text_click_color: The text color when the mouse click the btn
- bg_click_color: The bg color when the mouse click the btn"""

FONT_PATH = "assets/fonts/AmaticSC-Regular.ttf"

pygame.init()  # init pygame
pygame.display.set_caption("Haunted Spot: Launcher")  # set the title
pygame.display.set_icon(pygame.image.load("assets/textures/icons/launcher_logo.ico"))

PORT = 25565


def try_to_connect(clt: Client, try_before_timeout: int = 5):
    """
    This function tries to connect to the server. If the connection is successful, it returns True.
    :param clt: The client to connect
    :param try_before_timeout: The amount of time we try to connect before timeout
    """

    for i in range(int(try_before_timeout)):
        if clt.connect():
            print("CONNECTED TO SERVER")
            return True
    return False


@client_event_registry.on_event("server_start_the_game")
def on_server_start_the_game(clt: socket.socket):
    Launcher.is_launched = False
    Launcher.launch_the_game = True


class MainMenu(Menu):
    def __init__(self, manager: MenuManager, rect: pygame.Rect):
        super().__init__(manager)

        self.rect = rect
        self.btn_groups = pygame.sprite.Group()

        anchor = UIAnchor(Vector2(self.rect.center) - Vector2(700, 120))

        # Load the animation
        bg_frames_dir = "assets/textures/ui/main_menu_bg_frames"
        if not FAST_START:
            self.main_menu_animation = Animation(*[f"{bg_frames_dir}/frame_00{i:03}.png" for i in range(1, 300)],
                                                 frame_rate=15)
            self.main_menu_animation_rect = self.main_menu_animation.get_actual_frame().get_rect()

        BTN_SIZE = (300, 75)

        logo_path = "assets/textures/ui/haunted_spot_logo.png"  # It the thing above the buttons
        self.logo_image = pygame.image.load(logo_path)
        self.logo_image = pygame.transform.smoothscale_by(self.logo_image, 1 / 2.75)
        self.logo_rect = self.logo_image.get_rect(center=anchor.next_right_pos(90))

        self.btn_groups.add(
            UIButton(anchor.go_bottom_reset(120), BTN_SIZE, "Play", FONT_PATH, 60, *COLOR_STYLE_BTN,
                     callback_pressed=self.on_join_btn, text_align="center")
        )
        self.btn_groups.add(
            UIButton(anchor.next_low_pos(100), BTN_SIZE, "Options", FONT_PATH, 60, *COLOR_STYLE_BTN,
                     callback_pressed=self.on_options_btn, text_align="center", )
        )
        self.btn_groups.add(
            UIButton(anchor.next_low_pos(100), BTN_SIZE, "Credit", FONT_PATH, 60, *COLOR_STYLE_BTN,
                     callback_pressed=self.on_credit_btn, text_align="center")
        )
        self.btn_groups.add(
            UIButton(anchor.next_low_pos(100), BTN_SIZE, "Quit", FONT_PATH, 60, *COLOR_STYLE_BTN,
                     callback_pressed=self.on_quit_btn, text_align="center")
        )

    def on_join_btn(self):
        self.manager.set_menu("play")

    def on_options_btn(self):
        self.manager.set_menu("options")

    def on_host_btn(self):
        self.manager.set_menu("host")

    def on_credit_btn(self):
        self.manager.set_menu("credit")

    def on_quit_btn(self):
        self.manager.set_menu("quit")

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.manager.set_menu("quit")
        self.btn_groups.update(event)

    def on_opening(self):
        if not FAST_START:
            self.main_menu_animation.play()

    def on_quitting(self):
        if not FAST_START:
            self.main_menu_animation.stop()

    def draw(self, surface: pygame.Surface):
        if not FAST_START:
            surface.blit(self.main_menu_animation.get_actual_frame(), self.main_menu_animation_rect)
        else:
            surface.fill("black")
        surface.blit(self.logo_image, self.logo_rect)
        self.btn_groups.draw(surface)


class CreditMenu(Menu):
    def __init__(self, manager: MenuManager, rect: pygame.Rect):
        super().__init__(manager)

        self.rect = rect
        anchor = UIAnchor(self.rect.center - Vector2(0, 300))

        bg_image_path = "assets/textures/ui/credit_menu_background.jpg"
        self.bg_image = pygame.image.load(bg_image_path)
        self.bg_rect = self.bg_image.get_rect()

        self.btn_groups = pygame.sprite.Group()

        self.credit_text = ("- CREDIT -\n\n"
                            "# Direction:\n\n"
                            "- Marwan Yousef (Team Leader)\n"
                            "- Adrien Dumontet (Technical Director)\n"
                            "- Naomi Ivanissevich Machado Zhao (Art Director)\n"
                            "- Julien Allane-Allion (Audio Director)"
                            "- Marin Parent (Communication Director)\n"
                            "\n"
                            "# Game Design:\n\n"
                            "- Naomi Ivanissevich Machado Zhao (Lead Game Designer/UX Designer)\n"
                            "- Julien Allane-Allion (Narrative Designer)\n"
                            "\n"
                            "# Programmation:\n\n"
                            "- Adrien Dumontet (Lead Programmer)\n"
                            "- Marwan Yousef (Gameplay Programmer)\n"
                            "- Marin Parent (Web Programmer)\n"
                            "- Julien Allane-Allion (AI Programmer)\n"
                            "\n"
                            "# Art:\n\n"
                            "- Naomi Ivanissevich Machado Zhao (Lead Graphist/Animators/UI/Character Artist)\n"
                            "- Marin Parent (Web Designer)\n"
                            "- Adrien Dumontet (Technical Artist)\n"
                            "\n"
                            "# Audio:\n\n"
                            "- Julien Allane-Allion (Lead Musician/FX)\n"
                            "\n"
                            "# Narration:\n\n"
                            "- Julien Allane-Allion (Lead Narrator)\n"
                            "- Naomi Ivanissevich Machado Zhao (Helper)\n"
                            "\n"
                            "# Special Thanks:\n\n"
                            "The Nameless Squad want to thank all the people who helped us in the development of this game.\n"
                            "                                *                                \n"
                            "- Marwan Yousef for his charisma and to have inspire the Vampire character.\n"
                            "Always there for the support and thank you the help during the development of the game.\n"
                            "(Adrien: \"Thank you for the time that you spent with me debugging the code\")\n"
                            "- Naomi Ivanissevich Machado Zhao for the amazing job on the art.\n"
                            "(Adrien: \"OMG THAT IS SO GOOD !!!!!!!!! Thank you for your life advice ;)\")\n"
                            "- Marin Parent for his help on the web design and the web programming.\n"
                            "And most of all for his precious help during the entire project.\n"
                            "(Adrien: \"You are my \"Caliste\" of the Web!\")\n"
                            "- Julien Allane-Allion for his wonderful work on the music, the FX and the narration.\n"
                            "(And the ghost but if we cite everything it will be too long...)\n"
                            "(Adrien: \"Nice musics! (and good midlaner (not when you engage with 10hp))\")\n"
                            "- Adrien Dumontet for PyReverb and for successfully completing the game programming\n"
                            "\n"
                            "# Networks and Links:\n\n"
                            "Adrien Dumontet (Labo):\n"
                            "- Twitch: https://www.twitch.tv/LeLaboTTV\n"
                            "- Github: https://github.com/LeLaboDuGame\n"
                            "- LinkedIn: https://www.linkedin.com/in/adrien-dumontet-0a50a1228/\n"
                            "\n\nWe are glad to see you in our game!" + "\n" * 50 +
                            "Wow you scroll down until here !\n"
                            "You are a big big fan. Thank you!\n"
                            "This was the easter eggs (1)")

        scroll_rect = self.rect.copy()
        scroll_rect.width = 800
        scroll_rect.height = 400
        scroll_rect.center = anchor.next_low_pos(300)

        self.credit_text = UIText(self.credit_text, FONT_PATH, 40, pos=Vector2(scroll_rect.width // 2, 200),
                                  color="white",
                                  max_width=600,
                                  align="center", anchor="center")

        self.scrollable = UIScrollableZone([self.credit_text.rect],
                                           scroll_rect, bg_color=(0, 0, 0, 0), scroll_limit=(0, 6000))

        self.btn_groups.add(
            UIButton(anchor.next_xy(800, 450), (200, 75), "Go Back", FONT_PATH, 50, *COLOR_STYLE_BTN,
                     callback_pressed=self.manager.quit_menu))  # Quit btn

    def handle_event(self, event):
        super().handle_event(event)
        self.scrollable.on_event(event)

    def draw(self, surface: pygame.Surface):
        surface.blit(self.bg_image, self.bg_rect)
        self.scrollable.draw([self.credit_text], surface)
        self.btn_groups.draw(surface)

    def on_opening(self):
        self.scrollable.actual_scroll = 0


class QuitMenu(Menu):
    def __init__(self, manager, rect: pygame.Rect):
        super().__init__(manager)
        self.rect = rect

        anchor = UIAnchor(self.rect.center - Vector2(0, 300))

        self.title_text = UIText("Haunted Spot", FONT_PATH, 50, anchor.actual, align="center",
                                 anchor="center", color=(120, 6, 6))
        self.text = UIText("Are you sure that you want to quit? I'm sad...", FONT_PATH, 50, anchor.next_low_pos(300),
                           align="center", color="yellow", anchor="center")

        self.btn_groups = pygame.sprite.Group()
        self.btn_groups.add(
            UIButton(anchor.next_low_pos(300), (100, 50), "Quit", FONT_PATH, 50, *COLOR_STYLE_BTN,
                     callback_pressed=self.on_quit_btn))  # Quit btn

    def on_quit_btn(self):
        Launcher.is_launched = False

    def handle_event(self, event):
        super().handle_event(event)
        self.btn_groups.update(event)

    def draw(self, surface: pygame.Surface):
        surface.fill("black")
        self.btn_groups.draw(surface)
        self.text.draw(surface)
        self.title_text.draw(surface)


class JoinMenu(Menu):
    def __init__(self, manager, rect: pygame.Rect):
        super().__init__(manager)
        self.rect = rect

        upper_anchor = UIAnchor(Vector2(self.rect.center) - (0, 300))

        self.title_text = UIText("Haunted Spot", FONT_PATH, 60, upper_anchor.actual, align="center",
                                 anchor="center", color=(120, 6, 6))

        # LABELS
        upper_anchor.next_low_pos(75)
        self.label_ip_text = UIText("Enter IP:", FONT_PATH, 40, upper_anchor.next_left_pos(160),
                                    align="center", color="white", anchor="midleft")

        self.label_pseudo_text = UIText("Enter pseudo:", FONT_PATH, 40, upper_anchor.actual,
                                        align="center", color="white")

        # INPUT-FIELDS
        self.ip_input_field = UIInputField(FONT_PATH, 40, upper_anchor.go_bottom_reset(50), (300, 50),
                                           default_text="localhost", bg_text="Enter the IP...",
                                           confirmation_callback=self.on_change_pseudo)

        self.pseudo_input_field = UIInputField(FONT_PATH, 40, upper_anchor.actual, (300, 50),
                                               bg_text="Enter your pseudo...")

        # BTN
        self.change_pseudo_btn = UIButton(upper_anchor.next_left_pos(210), (100, 50), "Set", FONT_PATH, 50,
                                          *COLOR_STYLE_BTN_WITH_BG,
                                          callback_pressed=self.on_change_pseudo, anchor="midright")

        # PLAYERS LIST
        self.players_pseudo_text = UIText("", FONT_PATH, 40,
                                          upper_anchor.go_bottom_reset(30),
                                          align="center", color="white", anchor="midtop", line_spacing=1)

        # ERROR STATUS TEXT

        self.connecting_status_text = UIText("", FONT_PATH, 40, upper_anchor.next_low_pos(300), align="left",
                                             color="yellow", anchor="center")

        bottom_anchor = UIAnchor(Vector2(self.rect.center) + (0, 300))

        # BTN
        self.btn_groups = pygame.sprite.Group()

        self.btn_groups.add(
            UIButton(bottom_anchor.actual, (200, 75), "Go Back", FONT_PATH, 50, *COLOR_STYLE_BTN,
                     callback_pressed=self.manager.quit_menu))  # Quit btn

        self.connection_btn = UIButton(bottom_anchor.next_high_pos(80), (200, 50), "Connect", FONT_PATH, 50,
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
        self.connecting_status_text.set_text_and_color("IP Not Found: It seems that you type the wrong IP (hihihi)",
                                                       "red")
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
        Launcher.print_launcher(f"Default pseudo: {pseudo}")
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
        self.client.send("joining_lobby")
        self.connection_btn.text.set_text("Disconnect")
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
        self.connection_btn.text.set_text("Connect")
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
        surface.fill("black")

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

    def on_opening(self):
        ReverbManager.IS_HOST = False

        # Add the event to the registry
        client_event_registry.add_event(self.on_room_error, "room_error")
        client_event_registry.add_event(self.on_players_pseudo_update, "update_players_pseudo")
        client_event_registry.add_event(self.on_player_default_pseudo, "give_default_pseudo")
        client_event_registry.add_event(self.on_server_stop, "server_stop")
        client_event_registry.add_event(self.on_ip_not_found, "ip_not_found")
        client_event_registry.add_event(self.on_time_out, "connection_timeout")
        client_event_registry.add_event(self.on_connection_unreachable, "connection_refused")
        client_event_registry.add_event(self.on_connected, "connection")
        client_event_registry.add_event(self.on_disconnect_btn, "disconnect")

    def on_quitting(self):
        # Add the event to the registry
        client_event_registry.remove_event(self.on_room_error)
        client_event_registry.remove_event(self.on_players_pseudo_update)
        client_event_registry.remove_event(self.on_player_default_pseudo)
        client_event_registry.remove_event(self.on_server_stop)
        client_event_registry.remove_event(self.on_ip_not_found)
        client_event_registry.remove_event(self.on_time_out)
        client_event_registry.remove_event(self.on_connection_unreachable)
        client_event_registry.remove_event(self.on_connected)
        client_event_registry.remove_event(self.on_disconnect_btn)


class HostMenu(Menu):
    def __init__(self, manager, rect: pygame.Rect, timeout=5):
        super().__init__(manager)

        self.timeout = timeout

        self.rect = rect
        self.btn_groups = pygame.sprite.Group()

        upper_anchor = UIAnchor(Vector2(self.rect.center) - (0, 300))

        self.title_text = UIText("Haunted Spot", FONT_PATH, 60, upper_anchor.actual, align="center",
                                 anchor="center", color=(120, 6, 6))

        # LABELS
        upper_anchor.next_low_pos(75)

        self.label_pseudo_text = UIText("Enter pseudo:", FONT_PATH, 40, upper_anchor.actual,
                                        align="center", color="white")

        # INPUT-FIELDS
        self.pseudo_input_field = UIInputField(FONT_PATH, 40, upper_anchor.actual, (300, 50),
                                               bg_text="Enter your pseudo...")

        # BTN
        self.change_pseudo_btn = UIButton(upper_anchor.next_left_pos(210), (100, 50), "Set", FONT_PATH, 50,
                                          *COLOR_STYLE_BTN_WITH_BG,
                                          callback_pressed=self.on_change_pseudo)

        # PLAYERS LIST
        self.players_pseudo_text = UIText("", FONT_PATH, 40,
                                          upper_anchor.go_bottom_reset(30),
                                          align="center", color="white", anchor="midtop", line_spacing=1)

        # ERROR STATUS TEXT

        self.connecting_status_text = UIText("", FONT_PATH, 40, upper_anchor.next_low_pos(350), align="left",
                                             color="yellow", anchor="center")

        bottom_anchor = UIAnchor(Vector2(self.rect.center) + (0, 200))

        # BTN
        self.btn_groups = pygame.sprite.Group()

        self.btn_groups.add(
            UIButton(bottom_anchor.actual, (400, 50), "Start the game", FONT_PATH, 50, *COLOR_STYLE_BTN,
                     callback_pressed=self.on_start_game_btn))
        self.btn_groups.add(
            UIButton(bottom_anchor.next_low_pos(80), (200, 75), "Go Back", FONT_PATH, 50, *COLOR_STYLE_BTN,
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
        self.client.send("joining_lobby")

    def on_opening(self):
        # Add the event to the registry
        client_event_registry.add_event(self.on_room_error, "room_error")
        client_event_registry.add_event(self.on_players_pseudo_update, "update_players_pseudo")
        client_event_registry.add_event(self.on_player_default_pseudo, "give_default_pseudo")
        client_event_registry.add_event(self.on_time_out, "connection_timeout")
        client_event_registry.add_event(self.on_connection_unreachable, "connection_refused")
        client_event_registry.add_event(self.on_connected, "connection")

        # Start the server
        self.serv_process = start_distant("./src/server.py", str(random.randint(1000, 9999)))

        # threading.Thread(target=lambda : (time.sleep(0.5), self.client.connect()), daemon=True).start()
        Launcher.print_launcher(f"Trying connection n {self.timeout} time!")
        if not try_to_connect(self.client, self.timeout):
            Launcher.print_launcher("The server reach is maximum tried !")
            self.connecting_status_text.set_text_and_color("TIMEOUT: The server reach is maximum tried !", "red")
            self.connecting_status_text.set_reset_time(5)
            return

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

        # Remove all the events
        client_event_registry.remove_event(self.on_room_error)
        client_event_registry.remove_event(self.on_players_pseudo_update)
        client_event_registry.remove_event(self.on_player_default_pseudo)
        client_event_registry.remove_event(self.on_time_out)
        client_event_registry.remove_event(self.on_connection_unreachable)
        client_event_registry.remove_event(self.on_connected)

    def on_start_game_btn(self):
        if self.client.is_connected:
            Launcher.print_launcher("Starting the game...")
            self.client.send("start_game")
        else:
            Launcher.print_launcher("Server not started ! Or server crash...")
            self.connecting_status_text.set_text_and_color("The server is not open yet or it crashed!\n"
                                                           "Please wait few seconds before trying again...", "yellow")
            self.connecting_status_text.set_reset_time(5)

    def handle_event(self, event):
        super().handle_event(event)
        if event.type == pygame.QUIT and self.serv_process:
            self.on_quitting()
        self.pseudo_input_field.update(event)
        self.btn_groups.update(event)

    def draw(self, surface: pygame.Surface):
        surface.fill("black")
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

        bg_image_path = "assets/textures/ui/credit_menu_background.jpg"
        self.bg_image = pygame.image.load(bg_image_path)
        self.bg_rect = self.bg_image.get_rect()

        anchor = UIAnchor(self.rect.center - Vector2(200, 200))
        # 16:9 ratio
        self.screen_sizes = [[3840, 2160], [1920, 1080], [1280, 720], [1024, 768], [800, 600], [640, 480]]
        self.screen_size_index = self.screen_sizes.index(SETTINGS.screen_size)

        self.screen_size_btn = UIButton(anchor.actual, (200, 50), "x".join(list(map(str, SETTINGS.screen_size))),
                                        FONT_PATH,
                                        40, *COLOR_STYLE_BTN_WITH_BG, callback_pressed=self.on_screen_size_btn)

        self.fullscreen_btn = UIButton(anchor.next_low_pos(60), (200, 50),
                                       f"Fullscreen: {'Yes' if SETTINGS.fullscreen else 'No'}", FONT_PATH, 40,
                                       *COLOR_STYLE_BTN_WITH_BG, callback_pressed=self.on_fullscreen_btn)

        # Key Bind Btn
        self.up_key_btn = UIButton(anchor.next_xy(-50, 60), (90, 50), f"Up: {SETTINGS.key_binds['up'].upper()}",
                                   FONT_PATH, 40, *COLOR_STYLE_BTN_WITH_BG, callback_pressed=self.on_key_set_btn,
                                   callback_args=["up"])
        self.down_key_btn = UIButton(anchor.next_right_pos(95), (95, 50),
                                     f"Down: {SETTINGS.key_binds['down'].upper()}",
                                     FONT_PATH, 40, *COLOR_STYLE_BTN_WITH_BG,
                                     callback_pressed=self.on_key_set_btn, callback_args=["down"])
        self.left_key_btn = UIButton(anchor.next_right_pos(100), (95, 50),
                                     f"Left: {SETTINGS.key_binds['left'].upper()}",
                                     FONT_PATH, 40, *COLOR_STYLE_BTN_WITH_BG, callback_pressed=self.on_key_set_btn,
                                     callback_args=["left"])
        self.right_key_btn = UIButton(anchor.next_right_pos(100), (95, 50),
                                      f"Right: {SETTINGS.key_binds['right'].upper()}",
                                      FONT_PATH, 40, *COLOR_STYLE_BTN_WITH_BG, callback_pressed=self.on_key_set_btn,
                                      callback_args=["right"])
        self.interact_key_btn = UIButton(anchor.go_bottom_reset(60), (135, 50),
                                         f"Interact: {SETTINGS.key_binds['interact'].upper()}",
                                         FONT_PATH, 40, *COLOR_STYLE_BTN_WITH_BG, callback_pressed=self.on_key_set_btn,
                                         callback_args=["interact"])
        self.btn_groups = pygame.sprite.Group(self.fullscreen_btn, self.up_key_btn, self.down_key_btn,
                                              self.left_key_btn, self.right_key_btn, self.interact_key_btn)

        self.btn_groups = pygame.sprite.Group()
        self.btn_groups.add(self.fullscreen_btn)
        self.btn_groups.add(self.up_key_btn)
        self.btn_groups.add(self.down_key_btn)
        self.btn_groups.add(self.left_key_btn)
        self.btn_groups.add(self.right_key_btn)
        self.btn_groups.add(self.interact_key_btn)
        self.btn_groups.add(self.screen_size_btn)

        self.btn_groups.add(
            UIButton(anchor.next_low_pos(500), (200, 75), "Go Back", FONT_PATH, 50, *COLOR_STYLE_BTN,
                     callback_pressed=self.manager.quit_menu)
        )

        self.lesson_for_key: bool = False
        self.key_type_to_set: str = ""

    def on_screen_size_btn(self):
        self.screen_size_index = (self.screen_size_index + 1) % len(self.screen_sizes)
        size = self.screen_sizes[self.screen_size_index]
        size_cv = list(map(str, size))
        SETTINGS.screen_size = size
        self.screen_size_btn.text.set_text("x".join(size_cv))

    def on_key_set_btn(self, key_type):
        self.key_type_to_set = key_type
        self.lesson_for_key = True

    def on_fullscreen_btn(self):
        SETTINGS.fullscreen = not SETTINGS.fullscreen
        self.fullscreen_btn.text.set_text(f"Fullscreen: {'Yes' if SETTINGS.fullscreen else 'No'}")

    def on_quitting(self):
        SETTINGS.save_settings()

    def handle_event(self, event):
        super().handle_event(event)

        if self.lesson_for_key and event.type == pygame.KEYDOWN:
            print("lesson for key: ", pygame.key.name(event.key).upper())
            if self.key_type_to_set == "up":
                self.up_key_btn.text.set_text(f"Up: {pygame.key.name(event.key).upper()}")
                SETTINGS.key_binds["up"] = pygame.key.name(event.key)
            elif self.key_type_to_set == "down":
                self.down_key_btn.text.set_text(f"Down: {pygame.key.name(event.key).upper()}")
                SETTINGS.key_binds["down"] = pygame.key.name(event.key)
            elif self.key_type_to_set == "left":
                self.left_key_btn.text.set_text(f"Left: {pygame.key.name(event.key).upper()}")
                SETTINGS.key_binds["left"] = pygame.key.name(event.key)
            elif self.key_type_to_set == "right":
                self.right_key_btn.text.set_text(f"Right: {pygame.key.name(event.key).upper()}")
                SETTINGS.key_binds["right"] = pygame.key.name(event.key)
            elif self.key_type_to_set == "interact":
                self.interact_key_btn.text.set_text(f"Interact: {pygame.key.name(event.key).upper()}")
                SETTINGS.key_binds["interact"] = pygame.key.name(event.key)
            self.lesson_for_key = False

        self.btn_groups.update(event)

    def draw(self, surface: pygame.Surface):
        surface.blit(self.bg_image, self.bg_rect)
        self.btn_groups.draw(surface)


class PlayMenu(Menu):
    def __init__(self, manager: MenuManager, rect: pygame.Rect):
        super().__init__(manager)
        self.rect = rect
        self.manager = manager

        # TODO: Do this fucking menu .............................. I am tired... HELP ME I WANT TO DIE AND DIDN'T REVISE FOR MY FUCKING MCQ AND I DIDN'T PUSH MY PROG TD zegijukzegoùjhbzergùjoibzeg
        anchor = UIAnchor(self.rect.center + Vector2(400, -400))

        anim_folder_path = "assets/textures/characters/human-1/animation/running"  # Animation folder path
        resize_factor = 16
        self.animator: Animator = Animator(
            back=Animation(
                *[f"{anim_folder_path}/1-running-back-frame-{i}.png" for i in range(1, 5)],
                resize_factor=resize_factor),
            front=Animation(
                *[f"{anim_folder_path}/1-running-front-frame-{i}.png" for i in range(1, 5)],
                resize_factor=resize_factor),
            left=Animation(
                *[f"{anim_folder_path}/1-running-left-frame-{i}.png" for i in range(1, 5)],
                resize_factor=resize_factor),
            right=Animation(
                *[f"{anim_folder_path}/1-running-right-frame-{i}.png" for i in range(1, 5)],
                resize_factor=resize_factor))

        # BUTTON
        self.btn_groups = pygame.sprite.Group()
        self.btn_groups.add(
            UIButton(anchor.actual, (300, 100), "Join", FONT_PATH, "auto", *COLOR_STYLE_BTN_WITH_BG,
                     callback_pressed=self.on_join_btn, text_align="center")
        )
        # TITLE
        self.title_text = UIText("Join or Host", FONT_PATH, 60, anchor.next_low_pos(200), align="center",
                                 anchor="center", color=(120, 6, 6))

        # BUTTON
        self.btn_groups.add(
            UIButton(anchor.next_low_pos(200), (300, 100), "Host", FONT_PATH, "auto", *COLOR_STYLE_BTN_WITH_BG,
                     callback_pressed=self.on_host_btn, text_align="center")
        )

        self.btn_groups.add(
            UIButton(anchor.next_xy(200, 200), (150, 75), "Quit", FONT_PATH, 50, *COLOR_STYLE_BTN_WITH_BG,
                     callback_pressed=self.manager.quit_menu)
        )

    def handle_event(self, event):
        super().handle_event(event)
        self.btn_groups.update(event)

    def on_host_btn(self):
        self.manager.set_menu("host")

    def on_join_btn(self):
        self.manager.set_menu("join")

    def on_quit_btn(self):
        self.animator.stop()

    def on_opening(self):
        self.animator.stop()

    def draw(self, surface: pygame.Surface):
        surface.fill("black")

        match int(time.time()) % 4:
            case 0:
                self.animator.play("front")
            case 1:
                self.animator.play("right")
            case 2:
                self.animator.play("back")
            case 3:
                self.animator.play("left")

        surface.blit(self.animator.get_current_frame(), (self.rect.centerx - 700, self.rect.centery - 300))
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

    def loading_screen(self, screen: pygame.surface.Surface, text: str = "Loading..."):
        screen.fill("black")
        text = UIText("Loading...", FONT_PATH, 80, screen.get_rect().center, anchor="center", color="white")
        text.draw(screen)
        pygame.display.flip()

    def _main(self):
        """
        Main loop of the Launcher
        """
        Launcher.is_launched = True
        # , pygame.FULLSCREEN) TODO: Add that to make it fullscreen but for the moment just dont do it for dev
        self.screen = pygame.display.set_mode(self.screen_size)
        self.rect = self.screen.get_rect()

        # Open the loading screen
        self.loading_screen(self.screen)

        # Loading menus
        self.print_launcher("Loading menus...")
        self.menu_manager.add_menu("main", MainMenu(self.menu_manager, self.screen.get_rect()))
        self.menu_manager.add_menu("options", OptionsMenu(self.menu_manager, self.screen.get_rect()))
        self.menu_manager.add_menu("credit", CreditMenu(self.menu_manager, self.screen.get_rect()))
        self.menu_manager.add_menu("quit", QuitMenu(self.menu_manager, self.screen.get_rect()))
        self.menu_manager.add_menu("join", JoinMenu(self.menu_manager, self.screen.get_rect()))
        self.menu_manager.add_menu("host", HostMenu(self.menu_manager, self.screen.get_rect()))
        self.menu_manager.add_menu("play", PlayMenu(self.menu_manager, self.screen.get_rect()))
        self.print_launcher("Menus loaded!")

        self.menu_manager.set_default("main")
        self.menu_manager.set_menu("main")

        while Launcher.is_launched:
            for event in pygame.event.get():
                self.menu_manager.handle_event(event)
                if event.type == pygame.QUIT:
                    Launcher.is_launched = False

            self.menu_manager.update()
            self.menu_manager.draw(self.screen)

            self.clock.tick(60)
            pygame.display.flip()

        Launcher.print_launcher("Goodbye! See you later!")

        if Launcher.launch_the_game:
            self.menu_manager = None
            start_game()


launcher = Launcher()
launcher.start()
