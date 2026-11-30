#profile, parking pass, notification settings, admin tools link, log out

from kivy.uix.screenmanager import Screen
from kivy.uix.switch import Switch
from kivy.app import App

from api import client, ApiError
from widgets.ui import (
    TEXT, MUTED, PRIMARY, RED, px, ScrollPage, make_text, make_wrapped_text, make_card, make_row,
    make_detail_row, make_section_title, make_button, make_secondary_button,
    make_message_label, show_message, format_date
)

#(preference key from the api, text shown to the user)
NOTIFICATION_OPTIONS = [
    ("lot_full", "Alert me when my usual lots are almost full"),
    ("events", "Alert me about events that affect parking"),
    ("rewards", "Tell me about new reward offers"),
]


class AccountScreen(Screen):
    def __init__(self, **kwargs):
            super().__init__(**kwargs)

            self.page = ScrollPage("My Account")
            self.add_widget(self.page)

    def on_pre_enter(self, *args):
        self.refresh()

    def refresh(self):
        self.page.clear()

        try:
            user = client.get_current_user()
        except ApiError as error:
            self.page.add_item(make_wrapped_text(f"Couldn't load your account: {error}", 15, RED))
            return

        self.message = make_message_label()
        self.page.add_item(self.message)

        #profile
        profile = make_card(spacing=4)
        profile.add_widget(make_text(user["username"], 24, TEXT, 34, bold=True))
        profile.add_widget(make_text(user["email"], 15, MUTED, 22))

        if user["is_admin"]:
            profile.add_widget(make_text("Administrator", 14, PRIMARY, 22, bold=True))

        self.page.add_item(profile)

        #details
        parking_pass = user["parking_pass"]

        if parking_pass:
            pass_text = f"{parking_pass['type']}, expires {format_date(parking_pass['expiration_date'])}"
        else:
            pass_text = "No parking pass"

        details = make_card(spacing=6)
        details.add_widget(make_section_title("Details"))
        details.add_widget(make_detail_row("Points", str(user["points"]), label_width=110))
        details.add_widget(make_detail_row("Parking pass", pass_text, label_width=110))
        self.page.add_item(details)

        #notifications
        notifications = make_card(spacing=6)
        notifications.add_widget(make_section_title("Notifications"))

        preferences = user["notification_preferences"]

        for key, text in NOTIFICATION_OPTIONS:
            row = make_row(40)
            row.add_widget(make_text(text, 15, TEXT, 40, shorten=True))

            switch = Switch(active=preferences.get(key, False), size_hint_x=None, width=px(90))
            switch.bind(active=lambda instance, value, key=key: self.set_preference(key, value))
            row.add_widget(switch)

            notifications.add_widget(row)

        self.page.add_item(notifications)

        #buttons
        if user["is_admin"]:
            admin_button = make_secondary_button("Admin Tools")
            admin_button.bind(on_press=self.go_to_admin)
            self.page.add_item(admin_button)

        logout_button = make_button("Log Out", color=RED)
        logout_button.bind(on_press=self.log_out)
        self.page.add_item(logout_button)

    def set_preference(self, key, value):
        try:
            client.update_notification_preferences({key: value})
        except ApiError as error:
            show_message(self.message, f"Couldn't save that setting: {error}")
            return

        show_message(self.message, "Notification settings saved.", success=True)

    def go_to_admin(self, instance):
        self.manager.current = "admin"

    def log_out(self, instance):
        client.logout()
        App.get_running_app().show_login()
