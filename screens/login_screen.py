#username/email input, password input, login button, signup button, login validation

from kivy.uix.screenmanager import Screen
from kivy.app import App

from api import client, ApiError
from widgets.auth_form import (
    AuthPage, make_auth_input, make_auth_button, make_auth_link, make_auth_message
)
from widgets.ui import MUTED, PRIMARY_HEX, make_wrapped_text, show_message

class LoginScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        page = AuthPage(
            title="FreeParKing",
            subtitle="Log in to your account"
        )

        self.username = make_auth_input("Username or email")

        self.password = make_auth_input("Password", password=True)

        self.error = make_auth_message()

        login_button = make_auth_button("Log In")

        signup_button = make_auth_link(
            f"Don't have an account? [b][color={PRIMARY_HEX}]Sign up[/color][/b]"
        )

        demo_hint = make_wrapped_text( #for the demo, remove once real accounts exist
            "Demo accounts:  demo / password123   ·   admin / admin123",
            15, MUTED, halign="center"
        )

        page.add_to_card(self.username)
        page.add_to_card(self.password)
        page.add_to_card(self.error)
        page.add_to_card(login_button)
        page.add_to_card(signup_button)
        page.add_to_card(demo_hint)

        login_button.bind(
            on_press=self.log_in
        )

        self.password.bind( #pressing Enter in the password box also logs in
            on_text_validate=self.log_in
        )

        signup_button.bind(
            on_press=self.go_to_signup
        )

        self.add_widget(page)

    def on_pre_enter(self, *args):
        self.error.text = ""

    def log_in(self, instance):
        try:
            client.login(self.username.text, self.password.text)
        except ApiError as error:
            show_message(self.error, str(error))
            return

        self.password.text = ""
        App.get_running_app().show_main()

    def go_to_signup(self, instance):
        self.manager.current = "signup"
