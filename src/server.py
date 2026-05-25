import socket
import sys
import threading
import time
from typing import TYPE_CHECKING

import pyreverb.reverb
from colorama.ansi import Fore, Back, Style
from pyreverb.reverb import ReverbManager, ReverbSide
from pyreverb.reverb_kernel import server_event_registry, Server

from src.config import *
from src.entities.human import Human
from src.entities.vampire import Vampire
from src.game_manager import GameManager
from src.items.heal_item import HealItemFunctionality
from src.items.statics.hide_item import build_hide_item
from src.room import ROOM_MANAGER, load_room_manager

if TYPE_CHECKING:
    from src.entities.player import Player

pyreverb.reverb.PATH_LOG = "./logs/"
SERVER_SEND_LOCK = threading.RLock()
from src.items.items import ROItem


def print_server_game(msg):
    print(f"{Back.BLUE + Fore.RED}[{Fore.RESET}SERVER GAME{Fore.RED}]{Style.RESET_ALL} {msg}")


def install_thread_safe_server_send(serv: Server):
    original_send_to = serv.send_to

    def locked_send_to(clt: socket.socket, packet_name: str, *contents):
        # PyReverb can send from event threads and the sync loop at the same time; serialize packets per server.
        with SERVER_SEND_LOCK:
            return original_send_to(clt, packet_name, *contents)

    serv.send_to = locked_send_to


class ServerParam:
    """
    List of parameters of the server.
    """
    PORT = 25565
    # This is sorted by indices so indice 1 corresponding to the character_name[1]
    is_server_running = True
    is_the_game_start = False
    host_client: socket.socket = None
    clients_ready_list = []
    players_ready_pseudos = set()
    selected_vampire_pseudo: str | None = None
    player_character_indices: dict[str, int] = {}
    player_object_uids: dict[str, str] = {}
    player_memberships: dict[str, int] = {}
    is_game_initialized = False
    is_closing_game = False
    game_manager: GameManager = None

    number_client_ready = 0


class LobbyManager:
    def __init__(self):
        """
        Manager of the lobby
        """

        self.players_pseudo = {}
        self.number_player_connected = 0

    def add_player(self, pseudo: str, sock: socket.socket):
        """
        Add a player to the lobby.
        :param pseudo: The pseudo of the player.
        :param sock: The socket of the player.
        :return: True if the player was added, False otherwise.
        """

        # Check if the socket is not already in the list of players or if the pseudo is already taken
        if sock in self.players_pseudo.values() or self.is_pseudo_taken(pseudo):
            return False
        self.players_pseudo[pseudo] = sock
        self.number_player_connected += 1
        return True

    def remove_player(self, pseudo):
        """
        Remove a player from the lobby.
        :param pseudo: The pseudo of the player to remove.
        :return: True if the player was removed, False otherwise.
        """

        if pseudo not in self.players_pseudo:
            return False

        self.players_pseudo.pop(pseudo)
        self.number_player_connected -= 1
        return True

    def get_pseudo_by_socket(self, sock: socket.socket) -> str:
        """
        Get the pseudo of a player by their socket.
        :param sock: The socket of the player.
        :return: The pseudo of the player, or None if the player is not found.
        """
        for k, v in self.players_pseudo.items():
            if sock == v:
                return k
        return None

    def change_pseudo(self, orignal_pseudo: str, new_pseudo: str):
        """
        Change the pseudo of a player.
        :param orignal_pseudo: The original pseudo of the player.
        :param new_pseudo: The new pseudo of the player.
        :return: True if the pseudo was changed, False otherwise.
        """
        sock = self.get_sock(orignal_pseudo)
        if sock is None:
            return False
        self.remove_player(orignal_pseudo)
        return self.add_player(new_pseudo, sock)

    def get_sock(self, pseudo: str) -> socket.socket:
        """
        Get the socket of a player by their pseudo.
        :return: The socket of the player, or None if the player is not found.
        """
        if pseudo not in self.players_pseudo:
            return None
        return self.players_pseudo[pseudo]

    def replace_player_socket(self, pseudo: str, sock: socket.socket) -> bool:
        if pseudo not in self.players_pseudo:
            return False
        self.players_pseudo[pseudo] = sock
        return True

    def list_players_pseudo(self) -> list[str]:
        """
        List all the pseudos of the players in the lobby.
        :return: A list of pseudos.
        """
        return list(self.players_pseudo.keys())

    def is_pseudo_taken(self, pseudo: str) -> bool:
        """
        Return if a pseudo is already taken.
        :param pseudo: The pseudo to check.
        """
        return pseudo in list(self.players_pseudo.keys())


