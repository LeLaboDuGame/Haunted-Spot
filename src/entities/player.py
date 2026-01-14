import pygame
from pygame import Vector2
from pyreverb.reverb import *

from src.config import *
from src.utils.animation import Animator, Animation
from src.utils.tilesmanager import TilesManager


@ReverbManager.reverb_object_attribute
class Player(ReverbObject):
    """
    This class is a player object that will handle all player's functionalities
    """

    def __init__(self, pos, is_moving=False, facing="front", belonging_membership: int = None):
        """
        :param x: The initial x coordinate of the player's position
        :param y: The initial y coordinate of the player's position
        """
        self.pos = SyncVar(pos)
        self.is_moving = SyncVar(is_moving)
        self.facing = SyncVar(facing)
        print("Loading player animations...")
        anim_folder_path = "assets/textures/characters/human-1/animation/running"
        self.animator: Animator = Animator(
            back=Animation(*[f"{anim_folder_path}/1-running-back-frame-{i}.png" for i in range(1, 5)]),
            front=Animation(
                *[f"{anim_folder_path}/1-running-front-frame-{i}.png" for i in range(1, 5)]),
            left=Animation(
                *[f"{anim_folder_path}/1-running-left-frame-{i}.png" for i in range(1, 5)]),
            right=Animation(
                *[f"{anim_folder_path}/1-running-right-frame-{i}.png" for i in range(1, 5)]))
        print("Player animations loaded!")
        self.size = Vector2(PLAYER_SIZE, PLAYER_SIZE)

        # Check ./game.py:17 to remove the comment on this part
        # image_to_load = self.game.character_spritesheet.get_sprite(positionX, positionY, self.width, self.height)

        self.image = self.animator.get_animation("front").get_frame_by_index(0)  # Temporary
        self.image = pygame.transform.scale_by(self.image, 1.5)
        self.rect = self.image.get_rect()
        self.rect.x = self.pos.get()[0]
        self.rect.y = self.pos.get()[1]

        super().__init__(self.pos, self.is_moving, self.facing, belonging_membership=belonging_membership)

    def on_init_from_client(self):
        self.update()

    def update(self):
        """
        This will update the player (position, sprite, etc...)
        """
        while self.is_alive:
            self.movements()  # Take movements into consideration
            self.update_rect()
            if self.is_moving.get():
                self.animator.play(self.facing.get(), self.image, step=1)
            else:
                self.animator.stop()
                self.image = self.animator.get_animation(self.facing.get()).get_frame_by_index(0)
            time.sleep(1 / FPS)

    def update_rect(self):
        self.rect.x = self.pos.get()[0]
        self.rect.y = self.pos.get()[1]
        if self.animator.current_animation:
            rect = self.animator.current_animation.get_frame_by_index(0).get_rect()
            self.rect.size = rect.size

    def block_collisions(self, actual_pos: Vector2, movement: Vector2):
        """
        This will check if the player collides with any block, if so,
            the player will be correctly replaced outside the
            block's collider

        - Call only on the 'Server' side

        :param new_pos: The expected position of the player, to check if it's colliding with a block.
        """

        # X Axis
        new_pos = actual_pos + movement
        self.rect.x = int(new_pos.x)

        hits = [
            block for block in TilesManager.BLOCKS_GROUP
            if self.rect.colliderect(block.rect)
        ]

        for hit in hits:
            if movement.x > 0:
                self.rect.right = hit.rect.left
            elif movement.x < 0:
                self.rect.left = hit.rect.right

            new_pos.x = self.rect.x

        # Y Axis
        self.rect.y = int(new_pos.y)

        hits = [
            block for block in TilesManager.BLOCKS_GROUP
            if self.rect.colliderect(block.rect)
        ]

        for hit in hits:
            if movement.y > 0:
                self.rect.bottom = hit.rect.top
            elif movement.y < 0:
                self.rect.top = hit.rect.bottom

            new_pos.y = self.rect.y

        self.pos.set(tuple(new_pos))

    def allow_movement(self, changed_pos: tuple[int, int]):
        """
        - Call only on the 'Server' side
        This server-side function will change the position of the player if the movement is allowed

        :param changed_pos: A tuple of the coordinates to add or remove to the player to make it move
                            depending on its input.
        """
        _pos = Vector2(self.pos.get()) + changed_pos
        self.update_rect()
        self.block_collisions(Vector2(self.pos.get()), Vector2(changed_pos))
        self.update_rect()
        # If moving, check the direction
        if changed_pos[0] != 0:
            self.facing.set("left" if changed_pos[0] < 0 else "right")
        elif changed_pos[1] != 0:
            self.facing.set("back" if changed_pos[1] < 0 else "front")

        if _pos != Vector2(self.pos.get()):
            self.is_moving.set(True)
        else:
            self.is_moving.set(False)

    def movements(self):
        """
        This will check for pressed keys and take into consideration the movements implied
        Only run if it is the owner of the player
        """
        if self.is_owner():
            changed_pos = Vector2(0, 0)
            keys = pygame.key.get_pressed()
            if keys[pygame.K_LEFT]:
                changed_pos.x -= PLAYER_SPEED
            if keys[pygame.K_RIGHT]:
                changed_pos.x += PLAYER_SPEED
            if keys[pygame.K_UP]:
                changed_pos.y -= PLAYER_SPEED
            if keys[pygame.K_DOWN]:
                changed_pos.y += PLAYER_SPEED

            if changed_pos != Vector2(0, 0):  # if movement detected
                self.compute_server(self.allow_movement, tuple(changed_pos))
