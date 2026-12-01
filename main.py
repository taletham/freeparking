#import necessary stuff
from kivy.app import App
from kivy.core.window import Window
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.screenmanager import ScreenManager, Screen, NoTransition, FadeTransition

from api import client, ApiError
from widgets import ui

from screens.login_screen import LoginScreen
from screens.signup_screen import SignupScreen
from screens.map_screen import MapScreen
from screens.events_screen import EventsScreen
from screens.rewards_screen import RewardsScreen
from screens.account_screen import AccountScreen
from screens.admin_screen import AdminScreen

from widgets.header import Header

#keyboard codes for the presentation shortcuts
KEY_F11 = 292

class AuthScreen(Screen): #login + signup, before the user is logged in
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.auth_manager = ScreenManager()

        self.auth_manager.add_widget(
            LoginScreen(name="login")
        )

        self.auth_manager.add_widget(
            SignupScreen(name="signup")
        )

        self.add_widget(self.auth_manager)

class MainScreen(Screen): #header + the screen the header is pointing to, after logging in
    def __init__(self, **kwargs):
            super().__init__(**kwargs)

            layout = BoxLayout(
                orientation="vertical"
            )

            self.main_manager = ScreenManager(
                transition=NoTransition() #switch tabs instantly
            )

            self.main_manager.add_widget(MapScreen(name="map"))
            self.main_manager.add_widget(EventsScreen(name="events"))
            self.main_manager.add_widget(RewardsScreen(name="rewards"))
            self.main_manager.add_widget(AccountScreen(name="account"))
            self.main_manager.add_widget(AdminScreen(name="admin")) #opened from the account page

            header = Header(self.main_manager)

            layout.add_widget(header)
            layout.add_widget(self.main_manager)

            self.add_widget(layout)

    def on_pre_enter(self, *args):
        #every time someone logs in, start on the map with fresh data
        if self.main_manager.current == "map":
            self.main_manager.current_screen.refresh()
        else:
            self.main_manager.current = "map"

class FreeParKing(App):

    title = "FreeParKing"

    def build(self):
        return self.create_screens()

    def create_screens(self):
        self.screen_manager = ScreenManager(
            transition=FadeTransition(duration=0.2)
        )

        self.auth_screen = AuthScreen(name="auth")

        self.screen_manager.add_widget(self.auth_screen)

        self.screen_manager.add_widget(
            MainScreen(name="main")
        )

        return self.screen_manager

    def on_start(self):
        Window.maximize() #use the whole screen, easier to see when presenting
        Window.bind(on_key_down=self.on_key_down)

    def show_main(self): #after logging in / signing up
        self.screen_manager.current = "main"

    def show_login(self): #after logging out
        self.auth_screen.auth_manager.current = "login"
        self.screen_manager.current = "auth"

    #----- presentation controls -----
    #  Ctrl +  bigger      Ctrl -  smaller      Ctrl 0  default size      F11  fullscreen
    #  Ctrl R  demo traffic: normal -> rush hour (lots fill up) -> leaving (lots empty) -> normal

    def next_traffic_mode(self):
        if not hasattr(client, "next_traffic_mode"):
            return #only the mock backend can simulate traffic

        client.next_traffic_mode()

        map_screen = self.screen_manager.get_screen("main").main_manager.get_screen("map")
        map_screen.refresh() #show the new mode right away

    def on_key_down(self, window, key, scancode, codepoint, modifiers):
        if key == KEY_F11:
            Window.fullscreen = False if Window.fullscreen else "auto"
            return True

        if "ctrl" not in modifiers:
            return False

        if codepoint == "r":
            self.next_traffic_mode()
        elif codepoint in ("=", "+"):
            self.set_ui_scale(ui.UI_SCALE + 0.15)
        elif codepoint == "-":
            self.set_ui_scale(ui.UI_SCALE - 0.15)
        elif codepoint == "0":
            self.set_ui_scale(1.25)
        else:
            return False

        return True

    def set_ui_scale(self, scale):
        scale = round(max(ui.MIN_UI_SCALE, min(ui.MAX_UI_SCALE, scale)), 2)

        if scale == ui.UI_SCALE:
            return

        ui.UI_SCALE = scale

        #rebuild every screen at the new size. app data lives in the api client, so nothing is lost
        Window.remove_widget(self.root)
        self.root = self.create_screens()
        Window.add_widget(self.root)

        try:
            client.get_current_user()
        except ApiError:
            return #not logged in, stay on the login page

        self.show_main()

if __name__ == "__main__":
    FreeParKing().run()
