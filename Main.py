from Classes.Networking.ServerConnection import ServerConnection
from Classes.Utilities.Preloader import Preloader

Preloader.preloadAll()
ServerConnection(("192.168.1.120", 9339))