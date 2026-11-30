from helpers.config import Settings, get_settings
import os
import random , string

class BaseController:
    def __init__(self, settings: Settings = get_settings()):
        self.settings = settings
        # Set the base directory to the parent directory of the current file => /src
        self.base_dir = os.path.dirname(os.path.dirname(__file__))
        # Set the assets directory to /src/assets
        self.files_dir = os.path.join(self.base_dir , "asset/files")
    def generate_random_string(self, length:int=12)->str:
        return ''.join(random.choices(string.ascii_lowercase + string.digits,k=length))
    