lm = LobbyManager()


def get_character_name_for_pseudo(pseudo: str) -> str:
    character_index = ServerParam.player_character_indices.get(pseudo)
    if character_index is None:
        return pseudo or "A player"

    try:
        return HUMAN_CHARACTER_NAMES[int(character_index)].capitalize()
    except (IndexError, TypeError, ValueError):
        return pseudo or "A player"


def send_to_all_except(excluded_clt: socket.socket, event_name: str, *event_args):
    for connected_clt in list(ReverbManager.REVERB_CONNECTION.clients.values()):
        if connected_clt != excluded_clt:
            ReverbManager.REVERB_CONNECTION.send_to(connected_clt, event_name, *event_args)


def get_full_reverb_state() -> dict:
    ros = {}
    for uid, ro in list(ReverbManager.REVERB_OBJECTS.items()):
        if ro == "DESTROYED":
            continue
        ros[uid] = {
            "type": ro.type,
            "belonging_membership": ro.belonging_membership,
            "init_args": ro.init_args,
            "sync_vars": ro.get_sync_vars(
                get_value=True,
                get_only_if_changed=False,
                reset_changed_sv=False
            ),
        }
    return ros


def send_full_reverb_state_to_all():
    ros = get_full_reverb_state()
    if ros:
        ReverbManager.REVERB_CONNECTION.send_to_all("server_sync", ros)


def send_full_reverb_state_to(clt: socket.socket):
    ros = get_full_reverb_state()
    if ros:
        ReverbManager.REVERB_CONNECTION.send_to(clt, "server_sync", ros)


def send_player_connected_state(player_uid: str, is_connected: bool, excluded_clt: socket.socket = None):
    if excluded_clt is None:
        ReverbManager.REVERB_CONNECTION.send_to_all("update_reverb_object_connected", player_uid, is_connected)
    else:
        send_to_all_except(excluded_clt, "update_reverb_object_connected", player_uid, is_connected)


def send_player_connected_snapshot(clt: socket.socket):
    for player_uid in ServerParam.player_object_uids.values():
        try:
            player = ReverbManager.get_reverb_object(player_uid)
        except Exception:
            continue
        ReverbManager.REVERB_CONNECTION.send_to(
            clt,
            "update_reverb_object_connected",
            player_uid,
            getattr(player, "is_connected", True)
        )


def send_player_membership_snapshot(clt: socket.socket):
    for player_uid in ServerParam.player_object_uids.values():
        try:
            player = ReverbManager.get_reverb_object(player_uid)
        except Exception:
            continue
        ReverbManager.REVERB_CONNECTION.send_to(
            clt,
            "update_reverb_object_membership",
            player_uid,
            player.belonging_membership
        )


def close_game_for_host_disconnect():
    if ServerParam.is_closing_game:
        return

    ServerParam.is_closing_game = True
    ReverbManager.REVERB_CONNECTION.send_to_all("server_close_the_game")
    print_server_game("Host player disconnected! Closing the server!")

    def wait_for_everyone_to_close():
        timeout_at = time.time() + 5
        while len(ReverbManager.REVERB_CONNECTION.clients) != 0 and time.time() < timeout_at:
            time.sleep(1 / TICK_RATE)
        ServerParam.is_server_running = False

    threading.Thread(target=wait_for_everyone_to_close, daemon=True).start()


