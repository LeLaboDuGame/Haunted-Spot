from pyreverb.reverb import ReverbManager

from src.entities.player import Player


@ReverbManager.reverb_object_attribute
class Human(Player):
    def __init__(self, pos, current_room_key, player_character_indice, belonging_membership: int = None):
        print("Human created !")
        super().__init__(pos, current_room_key, player_character_indice, belonging_membership)
