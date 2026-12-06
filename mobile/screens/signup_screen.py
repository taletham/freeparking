from kivy.uix.screenmanager import Screen
from kivy.app import App

from mobile.api import client, ApiError
from mobile.widgets.auth_form import (
    AuthPage, make_auth_input, make_auth_button, make_auth_link, make_auth_message
)
from mobile.widgets.ui import PRIMARY_HEX, show_message

class SignupScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        page = AuthPage(
            title="Create an account",
            subtitle="Sign up to start finding parking"
        )

        self.username = make_auth_input("Username")

        self.email = make_auth_input("Email")

        self.password = make_auth_input("Password (8+ characters, a letter and a number)", password=True)

        self.error = make_auth_message()

        create_button = make_auth_button("Create Account")

        login_button = make_auth_link(
            f"Already have an account? [b][color={PRIMARY_HEX}]Log in[/color][/b]"
        )

        page.add_to_card(self.username)
        page.add_to_card(self.email)
        page.add_to_card(self.password)
        page.add_to_card(self.error)
        page.add_to_card(create_button)
        page.add_to_card(login_button)

        create_button.bind(
            on_press=self.create_account
        )

        self.password.bind( #pressing Enter in the password box also creates the account
            on_text_validate=self.create_account
        )

        login_button.bind(
            on_press=self.go_to_login
        )

        self.add_widget(page)

    def on_pre_enter(self, *args):
        self.error.text = ""

    def create_account(self, instance):
        try:
            client.signup(self.username.text, self.email.text, self.password.text)
        except ApiError as error:
            show_message(self.error, str(error))
            return

        for field in [self.username, self.email, self.password]:
            field.text = ""

        App.get_running_app().show_main()

    def go_to_login(self, instance):
        self.manager.current = "login"