@server_event_registry.on_event("joining_lobby")
def on_joining_lobby(clt: socket.socket, reconnect_pseudo: str = ""):
    """
    Recv when a client is connected to the room
    """
    if ServerParam.is_the_game_start:
        on_reconnect_to_game(clt, reconnect_pseudo)
        return

    if not ServerParam.is_the_game_start:
        add_client_to_lobby(clt, is_host=False)


@server_event_registry.on_event("host_joining_lobby")
def on_host_joining_lobby(clt: socket.socket, reconnect_pseudo: str = "", admin_key: int | str = ""):
    """
    Register the launcher-created host client explicitly.
    Normal clients can connect first, but they must never become the host by arrival order.
    """
    if str(admin_key) != str(ReverbManager.ADMIN_KEY):
        ReverbManager.REVERB_CONNECTION.send_to(clt, "room_error", "Only the real host can open this lobby")
        ReverbManager.REVERB_CONNECTION.send_to(clt, "disconnect")
        return

    if ServerParam.is_the_game_start:
        on_reconnect_to_game(clt, reconnect_pseudo)
        return

    if ServerParam.host_client is not None and ServerParam.host_client != clt:
        ReverbManager.REVERB_CONNECTION.send_to(clt, "room_error", "A host is already connected")
        ReverbManager.REVERB_CONNECTION.send_to(clt, "disconnect")
        return

    ServerParam.host_client = clt
    add_client_to_lobby(clt, is_host=True)


def add_client_to_lobby(clt: socket.socket, is_host: bool):
    # Reserve one lobby slot for the real host while the host client is still connecting.
    lobby_limit = 5 if ServerParam.host_client is not None else 4
    if len(lm.list_players_pseudo()) >= lobby_limit:
        ReverbManager.REVERB_CONNECTION.send_to(clt, "room_error", "Maximum number of players has been reached")
        ReverbManager.REVERB_CONNECTION.send_to(clt, "disconnect")
        return

    # Build a unique default pseudo "Player N".
    i = 1
    while True:
        pseudo = f"Player {i}"

        i += 1
        if not lm.is_pseudo_taken(pseudo):
            break

    if not lm.add_player(pseudo, clt):
        existing_pseudo = lm.get_pseudo_by_socket(clt)
        if existing_pseudo is not None:
            ReverbManager.REVERB_CONNECTION.send_to(clt, "give_default_pseudo", existing_pseudo)
            ReverbManager.REVERB_CONNECTION.send_to_all("update_players_pseudo", lm.list_players_pseudo())
            ReverbManager.REVERB_CONNECTION.send_to_all("update_player_characters",
                                                        ServerParam.player_character_indices.copy())
            return
        print_server_game(f"The pseudo {pseudo} is already taken!")
        ReverbManager.REVERB_CONNECTION.send_to(clt, "room_error", "Could not join the lobby")
        ReverbManager.REVERB_CONNECTION.send_to(clt, "disconnect")
        return
    else:
        ServerParam.player_memberships[pseudo] = clt.getpeername()[1]
        player_role = "host" if is_host else "player"
        print_server_game(f"Add a new {player_role}: {pseudo} to {clt.getpeername()}!")

    # Send initial lobby state to everyone.
    ReverbManager.REVERB_CONNECTION.send_to(clt, "give_default_pseudo", pseudo)
    ReverbManager.REVERB_CONNECTION.send_to_all("update_players_pseudo", lm.list_players_pseudo())
    ReverbManager.REVERB_CONNECTION.send_to_all("update_player_characters", ServerParam.player_character_indices.copy())


