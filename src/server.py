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
from src.items.statics.hide_item import build_hide_item
from src.room import ROOM_MANAGER, load_room_manager
from src.items.stairs import StairsROItem
from src.items.saltcellar_item import SaltROItem
from src.utils.sync_lock import install_thread_safe_sync_vars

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
    player_memberships: dict[str, int] = {}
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


def send_to_all_except(excluded_clt: socket.socket, event_name: str, *event_args):
    for connected_clt in list(ReverbManager.REVERB_CONNECTION.clients.values()):
        if connected_clt != excluded_clt:
            ReverbManager.REVERB_CONNECTION.send_to(connected_clt, event_name, *event_args)


def close_game_for_session_disconnect():
    if ServerParam.is_closing_game:
        return

    ServerParam.is_closing_game = True
    # A confirmed in-game disconnect ends the session for every connected player.
    ReverbManager.REVERB_CONNECTION.send_to_all("server_close_the_game")
    print_server_game("A player closed the session. Closing the server!")

    def wait_for_everyone_to_close():
        timeout_at = time.time() + 5
        while len(ReverbManager.REVERB_CONNECTION.clients) != 0 and time.time() < timeout_at:
            time.sleep(1 / TICK_RATE)
        ServerParam.is_server_running = False

    threading.Thread(target=wait_for_everyone_to_close, daemon=True).start()


@server_event_registry.on_event("joining_lobby")
def on_joining_lobby(clt: socket.socket):
    """
    Recv when a client is connected to the room
    """
    if ServerParam.is_the_game_start:
        ReverbManager.REVERB_CONNECTION.send_to(clt, "room_error", "The game already started")
        ReverbManager.REVERB_CONNECTION.send_to(clt, "disconnect")
        return

    if not ServerParam.is_the_game_start:
        add_client_to_lobby(clt, is_host=False)


@server_event_registry.on_event("host_joining_lobby")
def on_host_joining_lobby(clt: socket.socket, admin_key: int | str = ""):
    """
    Register the launcher-created host client explicitly.
    Normal clients can connect first, but they must never become the host by arrival order.
    """
    if str(admin_key) != str(ReverbManager.ADMIN_KEY):
        ReverbManager.REVERB_CONNECTION.send_to(clt, "room_error", "Only the real host can open this lobby")
        ReverbManager.REVERB_CONNECTION.send_to(clt, "disconnect")
        return

    if ServerParam.is_the_game_start:
        ReverbManager.REVERB_CONNECTION.send_to(clt, "room_error", "The game already started")
        ReverbManager.REVERB_CONNECTION.send_to(clt, "disconnect")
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


@server_event_registry.on_event("client_connection")
def on_client_connecting(clt: socket.socket, *args):
    """
    Add the client to the list of players when he connects.
    """
    if ServerParam.is_the_game_start:
        print_server_game(f"A client connected during a started game: {clt.getpeername()}.")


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
        # Any player leaving during gameplay ends the match for everyone.
        close_game_for_session_disconnect()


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
    pseudo = lm.get_pseudo_by_socket(clt)
    if pseudo and pseudo not in ServerParam.players_ready_pseudos and ServerParam.is_the_game_start:
        ServerParam.players_ready_pseudos.add(pseudo)
        ServerParam.clients_ready_list.append(clt)
        ServerParam.number_client_ready = len(ServerParam.players_ready_pseudos)
        print_server_game(f"Client {clt.getpeername()} is ready! Current players ready:"
                          f" {ServerParam.number_client_ready}/{lm.number_player_connected}")


@server_event_registry.on_event("close_the_game")
def on_close_the_game(clt: socket.socket):
    """
    When any player confirms the disconnect prompt, close the game for everyone.
    """
    if ServerParam.is_the_game_start and lm.get_pseudo_by_socket(clt) is not None:
        close_game_for_session_disconnect()


