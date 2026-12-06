#profile, parking pass, notification settings, two-step login, admin tools link, log out

from kivy.app import App
from kivy.uix.screenmanager import Screen
from kivy.uix.switch import Switch
from kivy.uix.textinput import TextInput

from mobile.api import client, ApiError, PASS_TYPES
from mobile.widgets.ui import (
    TEXT, MUTED, PRIMARY, RED, GREEN_DARK, px, ScrollPage, make_text, make_wrapped_text, make_card,
    make_row, make_detail_row, make_section_title, make_button, make_secondary_button, make_input,
    make_dropdown, make_message_label, show_message, confirm, format_date
)

#(preference key from the api, text shown to the user)
NOTIFICATION_OPTIONS = [
    ("lot_full", "Alert me when my usual lots are almost full"),
    ("events", "Alert me about events that affect parking"),
    ("rewards", "Tell me about new reward offers"),
]

NO_PASS = "No parking pass"


class AccountScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.page = ScrollPage("My Account")
        self.add_widget(self.page)

        self.mfa_setup = None #{"secret", "uri"} while two-step login is being set up

    def on_pre_enter(self, *args):
        self.mfa_setup = None
        self.refresh()

    def refresh(self, message=None):
        #message: (text, success) to show at the top after the page is rebuilt
        self.page.clear()

        try:
            user = client.get_current_user()
        except ApiError as error:
            self.page.add_item(make_wrapped_text(f"Couldn't load your account: {error}", 15, RED))
            return

        self.message = make_message_label()
        self.page.add_item(self.message)

        if message:
            show_message(self.message, *message)

        #profile
        profile = make_card(spacing=4)
        profile.add_widget(make_text(user["username"], 24, TEXT, 34, bold=True))
        profile.add_widget(make_text(user["email"], 15, MUTED, 22))

        if user["is_admin"]:
            profile.add_widget(make_text("Administrator", 14, PRIMARY, 22, bold=True))

        profile.add_widget(make_detail_row("Points", str(user["points"]), label_width=110))
        self.page.add_item(profile)

        self.page.add_item(self.make_pass_card(user))
        self.page.add_item(self.make_notifications_card(user))
        self.page.add_item(self.make_mfa_card(user))

        #buttons
        if user["is_admin"]:
            admin_button = make_secondary_button("Admin Tools")
            admin_button.bind(on_press=self.go_to_admin)
            self.page.add_item(admin_button)

        logout_button = make_button("Log Out", color=RED)
        logout_button.bind(on_press=self.log_out)
        self.page.add_item(logout_button)

    #----- parking pass -----

    def make_pass_card(self, user):
        card = make_card(spacing=8)
        card.add_widget(make_section_title("Parking pass"))

        parking_pass = user["parking_pass"]

        if parking_pass:
            text = f"{parking_pass['type']}, expires {format_date(parking_pass['expiration_date'])}"
        else:
            text = "You haven't added a parking pass. Add it so lots for your pass are recommended first."

        card.add_widget(make_wrapped_text(text, 15, TEXT))

        row = make_row(44, spacing=10)

        self.pass_type = make_dropdown(parking_pass["type"] if parking_pass else NO_PASS, [NO_PASS] + PASS_TYPES)
        self.pass_expiration = make_input("Expires (YYYY-MM-DD)")
        self.pass_expiration.text = parking_pass["expiration_date"] if parking_pass else ""

        save = make_button("Save pass", height=44, font_size=15)
        save.size_hint_x = None
        save.width = px(130)
        save.bind(on_press=self.save_pass)

        row.add_widget(self.pass_type)
        row.add_widget(self.pass_expiration)
        row.add_widget(save)
        card.add_widget(row)
        return card

    def save_pass(self, instance):
        pass_type = None if self.pass_type.text == NO_PASS else self.pass_type.text

        try:
            client.set_parking_pass(pass_type, self.pass_expiration.text.strip() or None)
        except ApiError as error:
            show_message(self.message, str(error))
            self.page.scroll_to_top()
            return

        self.refresh(("Parking pass saved." if pass_type else "Parking pass removed.", True))

    #----- notifications -----

    def make_notifications_card(self, user):
        card = make_card(spacing=6)
        card.add_widget(make_section_title("Notifications"))

        preferences = user["notification_preferences"]

        for key, text in NOTIFICATION_OPTIONS:
            row = make_row(40)
            row.add_widget(make_text(text, 15, TEXT, 40, shorten=True))

            switch = Switch(active=preferences.get(key, False), size_hint_x=None, width=px(90))
            switch.bind(active=lambda instance, value, key=key: self.set_preference(key, value))
            row.add_widget(switch)

            card.add_widget(row)

        return card

    def set_preference(self, key, value):
        try:
            client.update_notification_preferences({key: value})
        except ApiError as error:
            show_message(self.message, f"Couldn't save that setting: {error}")
            return

        show_message(self.message, "Notification settings saved.", success=True)

    #----- two-step login (MFA) -----

    def make_mfa_card(self, user):
        card = make_card(spacing=8)
        card.add_widget(make_section_title("Two-step login"))

        if user["mfa_enabled"]:
            card.add_widget(make_wrapped_text(
                "[b]On.[/b] Logging in needs your password and a 6-digit code from your authenticator app.",
                15, GREEN_DARK
            ))
            self.mfa_code = make_input("6-digit code, to turn it off")
            button = make_secondary_button("Turn off two-step login")
            button.bind(on_press=self.disable_mfa)

        elif self.mfa_setup:
            card.add_widget(make_wrapped_text(
                "1. In an authenticator app (Google Authenticator, Microsoft Authenticator, Authy...), "
                "add an account with this setup key:", 15, TEXT
            ))

            key = TextInput( #read-only but selectable, so it can be copied
                text=" ".join(self.mfa_setup["secret"][i:i + 4] for i in range(0, len(self.mfa_setup["secret"]), 4)),
                readonly=True, multiline=False, size_hint_y=None, height=px(44), font_size=px(18),
                padding=[px(14), px(10)]
            )
            card.add_widget(key)
            card.add_widget(make_wrapped_text("2. Type the 6-digit code the app shows:", 15, TEXT))

            self.mfa_code = make_input("6-digit code")
            button = make_button("Turn on two-step login")
            button.bind(on_press=self.enable_mfa)

        else:
            card.add_widget(make_wrapped_text(
                "Off. Turn it on to also need a code from your phone when logging in.", 15, MUTED
            ))
            button = make_secondary_button("Set up two-step login")
            button.bind(on_press=self.start_mfa_setup)
            card.add_widget(button)
            return card

        self.mfa_code.bind(on_text_validate=lambda instance: button.dispatch("on_press"))
        card.add_widget(self.mfa_code)
        card.add_widget(button)
        return card

    def start_mfa_setup(self, instance):
        try:
            self.mfa_setup = client.start_mfa_setup()
        except ApiError as error:
            show_message(self.message, str(error))
            return

        self.refresh()

    def enable_mfa(self, instance):
        try:
            client.enable_mfa(self.mfa_code.text)
        except ApiError as error:
            show_message(self.message, str(error))
            self.page.scroll_to_top()
            return

        self.mfa_setup = None
        self.refresh(("Two-step login is on.", True))

    def disable_mfa(self, instance):
        code = self.mfa_code.text

        def turn_off():
            try:
                client.disable_mfa(code)
            except ApiError as error:
                show_message(self.message, str(error))
                self.page.scroll_to_top()
                return

            self.refresh(("Two-step login is off.", True))

        confirm("Turn off two-step login? Your account will only be protected by your password.",
                turn_off, yes_text="Turn off")

    #----- other -----

    def go_to_admin(self, instance):
        self.manager.current = "admin"

    def log_out(self, instance):
        client.logout()
        App.get_running_app().show_login()