def on_reconnect_to_game(clt: socket.socket, reconnect_pseudo: str = ""):
    # Reconnect uses the pseudo saved by the launcher to map the new socket to the old player slot.
    pseudo = str(reconnect_pseudo).strip()[:10]
    host_pseudo = lm.get_pseudo_by_socket(ServerParam.host_client)

    if not pseudo:
        ReverbManager.REVERB_CONNECTION.send_to(clt, "room_error", "The game already started")
        ReverbManager.REVERB_CONNECTION.send_to(clt, "disconnect")
        return

    if pseudo == host_pseudo:
        # A host leaving the game ends the session, so the host slot cannot be reclaimed.
        ReverbManager.REVERB_CONNECTION.send_to(clt, "room_error", "The host cannot reconnect to a closed host session")
        ReverbManager.REVERB_CONNECTION.send_to(clt, "disconnect")
        return

    if pseudo not in ServerParam.player_character_indices:
        # Only players who were already in the started game are allowed to come back.
        ReverbManager.REVERB_CONNECTION.send_to(clt, "room_error", "You cannot join a game already in progress")
        ReverbManager.REVERB_CONNECTION.send_to(clt, "disconnect")
        return

    if ServerParam.is_game_initialized and pseudo not in ServerParam.player_object_uids:
        # After objects are spawned, the server must find the existing character object to reconnect.
        ReverbManager.REVERB_CONNECTION.send_to(clt, "room_error", "Your player character was not found")
        ReverbManager.REVERB_CONNECTION.send_to(clt, "disconnect")
        return

    current_sock = lm.get_sock(pseudo)
    connected_sockets = set(ReverbManager.REVERB_CONNECTION.clients.values())
    if current_sock in connected_sockets and current_sock != clt:
        # Prevent two live clients from controlling the same saved player slot.
        ReverbManager.REVERB_CONNECTION.send_to(clt, "room_error", "This player is already connected")
        ReverbManager.REVERB_CONNECTION.send_to(clt, "disconnect")
        return

    lm.replace_player_socket(pseudo, clt)
    ServerParam.player_memberships[pseudo] = clt.getpeername()[1]

    if pseudo in ServerParam.player_object_uids:
        # Keep the same player object, but transfer network ownership to the reconnecting client.
        player_uid = ServerParam.player_object_uids[pseudo]
        player = ReverbManager.get_reverb_object(player_uid)
        player.belonging_membership = clt.getpeername()[1]
        player.is_connected = True
        ReverbManager.REVERB_CONNECTION.send_to_all(
            "update_reverb_object_membership",
            player_uid,
            player.belonging_membership
        )

    ReverbManager.REVERB_CONNECTION.send_to(clt, "give_default_pseudo", pseudo)
    ReverbManager.REVERB_CONNECTION.send_to(clt, "server_start_the_game")
    character_name = get_character_name_for_pseudo(pseudo)
    send_to_all_except(clt, "player_reconnected_notice", character_name)
    if pseudo in ServerParam.player_object_uids:
        send_player_connected_state(ServerParam.player_object_uids[pseudo], True)
    # The reconnecting client requests the full snapshot once its game loop sends game_ready.
    print_server_game(f"Reconnected player {pseudo} on {clt.getpeername()}!")


@server_event_registry.on_event("client_connection")
def on_client_connecting(clt: socket.socket, *args):
    """
    Add the client to the list of players when he connects.
    """
    if ServerParam.is_the_game_start:
        print_server_game(f"A client connected during the game: {clt.getpeername()}. Waiting for reconnect identity.")


