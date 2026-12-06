#username/email + password, then (only for accounts with two-step login) the 6-digit code

from kivy.app import App
from kivy.uix.screenmanager import Screen

from mobile.api import client, ApiError, MfaRequired
from mobile.widgets.auth_form import (
    AuthPage, make_auth_input, make_auth_button, make_auth_link, make_auth_message
)
from mobile.widgets.ui import MUTED, PRIMARY_HEX, make_wrapped_text, show_message


class LoginScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.page = AuthPage(title="FreeParKing", subtitle="Log in to your account")

        self.username = make_auth_input("Username or email")
        self.password = make_auth_input("Password", password=True)
        self.code = make_auth_input("6-digit code from your authenticator app")

        self.error = make_auth_message()

        self.login_button = make_auth_button("Log In")

        self.signup_button = make_auth_link(
            f"Don't have an account? [b][color={PRIMARY_HEX}]Sign up[/color][/b]"
        )

        self.back_button = make_auth_link("< Use a different account")

        #only shown when the server is in demo mode
        self.demo_hint = make_wrapped_text(
            "Demo accounts:  demo / password123   ·   admin / admin123", 15, MUTED, halign="center"
        )

        self.login_button.bind(on_press=self.submit)
        self.password.bind(on_text_validate=self.submit) #pressing Enter also logs in
        self.code.bind(on_text_validate=self.submit)
        self.signup_button.bind(on_press=self.go_to_signup)
        self.back_button.bind(on_press=lambda instance: self.show_password_step())

        self.add_widget(self.page)
        self.show_password_step()

    def show_password_step(self):
        client.cancel_mfa_login()
        self.asking_for_code = False
        self.page.card.clear_widgets()
        self.page.add_header("FreeParKing", "Log in to your account")

        for widget in [self.username, self.password, self.error, self.login_button, self.signup_button]:
            self.page.add_to_card(widget)

        if client.is_demo():
            self.page.add_to_card(self.demo_hint)

        self.login_button.text = "Log In"
        self.error.text = ""

    def show_code_step(self):
        self.asking_for_code = True
        self.page.card.clear_widgets()
        self.page.add_header("Two-step login", "Open your authenticator app")

        for widget in [self.code, self.error, self.login_button, self.back_button]:
            self.page.add_to_card(widget)

        self.login_button.text = "Verify"
        self.code.text = ""
        self.error.text = ""
        self.code.focus = True

    def on_pre_enter(self, *args):
        self.show_password_step()

    def submit(self, instance):
        try:
            if self.asking_for_code:
                client.complete_mfa_login(self.code.text)
            else:
                client.login(self.username.text, self.password.text)
        except MfaRequired:
            self.show_code_step()
            return
        except ApiError as error:
            show_message(self.error, str(error))
            return

        self.password.text = ""
        self.code.text = ""
        App.get_running_app().show_main()

    def go_to_signup(self, instance):
        self.manager.current = "signup"
