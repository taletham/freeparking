#the FreeParKing app (Kivy). run it from the project folder with:
#
#   python -m mobile.main
#
#with no settings it starts the backend by itself in the background (see mobile/api/__init__.py).
#to use a backend that's already running, set FREEPARKING_API_URL first.

import threading

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.screenmanager import ScreenManager, Screen, NoTransition, FadeTransition

from mobile.api import client, ApiError
from mobile.widgets import ui
from mobile.widgets.header import Header

from mobile.screens.login_screen import LoginScreen
from mobile.screens.signup_screen import SignupScreen
from mobile.screens.map_screen import MapScreen
from mobile.screens.events_screen import EventsScreen
from mobile.screens.rewards_screen import RewardsScreen
from mobile.screens.notifications_screen import NotificationsScreen
from mobile.screens.account_screen import AccountScreen
from mobile.screens.admin_screen import AdminScreen

#keyboard codes for the presentation shortcuts
KEY_F11 = 292

#how often the app checks for new notifications while someone is logged in
NOTIFICATION_CHECK_SECONDS = 15


class AuthScreen(Screen): #login + signup, before the user is logged in
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.auth_manager = ScreenManager()
        self.auth_manager.add_widget(LoginScreen(name="login"))
        self.auth_manager.add_widget(SignupScreen(name="signup"))

        self.add_widget(self.auth_manager)


class MainScreen(Screen): #header + the screen the header is pointing to, after logging in
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        layout = BoxLayout(orientation="vertical")

        self.main_manager = ScreenManager(transition=NoTransition()) #switch tabs instantly

        self.main_manager.add_widget(MapScreen(name="map"))
        self.main_manager.add_widget(EventsScreen(name="events"))
        self.main_manager.add_widget(RewardsScreen(name="rewards"))
        self.main_manager.add_widget(NotificationsScreen(name="notifications"))
        self.main_manager.add_widget(AccountScreen(name="account"))
        self.main_manager.add_widget(AdminScreen(name="admin")) #opened from the account page

        self.header = Header(self.main_manager)

        layout.add_widget(self.header)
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
        self.newest_notification_id = None #so only notifications that arrive while using the app pop up
        self.notification_check = None
        return self.create_screens()

    def create_screens(self):
        self.screen_manager = ScreenManager(transition=FadeTransition(duration=0.2))

        self.auth_screen = AuthScreen(name="auth")
        self.main_screen = MainScreen(name="main")

        self.screen_manager.add_widget(self.auth_screen)
        self.screen_manager.add_widget(self.main_screen)

        return self.screen_manager

    def on_start(self):
        Window.maximize() #use the whole screen, easier to see when presenting
        Window.bind(on_key_down=self.on_key_down)

    def show_main(self): #after logging in / signing up
        self.screen_manager.current = "main"
        self.newest_notification_id = None
        self.check_notifications()

        if self.notification_check is None:
            self.notification_check = Clock.schedule_interval(
                lambda dt: self.check_notifications(), NOTIFICATION_CHECK_SECONDS
            )

    def show_login(self): #after logging out
        if self.notification_check:
            self.notification_check.cancel()
            self.notification_check = None

        self.auth_screen.auth_manager.current = "login"
        self.screen_manager.current = "auth"

    #----- notifications -----

    def check_notifications(self):
        #asks the server on a background thread, so a slow network never freezes the app
        def work():
            try:
                inbox = client.get_notifications()
            except ApiError:
                return #not logged in / offline: try again next time

            Clock.schedule_once(lambda dt: self.got_notifications(inbox))

        threading.Thread(target=work, daemon=True).start()

    def got_notifications(self, inbox):
        if self.screen_manager.current != "main":
            return

        self.main_screen.header.set_unread(inbox["unread"])
        notifications = inbox["notifications"]

        if not notifications:
            self.newest_notification_id = self.newest_notification_id or 0
            return

        newest = notifications[0]["id"]

        if self.newest_notification_id is not None:
            new = [n for n in notifications if n["id"] > self.newest_notification_id and not n["read"]]

            if new:
                extra = f"  [i](+{len(new) - 1} more)[/i]" if len(new) > 1 else ""
                ui.show_toast(f"[b]New alert:[/b] {new[0]['message']}{extra}")

        self.newest_notification_id = newest

    #----- presentation controls -----
    #  Ctrl +  bigger      Ctrl -  smaller      Ctrl 0  default size      F11  fullscreen
    #  Ctrl R  demo traffic: normal -> rush hour (lots fill up) -> leaving (lots empty) -> normal

    def next_traffic_mode(self):
        try:
            client.next_traffic_mode()
        except ApiError:
            return #the server isn't in demo mode (counts come from real sensors)

        map_screen = self.main_screen.main_manager.get_screen("map")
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

        #rebuild every screen at the new size. the login session lives in the api client, so nothing is lost
        Window.remove_widget(self.root)
        self.root = self.create_screens()
        Window.add_widget(self.root)

        try:
            client.get_current_user()
        except ApiError:
            return #not logged in, stay on the login page

        self.screen_manager.current = "main"


if __name__ == "__main__":
    FreeParKing().run()