@server_event_registry.on_event("client_disconnection")
def on_client_disconnecting(clt: socket.socket, *args):
    """
    When a client disconnects, remove him from the list of players.
    """
    if not ServerParam.is_the_game_start:  # Only when the game is not started.
        pseudo = lm.get_pseudo_by_socket(clt)
        if pseudo is None:
            return
        lm.remove_player(pseudo)
        ServerParam.player_character_indices.pop(pseudo, None)
        ServerParam.player_memberships.pop(pseudo, None)
        if ServerParam.selected_vampire_pseudo == pseudo:
            ServerParam.selected_vampire_pseudo = None
        if clt == ServerParam.host_client:
            send_to_all_except(clt, "server_stop")
            ServerParam.is_server_running = False
            print_server_game("Client defined has the host is disconnected! Closing the server!")

        if ServerParam.is_server_running:
            ReverbManager.REVERB_CONNECTION.send_to_all("update_players_pseudo", lm.list_players_pseudo())
            ReverbManager.REVERB_CONNECTION.send_to_all("update_player_characters",
                                                        ServerParam.player_character_indices.copy())
    elif ServerParam.is_server_running and ServerParam.is_the_game_start:
        if clt == ServerParam.host_client:
            close_game_for_host_disconnect()
        else:
            # In-game client disconnects are kept as inactive players so they can reconnect later.
            pseudo = lm.get_pseudo_by_socket(clt)
            if pseudo is None:
                return
            character_name = get_character_name_for_pseudo(pseudo)
            if pseudo in ServerParam.player_object_uids:
                player_uid = ServerParam.player_object_uids[pseudo]
                player = ReverbManager.get_reverb_object(player_uid)
                player.is_connected = False
                send_player_connected_state(player_uid, False, excluded_clt=clt)
            send_to_all_except(clt, "player_disconnected_notice", character_name)
            print_server_game(f"Player {pseudo} disconnected during the game. Keeping his character for reconnect.")


@server_event_registry.on_event("change_pseudo")
def on_player_change_pseudo(clt: socket.socket, pseudo: str):
    """
    When a player changes his pseudo, send a message to all players to update his pseudo.
    """
    if not ServerParam.is_the_game_start:
        # Clamp pseudo to Join/Host UI contract (max 10 chars), and reject blank names.
        pseudo = str(pseudo).strip()[:10]
        if pseudo == "":
            ReverbManager.REVERB_CONNECTION.send_to(clt, "room_error", "Pseudo cannot be empty")
            return
        if lm.is_pseudo_taken(pseudo):
            ReverbManager.REVERB_CONNECTION.send_to(clt, "room_error", f"This pseudo ({pseudo}) is already taken!")
        else:
            actual_pseudo = lm.get_pseudo_by_socket(clt)
            print_server_game(f"Change pseudo of {actual_pseudo} to {pseudo}!")
            lm.change_pseudo(actual_pseudo, pseudo)
            # Keep character selection mapped to the renamed pseudo.
            if actual_pseudo in ServerParam.player_character_indices:
                character_index = ServerParam.player_character_indices.pop(actual_pseudo)
                ServerParam.player_character_indices[pseudo] = character_index
            if actual_pseudo in ServerParam.player_memberships:
                ServerParam.player_memberships[pseudo] = ServerParam.player_memberships.pop(actual_pseudo)
            if ServerParam.selected_vampire_pseudo == actual_pseudo:
                ServerParam.selected_vampire_pseudo = pseudo
            ReverbManager.REVERB_CONNECTION.send_to_all("update_players_pseudo", lm.list_players_pseudo())
            ReverbManager.REVERB_CONNECTION.send_to_all("update_player_characters",
                                                        ServerParam.player_character_indices.copy())


@server_event_registry.on_event("set_character_selection")
def on_set_character_selection(clt: socket.socket, character_index: int):
    # Character choices are only editable before game start.
    if ServerParam.is_the_game_start:
        return

    pseudo = lm.get_pseudo_by_socket(clt)
    if pseudo is None:
        return

    # Reject duplicate character picks.
    for other_pseudo, other_character_index in ServerParam.player_character_indices.items():
        if other_pseudo != pseudo and other_character_index == int(character_index):
            return

    # Broadcast updated mapping so Join/Host pages can refresh live.
    ServerParam.player_character_indices[pseudo] = int(character_index)
    ReverbManager.REVERB_CONNECTION.send_to_all("update_player_characters", ServerParam.player_character_indices.copy())


@server_event_registry.on_event("clear_character_selection")
def on_clear_character_selection(clt: socket.socket):
    # Character choices are only editable before game start.
    if ServerParam.is_the_game_start:
        return

    pseudo = lm.get_pseudo_by_socket(clt)
    if pseudo is None:
        return

    # Broadcast updated mapping so Join/Host pages can refresh live.
    ServerParam.player_character_indices.pop(pseudo, None)
    ReverbManager.REVERB_CONNECTION.send_to_all("update_player_characters", ServerParam.player_character_indices.copy())


