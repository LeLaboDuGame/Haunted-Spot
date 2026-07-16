import random
import threading
import time
from typing import TYPE_CHECKING, Callable, Any

from colorama.ansi import Fore, Back, Style
from pyreverb.reverb import ReverbManager

from src.config import NUMBER_OF_ITEM, HEAL_ITEM_DROP, GAME_LENGTH, DEBUG_ITEM_DROP, SALTCELLAR_ITEM_DROP, \
    GARLIC_NECKLACE_ITEM_DROP
from src.entities.ghost import Ghost
from src.entities.human import Human
from src.items.debug_item import build_debug_item
from src.items.garlic_necklace_item import build_garlic_necklace_item
from src.items.heal_item import build_heal_item
from src.items.items import ROItem
from src.items.saltcellar_item import build_saltcellar_item
from src.room import ROOM_MANAGER
from src.utils.timer import Timer

if TYPE_CHECKING:
    from src.entities.player import Player


def print_game_manger(msg):
    print(f"{Back.WHITE + Fore.RED}[{Fore.BLACK}GAME MANAGER{Fore.RED}]{Style.RESET_ALL} {msg}")


class GameManager:
    def __init__(self, players: list["Player"]):
        """
        A class that manage all the game logic
        """
        self.players = players
        self.timer = Timer()
        self.is_running = False

    def start(self):
        """
        Start the GameManager
        """
        print_game_manger("Starting the GameManager...")
        self.timer.reset_time()
        self.is_running = True
        loot_table: dict[Callable[[Any], ROItem], int] = {build_heal_item: HEAL_ITEM_DROP,
                                                          build_debug_item: DEBUG_ITEM_DROP,
                                                          build_saltcellar_item: SALTCELLAR_ITEM_DROP,
                                                          build_garlic_necklace_item: GARLIC_NECKLACE_ITEM_DROP}
        print_game_manger(f"Spawning items...")
        for i in range(NUMBER_OF_ITEM):
            # Get a random drop weighted
            drop = random.choices(list(loot_table.keys()), weights=loot_table.values(), k=1)[0]
            room, _ = ROOM_MANAGER.get_random_room()
            pos = ROOM_MANAGER.get_random_pos_in_room(room)
            ReverbManager.add_new_reverb_object(drop(pos_x=pos.x, pos_y=pos.y, room_key=room))

        threading.Thread(target=self.loop, daemon=True).start()

    def stop(self):
        """
        Stop the GameManager
        """
        self.is_running = False
        print_game_manger("Stopping the GameManager...")

    def loop(self):
        """
        A loop to check event over the game
        """

        while self.is_running:
            if not ReverbManager.REVERB_CONNECTION:
                time.sleep(1 / 30)
                continue

            if self.timer.get_elapsed_time() >= GAME_LENGTH:
                # send a packet to say that Humans win the game!
                ReverbManager.REVERB_CONNECTION.send_to_all("game_over_result", "human")
                self.stop()

            all_player_dead = True
            any_human = False
            for player in self.players:
                if isinstance(player, Human):
                    any_human = True
                    if not player.is_dead:
                        all_player_dead = False
                        break
            if any_human and all_player_dead:
                # send a packet to say that the Vampire win the game!
                ReverbManager.REVERB_CONNECTION.send_to_all("game_over_result", "vampire")
                self.stop()

            time.sleep(1 / 30)
        print_game_manger("GameManager stopped.")

    def on_human_die(self, human: "Human"):
        """
        Call when a human die
        """
        # Spawn a ghost on a death of human
        print_game_manger(f"A player die, spawning a ghost!")
        pos = list(human.pos.value)
        room = human.current_room_key.value

        ghost = Ghost(pos, belonging_membership=0)
        ghost.current_room_key.value = room
        ReverbManager.add_new_reverb_object(ghost)
