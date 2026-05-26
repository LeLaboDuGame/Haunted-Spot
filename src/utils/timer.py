import time


class Timer:
    def __init__(self):
        """
        A simple class that manage time

        Usage:
        - Before using it, you need to reset_time()
        - Then you can get_elapsed_time()
        """
        self.actual_time = 0

    def reset_time(self):
        """
        Resets the current time
        """
        self.actual_time = time.time()

    def get_elapsed_time(self) -> float:
        """
        :return: The elapsed time in seconds
        """
        return time.time() - self.actual_time
