from pyreverb.reverb import ReverbManager, SyncVar

from src.entities.player import Player
from src.config import HUMAN_SIZE


@ReverbManager.reverb_object_attribute
class Human(Player):
    def __init__(self, pos, current_room_key, player_character_indice, belonging_membership: int = None):
        self.hp = SyncVar(2)
        super().__init__(pos, current_room_key, player_character_indice, additional_sync_vars={"hp": self.hp}, character_size= HUMAN_SIZE
                         , belonging_membership=belonging_membership)

    def take_damage(self, damage):
        self.hp.value -= damage
        print(f"Human {self.player_character} took {damage} damage")
