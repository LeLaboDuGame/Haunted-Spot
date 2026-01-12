import pygame
from pygame import Vector2
from pyreverb.reverb import *
from src.config import *
from src.tilesmanager import TilesManager


@ReverbManager.reverb_object_attribute
class Player(ReverbObject, pygame.sprite.Sprite):
    """
    This class is a player object that will handle all player's functionalities
    """

    def __init__(self, pos=(200, 100), belonging_membership: int = None):
        """
        :param x: The initial x coordinate of the player's position
        :param y: The initial y coordinate of the player's position
        """
        print(f"{pos=}")
        self._layer = PLAYER_LAYER
        self.groups = TilesManager.ALL_SPRITES_GROUP, TilesManager.ENTITIES_GROUP
        pygame.sprite.Sprite.__init__(self, *self.groups)

        self.pos = SyncVar(pos)
        self.size = Vector2(PLAYER_SIZE, PLAYER_SIZE)

        # Check ./game.py:17 to remove the comment on this part
        # image_to_load = self.game.character_spritesheet.get_sprite(positionX, positionY, self.width, self.height)

        self.image = None
        self.rect = pygame.Rect(0, 0, PLAYER_SIZE, PLAYER_SIZE)
        self.rect.x = self.pos.get()[0]
        self.rect.y = self.pos.get()[1]

        self.facing = "down"

        super().__init__(self.pos, belonging_membership=belonging_membership)

    def on_init_from_client(self):
        image_to_load = pygame.surface.Surface(
            [self.size.x, self.size.y])  # Temporary to replace the non-existent image
        image_to_load.fill("gray")  # Temporary
        self.image = pygame.Surface([self.size.x, self.size.y])  # Temporary
        self.image.blit(image_to_load, (0, 0))  # Temporary

        self.rect = self.image.get_rect()
        self.rect.x = self.pos.get()[0]
        self.rect.y = self.pos.get()[1]

    def update(self):
        """
        This will update the player (position, sprite, etc...)
        """
        self.movements()  # Take movements in consideration

    def block_collisions(self, new_pos: Vector2):
        """
        This will check if the player collides with any block, if so
            the player will be correctly replaced outside the
            block's collider

        - Call only on the 'Server' side

        :param new_pos: The expected position of the player, to check if it's colliding with a block.
        """
        hits = pygame.sprite.spritecollide(self, TilesManager.BLOCKS_GROUP, False)
        if hits:
            if new_pos.x > 0:
                new_pos.x = hits[0].rect.left - self.size.x
            else:
                new_pos.x = hits[0].rect.right

            if new_pos.y > 0:
                new_pos.y = hits[0].rect.top - self.size.y
            else:
                new_pos.y = hits[0].rect.bottom

            self.pos.set(tuple(new_pos))

    def allow_movement(self, changed_pos: tuple[int, int]):
        """
        - Call only on the 'Server' side
        This server-side function will change the position of the player if the movement is allowed

        :param changed_pos: A tuple of the coordinates to add or remove to the player to make it move
                            depending on its input.
        """
        self.block_collisions(Vector2(self.pos.get()) + changed_pos)

    def movements(self):
        """
        This will check for pressed keys and take in consideration the movements implied
        """
        if self.is_owner():
            changed_pos = Vector2(0, 0)
            keys = pygame.key.get_pressed()
            if keys[pygame.K_LEFT]:
                changed_pos.x -= PLAYER_SPEED
                self.facing = "left"
            if keys[pygame.K_RIGHT]:
                changed_pos.x += PLAYER_SPEED
                self.facing = "right"
            if keys[pygame.K_UP]:
                changed_pos.y -= PLAYER_SPEED
                self.facing = "up"
            if keys[pygame.K_DOWN]:
                changed_pos.y += PLAYER_SPEED
                self.facing = "down"

            if changed_pos != Vector2(0, 0):  # if movement detected
                self.compute_server(self.allow_movement, tuple(changed_pos))