@server_event_registry.on_event("set_vampire_candidate")
def on_set_vampire_candidate(clt: socket.socket, pseudo: str):
    """
    Set the vampire manually (host only).
    """

    pseudo = pseudo.strip()

    host_pseudo = lm.get_pseudo_by_socket(ServerParam.host_client)
    sender_pseudo = lm.get_pseudo_by_socket(clt)

    # Only the host can select the vampire
    if sender_pseudo != host_pseudo or ServerParam.is_the_game_start:
        return

    # Validate pseudo
    if pseudo in lm.list_players_pseudo():
        ServerParam.selected_vampire_pseudo = pseudo
    else:
        ServerParam.selected_vampire_pseudo = None

    # Broadcast update to clients
    ReverbManager.REVERB_CONNECTION.send_to_all(
        "update_selected_vampire",
        ServerParam.selected_vampire_pseudo or ""
    )


@server_event_registry.on_event("start_game")
def on_start_game(clt: socket.socket):
    """
    When the host starts the game, send a message to all players to start the game.
    """

    # Find who selected vampire
    VAMPIRE_CHARACTER_INDEX = 4  # index of "vampire"

    vampires = [
        pseudo for pseudo, index in ServerParam.player_character_indices.items()
        if index == VAMPIRE_CHARACTER_INDEX
    ]

    if len(vampires) != 1:
        ReverbManager.REVERB_CONNECTION.send_to(
            clt,
            "room_error",
            "Exactly one player must select the vampire"
        )
        return


    ServerParam.selected_vampire_pseudo = vampires[0]
    print_server_game(f"Vampire selected: {ServerParam.selected_vampire_pseudo}")

    if not ServerParam.is_the_game_start:
        # Check if the client is the host
        if clt == ServerParam.host_client:
            # Host can start only when all connected players selected a character.
            connected_pseudos = lm.list_players_pseudo()
            all_selected = (
                    len(connected_pseudos) > 0
                    and all(pseudo in ServerParam.player_character_indices for pseudo in connected_pseudos)
            )
            if not all_selected:
                ReverbManager.REVERB_CONNECTION.send_to(clt, "room_error", "All players must select a character")
                return
            ServerParam.client_not_ready_dict = ReverbManager.REVERB_CONNECTION.clients.copy()
            print_server_game("Starting the game!")
            ServerParam.is_the_game_start = True
            ReverbManager.REVERB_CONNECTION.send_to_all("server_start_the_game")
        else:
            print_server_game(f"Only the host can start the game! The client {clt.getpeername()} "
                              f"(Pseudo: {lm.get_pseudo_by_socket(clt)}) tried to start the game!")
            ReverbManager.REVERB_CONNECTION.send_to(clt, "room_error", "Only the host can start the game!")


@server_event_registry.on_event("game_ready")
def on_game_ready(clt: socket.socket):
    """
    When a player is ready, add him to the list of players ready.
    """
    if ServerParam.is_game_initialized:
        # Reconnect path: send state only after the client game renderer is ready to receive it.
        send_full_reverb_state_to(clt)
        send_player_membership_snapshot(clt)
        send_player_connected_snapshot(clt)
        return

    pseudo = lm.get_pseudo_by_socket(clt)
    if pseudo and pseudo not in ServerParam.players_ready_pseudos and ServerParam.is_the_game_start:
        ServerParam.players_ready_pseudos.add(pseudo)
        ServerParam.clients_ready_list.append(clt)
        ServerParam.number_client_ready = len(ServerParam.players_ready_pseudos)
        print_server_game(f"Client {clt.getpeername()} is ready! Current players ready:"
                          f" {ServerParam.number_client_ready}/{lm.number_player_connected}")


