#campus data shared by the app, the backend and the prediction model:
#the map layout (buildings, roads), the parking lots, and constants like the pass types

import os

DATA_FILES_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data_files")


def data_file(name):
    #full path to a file in data_files/, so it works no matter which folder the program runs from
    return os.path.join(DATA_FILES_DIR, name)
