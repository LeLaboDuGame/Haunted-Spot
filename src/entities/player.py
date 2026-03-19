import pygame
from pygame import Vector2
from pyreverb.reverb import *

from src.config import *
from src.room import ROOM_MANAGER, DoorCollider
from src.settings import SETTINGS
from src.utils.animation import Animator, Animation


@ReverbManager.reverb_object_attribute
class Player(ReverbObject):
    """
    This class is a player object that will handle all player's functionalities
    """

    def __init__(self, pos, current_room_key, visible_room_keys, belonging_membership: int = None):
        """
        :param pos: The initial position of the player
        :param current_room: The room where the player actually is
        """
        self.pos = SyncVar(pos)
        self.current_room_key = SyncVar(current_room_key if current_room_key is not None else (0, 0))
        self.visible_room_keys = SyncVar(visible_room_keys if visible_room_keys is not None else [(0, 0)])
        self.hp = SyncVar(2)

        self.animator = None
        self.facing = "front"
        self.is_moving = False

        # Load animations into the animator

        self.image = pygame.Surface((26, 41))
        self.rect = pygame.Rect(
            self.pos.get()[0],
            self.pos.get()[1],
            PLAYER_WIDTH,
            PLAYER_HEIGHT
        )

        self.old_pos = Vector2(self.pos.get())

        super().__init__(self.pos, self.current_room_key, self.visible_room_keys,
                         belonging_membership=belonging_membership)

    def on_init_from_client(self):
        anim_folder_path = "assets/textures/characters/human-1/animation/running"  # Animation folder path

        self.animator: Animator = Animator(
            back=Animation(*[f"{anim_folder_path}/1-running-back-frame-{i}.png" for i in range(1, 5)]),
            front=Animation(
                *[f"{anim_folder_path}/1-running-front-frame-{i}.png" for i in range(1, 5)]),
            left=Animation(
                *[f"{anim_folder_path}/1-running-left-frame-{i}.png" for i in range(1, 5)]),
            right=Animation(
                *[f"{anim_folder_path}/1-running-right-frame-{i}.png" for i in range(1, 5)]))

        self.image = self.animator.get_current_frame()
        self.rect = self.image.get_rect()
        self.rect.x = self.pos.get()[0]
        self.rect.y = self.pos.get()[1]
        self.update_client()

    def update_client(self):
        """
        This will update the player on the client (position, sprite, etc...)
        """
        while self.is_alive:
            self.movements()  # Take movements into consideration

            # Facing
            changed_pos = Vector2(self.pos.get()) - self.old_pos
            if changed_pos.x != 0:
                self.facing = "left" if changed_pos.x < 0 else "right"
            elif changed_pos.y != 0:
                self.facing = "back" if changed_pos.y < 0 else "front"

            # Is moving?
            self.is_moving = Vector2(self.pos.get()) != self.old_pos

            # Play animation if moving
            if self.is_moving:
                self.animator.play(self.facing, step=1)
                self.image = self.animator.get_current_frame()
            else:
                self.animator.stop()
                self.image = self.animator.get_animation_by_name(self.facing).get_frame_by_index(0)

            self.update_rect()  # update the player's rect'
            self.old_pos = Vector2(self.pos.get())  # update the old position
            time.sleep(1 / FPS)

    def update_rect(self):
        """
        Update the player's rect according to the image rect and position
        """
        self.rect = self.image.get_rect()
        self.rect.x = self.pos.get()[0]
        self.rect.y = self.pos.get()[1]

    def take_damage(self, amount):
        print("Ouch ! sa fait mal adrien il faut arrétééééeéeééeéeéeéeéeéeée")
        hp = self.hp.get()

        new_hp = max(0, hp - amount)

        self.hp.set(new_hp)

    def debug_draw(self, screen):
        # Player body hitbox
        pygame.draw.rect(screen, (0, 255, 0), self.rect, 2)

    def block_collisions(self, actual_pos: Vector2, movement: Vector2):
        """
        This function will check for collisions between this player and the colliders' rect
        :param actual_pos: The actual position of the player
        :param movement: The movement of the player to check
        """
        new_pos = actual_pos + movement
        self.rect.x = int(new_pos.x)
        # Get wall colliders rect
        wall_colliders = ROOM_MANAGER.rooms.get(tuple(self.current_room_key.get())).get_colliders_rect(1)
        for hit in wall_colliders:
            if self.rect.colliderect(hit):
                if movement.x > 0:
                    self.rect.right = hit.left
                elif movement.x < 0:
                    self.rect.left = hit.right
                new_pos.x = self.rect.x

        self.rect.y = int(new_pos.y)

        for hit in wall_colliders:
            if self.rect.colliderect(hit):
                if movement.y > 0:
                    self.rect.bottom = hit.top
                elif movement.y < 0:
                    self.rect.top = hit.bottom
                new_pos.y = self.rect.y

        self.pos.set(tuple(new_pos))



    def check_visible_room(self):
        """
        Check for rooms that the player can see
        :return: True if can is into a door collider, False otherwise
        """
        # Check if the player is in a door collider
        visible_room = []
        # Get all door colliders
        doors_col: list[DoorCollider] = ROOM_MANAGER.rooms.get(tuple(self.current_room_key.get())).get_colliders(2)
        is_in_door = False
        door_col: DoorCollider = None
        for door in doors_col:
            if self.rect.colliderect(door.get_world_rect()):
                is_in_door = True
                door_col = door
                break
        if door_col:
            visible_room.append(door_col.get_neighbor_room_key(tuple(self.current_room_key.get())))

        visible_room.append(tuple(self.current_room_key.get()))
        self.visible_room_keys.set(visible_room)
        return is_in_door

    def check_current_room(self):
        for key, room in ROOM_MANAGER.rooms.items():
            # Check if the player is in the room

            # Get room rect at position room.position
            room_rect = room.room_rect
            if self.rect.colliderect(room_rect):
                self.current_room_key.set(key)
                return


    def on_movement(self, changed_pos: tuple[int, int]):
        """
        - Call only on the 'Server' side
        This server-side function will change the position of the player if the movement is allowed

        :param changed_pos: A tuple of the coordinates to add or remove to the player to make it move
                            depending on its input.
        """

        self.block_collisions(Vector2(self.pos.get()), Vector2(*changed_pos))
        self.update_rect()


        self.check_current_room()
        self.check_visible_room()

    def movements(self):
        """
        This will check for pressed keys and take into consideration the movements implied
        Only run if it is the owner of the player
        """
        # Check if the player is the owner and if pygame is initialized
        if self.is_owner() and pygame.get_init():
            changed_pos = Vector2(0, 0)
            keys = pygame.key.get_pressed()
            if keys[pygame.key.key_code(SETTINGS.key_binds["left"])]:
                changed_pos.x -= PLAYER_SPEED
            if keys[pygame.key.key_code(SETTINGS.key_binds["right"])]:
                changed_pos.x += PLAYER_SPEED
            if keys[pygame.key.key_code(SETTINGS.key_binds["up"])]:
                changed_pos.y -= PLAYER_SPEED
            if keys[pygame.key.key_code(SETTINGS.key_binds["down"])]:
                changed_pos.y += PLAYER_SPEED

            if changed_pos != Vector2(0, 0):  # if movement detected
                self.compute_server(self.on_movement, tuple(changed_pos))