@server_event_registry.on_event("host_close_the_game")
def on_host_close_the_game(clt: socket.socket):
    """
    When the host disconnects, close the game.
    """
    if ServerParam.host_client == clt:
        close_game_for_host_disconnect()
    else:
        print_server_game(f"Only the host can close the game! the client {clt.getpeername()} "
                          f"(Pseudo: {lm.get_pseudo_by_socket(clt)}) tried to close the game!")


def on_game_start():
    """
    Call one time at the start of the game.
    """
    print_server_game("Waiting to everyone to be ready...")
    # Wait for all players to be ready
    while not lm.number_player_connected == ServerParam.number_client_ready and ServerParam.is_server_running:
        time.sleep(1 / TICK_RATE)

    if not ServerParam.is_server_running:  # Prevent the game from starting if the host disconnects
        print_server_game("The game was closed by the host during the player game ready waiting phase!")
        return

    load_room_manager(only_rect=True)  # Only load rect, as this is the server we don't care about images


    # Spawn a test of static object
    pos = ROOM_MANAGER.get_random_pos_in_room((0, 0))
    pillar_ro = build_hide_item("assets/textures/items/pillar.png", pos.x, pos.y, (0, 0))
    ReverbManager.add_new_reverb_object(pillar_ro)

    # Spawn a player for each client
    print_server_game("Spawning players...")
    players: list["Player"] = []
    # Instantiate the player objects
    for pseudo in lm.list_players_pseudo():
        room, _ = ROOM_MANAGER.get_random_room()
        pos = ROOM_MANAGER.get_random_pos_in_room(room)
        belonging_membership = ServerParam.player_memberships[pseudo]
        print_server_game(f"Instantiating player {pseudo} at {pos}")

        is_vampire = (pseudo == ServerParam.selected_vampire_pseudo)
        print(f"DEBUG: pseudo={pseudo} | vampire={ServerParam.selected_vampire_pseudo}")

        if is_vampire:
            print_server_game(f"{pseudo} is the VAMPIRE 🧛")
            player_to_load = Vampire(
                pos=list(pos),
                current_room_key=room,
                player_character_indice=ServerParam.player_character_indices[pseudo],
                belonging_membership=belonging_membership
            )
        else:
            print_server_game(f"{pseudo} is not VAMPIRE!")

            player_to_load = Human(
                pos=list(pos),
                current_room_key=room,
                player_character_indice=ServerParam.player_character_indices[pseudo],
                belonging_membership=belonging_membership
            )

        players.append(player_to_load)
        ReverbManager.add_new_reverb_object(player_to_load)
        ServerParam.player_object_uids[pseudo] = player_to_load.uid

    # Init the game_manager
    ServerParam.game_manager = GameManager(players=players)

    # Adding on_die functions
    for human in players:
        if isinstance(human, Human):
            human.on_die.append(ServerParam.game_manager.on_human_die)
    print_server_game("Players spawned!")

    # Starting the game_manager
    ServerParam.game_manager.start()

    # Tempo to avoid a server_sync before every object had been initialiazed
    time.sleep(1)
    ServerParam.is_game_initialized = True
    print_server_game("Game init!")




if __name__ == "__main__":
    try:
        if len(sys.argv) > 1:
            ReverbManager.ADMIN_KEY = sys.argv[1]

        ReverbManager.REVERB_SIDE = ReverbSide.SERVER
        serv = Server(port=ServerParam.PORT)
        install_thread_safe_server_send(serv)
        ReverbManager.REVERB_CONNECTION = serv
        serv.start_server()

        _already_called_on_game_start = False

        while ServerParam.is_server_running:
            time.sleep(1 / TICK_RATE)
            if ServerParam.is_the_game_start: # Call that only one time
                if not _already_called_on_game_start:
                    on_game_start()
                    _already_called_on_game_start = True

                # Stop the server and so stop the game when the GameManager is shutdown
                if not ServerParam.game_manager.is_running:
                    break
            ReverbManager.server_sync()  # Sync the server with the clients
        serv.stop_server()
        ServerParam.game_manager.stop()
    except BaseException as e:
        print_server_game(f"An error occurred on the server: \n\n{e}")
        raise e
