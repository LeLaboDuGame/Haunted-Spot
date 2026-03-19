import threading
import time

import cv2
import pygame
from pygame import Vector2


class Video:
    def __init__(self, path: str, frame_rate: int = 30):
        """
        Load a video. It is used to manage big size of frames.
        :param path: The path of the video
        :param frame_rate: The frame rate of the video
        """
        self.frame_rate = frame_rate
        self.path = path
        self.cap = cv2.VideoCapture(path)
        self.running = False
        self.is_stopped = True
        ret, f = self.cap.read()
        frame = cv2.cvtColor(f, cv2.COLOR_BGR2RGB)
        self.image: pygame.Surface = pygame.surfarray.make_surface(frame.swapaxes(0, 1))
        self.frame: int = f

    def play(self, step: int = 1):
        """
        Play the animation
        :param step: The step to go (reversed = negative)
        """
        if self.running or not self.is_stopped:
            return
        self.running = True
        threading.Thread(target=self._run, args=[step], daemon=True).start()

    def stop(self):
        """
        Stop the animation
        """
        self.running = False

    def next(self):
        ret, f = self.cap.read()
        if not ret:  # Mean that we are the end of the anim
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ret, f = self.cap.read()

        fram = cv2.cvtColor(f, cv2.COLOR_BGR2RGB)
        self.image = pygame.surfarray.make_surface(fram.swapaxes(0, 1))

    def _run(self, step: int = 1):
        """
        Thread function to run the animation
        :param step: The step to go (reversed = negative)
        """
        self.is_stopped = False
        while self.running:
            self.next()
            time.sleep(1 / self.frame_rate)
        self.is_stopped = True


class Animation:
    def __init__(self, *image_paths: pygame.Surface, frame_rate: int = 10, starting_frame: int = 0,
                 anchor: str | Vector2 = "topleft", resize_factor: float = None, resize_smooth: bool = False,
                 convert: bool = True):
        """
        A class to manage animation
        :param image_paths: The image paths of the animation
        :param frame_rate: The frame rate of the animation (frame per second)
        :param starting_frame: The starting frame of the animation
        :param anchor: The anchor of the animation
        :param resize_factor: The resize factor of the animation
        :param resize_smooth: If the resize is smooth
        :param convert: Convert the image
        """
        self.frame_anchor = anchor
        if len(image_paths) <= starting_frame < 0:
            raise Exception(
                f"Animation: Starting frame is out of range ! len(frames)={len(image_paths)}, {starting_frame=}")

        if convert and not resize_factor:
            self.frames: list[pygame.Surface] = [pygame.image.load(image).convert_alpha() for image in
                                                 image_paths]  # Open the images
        else:
            self.frames: list[pygame.Surface] = [pygame.image.load(image) for image in
                                                 image_paths]

        # Resize the animation
        if resize_factor is not None:
            for i in range(len(self.frames)):
                if resize_smooth:
                    self.frames[i] = pygame.transform.smoothscale_by(self.frames[i], resize_factor)
                else:
                    self.frames[i] = pygame.transform.scale_by(self.frames[i], resize_factor)
                if convert:
                    self.frames[i] = self.frames[i].convert_alpha()

        self.frame_index: int = starting_frame
        self.frame_rate: int = frame_rate
        self.is_animating: bool = False
        self.is_stopped: bool = True

    def get_actual_frame(self) -> pygame.Surface:
        """
        Get the actual frame of the animation
        :return: The actual frame
        """
        return self.frames[self.frame_index]

    def get_frame_by_index(self, index: int = 0) -> pygame.Surface:
        """
        Get an image by its index
        :param index: The index of the image
        :return: The image
        """
        if len(self.frames) <= index < 0:
            raise Exception(f"Animation: Frame is out of range ! len(frames)={len(self.frames)}, given_index={index}")
        return self.frames[index]

    def next(self, step: int = 1):
        """
        Go to the next frame
        :param step: The step to go (reversed = negative)
        """
        self.frame_index = (self.frame_index + step) % len(self.frames)

    def play(self, step: int = 1):
        """
        Play the animation
        :param step: The step to go (reversed = negative)
        """
        if self.is_animating or not self.is_stopped:
            return
        self.is_animating = True
        threading.Thread(target=self._run, args=[step], daemon=True).start()

    def stop(self):
        """
        Stop the animation
        """
        self.is_animating = False

    def wait_until_stopped(self):
        """
        Wait until the animation is stopped
        """
        while not self.is_stopped:
            time.sleep(0.01)

    def _run(self, step: int = 1):
        """
        Thread function to run the animation
        :param step: The step to go (reversed = negative)
        """
        self.is_stopped = False
        while self.is_animating:
            self.next(step)
            time.sleep(1 / self.frame_rate)
        self.is_stopped = True


class Animator:
    def __init__(self, **animations: Animation):
        self.animations: dict[str, Animation] = animations
        self.current_animation: Animation = list(self.animations.values())[0]  # Default animation
        print("Animator initialized !")

    def play(self, name: str, step: int = 1) -> Animation:
        if name not in self.animations:
            raise Exception(f"Animation '{name}' doesn't exist !")

        if self.animations[name] != self.current_animation and self.current_animation.is_animating:
            self.stop()  # Stop the previous animation

        if not self.current_animation.is_animating and self.current_animation.is_stopped:
            self.current_animation = self.animations[name]
            self.current_animation.play(step)

    def stop(self):
        """
        Stop the current animation
        """
        if self.current_animation:
            self.current_animation.stop()

    def is_playing(self) -> bool:
        """
        Return if the animator is playing an animation
        :return: True if it's the case else False
        """
        return self.current_animation and not self.current_animation.is_stopped

    def get_current_frame(self) -> pygame.Surface:
        """
        Get the current frame of the animation
        :return: The current frame
        """
        if self.current_animation:
            return self.current_animation.get_actual_frame()
        return None

    def get_animation_by_name(self, name: str) -> Animation:
        return self.animations[name]