def on_game_start():
    """
    Call one time at the start of the game.
    """
    print_server_game("Waiting to everyone to be ready...")
    # Wait for all players to be ready
    while not lm.number_player_connected == ServerParam.number_client_ready and ServerParam.is_server_running:
        time.sleep(1 / TICK_RATE)

    if not ServerParam.is_server_running:  # Prevent the game from starting if the session closes while waiting.
        print_server_game("The game was closed during the player game ready waiting phase!")
        return

    load_room_manager(only_rect=True)  # Only load rect, as this is the server we don't care about images
    from src.items.items import ROItem
    from src.entities.player import Player
    from src.entities.ghost import Ghost

    ReverbManager.add_type_if_dont_exit(ROItem)
    ReverbManager.add_type_if_dont_exit(Player)
    ReverbManager.add_type_if_dont_exit(Human)
    ReverbManager.add_type_if_dont_exit(Vampire)
    ReverbManager.add_type_if_dont_exit(Ghost)
    ReverbManager.add_type_if_dont_exit(StairsROItem)
    ReverbManager.add_type_if_dont_exit(SaltROItem)

    # Instantiate labels

    # Spawn a test of static object
    for i in range(NUMBER_OF_HIDDEN):
        room, _ = ROOM_MANAGER.get_random_room()
        pos = ROOM_MANAGER.get_random_pos_in_room(room)
        hidden_ro = build_hide_item("assets/textures/items/static/closedcoffin.png", pos.x, pos.y, room)
        ReverbManager.add_new_reverb_object(hidden_ro)

    # Spawn stairs
    print_server_game("Spawning stairs...")

    # Each staircase is drawn centred on a spot of its room, and leads to the spot of the other one.
    # The positions are read from the loaded rooms instead of hard-coded pixels, because floor 2 is shifted
    # in world space at load time (see FLOOR_WORLD_OFFSET_TILES in room.py).
    # Arriving on top of the other staircase is fine: interact only triggers on a NEW key press
    # (Player.on_try_interact), so the player is not bounced straight back.
    stairs_image = "assets/textures/items/static/stairs.png"

    def room_spot(room_key: tuple[int, int], tile: tuple[float, float] | None = None) -> tuple[int, int]:
        """World pixel of a tile in a room (tile centre), or the room centre when tile is None."""
        room = ROOM_MANAGER.rooms[room_key]
        if tile is None:
            return room.room_rect.center
        return (int(room.position.x + tile[0] * TILE_SIZES), int(room.position.y + tile[1] * TILE_SIZES))

    def spawn_stairs_pair(room_a: tuple[int, int], spot_a: tuple[int, int],
                          room_b: tuple[int, int], spot_b: tuple[int, int]):
        """Spawn two staircases that lead to each other. spot_* are the world pixels the sprites are centred on."""
        for room, spot, dest_room, dest_spot in ((room_a, spot_a, room_b, spot_b), (room_b, spot_b, room_a, spot_a)):
            stairs = StairsROItem(
                image_path=stairs_image,
                # ROItem draws its sprite from its top-left corner: shift by half a tile so it is centred on spot.
                pos_x=spot[0] - TILE_SIZES // 2,
                pos_y=spot[1] - TILE_SIZES // 2,
                room_key=room,
                destination_room_key=dest_room,
                destination_pos=dest_spot
            )
            ReverbManager.add_new_reverb_object(stairs)

    # Main stairs: "Hall for second floor" (0, 1) <-> "Second floor Big room for stair" (0, -10)
    spawn_stairs_pair((0, 1), room_spot((0, 1)), (0, -10), room_spot((0, -10)))

    # Little stairs (see assets/rooms/size notes):
    # "the small room for little stairs" (1, 1) <-> "Second floor small room for stairs" (3, -10).
    # On floor 2 the stairs sit on the spot marked in the room grid (tiles 11-12, rows 3-4).
    spawn_stairs_pair((1, 1), room_spot((1, 1)), (3, -10), room_spot((3, -10), (12, 4)))

    ReverbManager.server_sync()  # Force a sync for new objects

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
                pos=[pos.x, pos.y],
                current_room_key=room,
                player_character_indice=ServerParam.player_character_indices[pseudo],
                belonging_membership=belonging_membership
            )
        else:
            print_server_game(f"{pseudo} is not VAMPIRE!")

            player_to_load = Human(
                pos=[pos.x, pos.y],
                current_room_key=room,
                player_character_indice=ServerParam.player_character_indices[pseudo],
                belonging_membership=belonging_membership
            )

        players.append(player_to_load)
        ReverbManager.add_new_reverb_object(player_to_load)

    # Init the game_manager
    ServerParam.game_manager = GameManager(players=players)

    # Adding on_die functions
    for human in players:
        if isinstance(human, Human):
            human.on_die.append(ServerParam.game_manager.on_human_die)
    print_server_game("Players spawned!")

    ReverbManager.server_sync()  # Force a sync for new players

    # Starting the game_manager
    ServerParam.game_manager.start()

    # Sync start time to all players
    start_time = time.time()
    for p in players:
        p.game_start_time.value = start_time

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
        # SyncVars are written from many server threads while server_sync() reads them: lock the change
        # tracking, otherwise a "dictionary changed size during iteration" can kill the server mid-game.
        install_thread_safe_sync_vars()
        ReverbManager.REVERB_CONNECTION = serv
        serv.start_server()

        _already_called_on_game_start = False

        while ServerParam.is_server_running:
            time.sleep(1 / TICK_RATE)
            if ServerParam.is_the_game_start:  # Call that only one time
                if not _already_called_on_game_start:
                    on_game_start()
                    _already_called_on_game_start = True

                # Stop the server and so stop the game when the GameManager is shutdown
                if ServerParam.game_manager and not ServerParam.game_manager.is_running:
                    break
            ReverbManager.server_sync()  # Sync the server with the clients
        serv.stop_server()
        if ServerParam.game_manager:
            ServerParam.game_manager.stop()
    except BaseException as e:
        print_server_game(f"An error occurred on the server: \n\n{e}")
        raise e
