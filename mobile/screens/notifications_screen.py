#the user's notifications (lot almost full, new events, new rewards), newest first.
#opening this page marks them all as read

from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.screenmanager import Screen

from mobile.api import client, ApiError
from mobile.widgets.ui import (
    TEXT, MUTED, RED, PRIMARY, CHIP_BACKGROUND, CARD, px, ScrollPage, add_background, make_text,
    make_wrapped_text, make_row, time_ago
)

TYPE_LABELS = {"lot_full": "Lot almost full", "events": "Event", "rewards": "New reward"}


class NotificationsScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.page = ScrollPage("Alerts", "Choose which alerts you get on the Account page")
        self.add_widget(self.page)

    def on_pre_enter(self, *args):
        self.refresh()

    def refresh(self):
        self.page.clear()

        try:
            inbox = client.get_notifications()

            if inbox["unread"]:
                client.mark_notifications_read()
        except ApiError as error:
            self.page.add_item(make_wrapped_text(f"Couldn't load your alerts: {error}", 15, RED))
            return

        App.get_running_app().main_screen.header.set_unread(0)

        if not inbox["notifications"]:
            self.page.add_item(make_text("No alerts yet.", 15, MUTED, 30))
            return

        for notification in inbox["notifications"]:
            self.page.add_item(make_notification_card(notification))


def make_notification_card(notification):
    card = BoxLayout(orientation="vertical", size_hint_y=None, padding=[px(18), px(12)], spacing=px(4))
    card.bind(minimum_height=card.setter("height"))

    #unread ones have a light blue background
    add_background(card, CARD if notification["read"] else CHIP_BACKGROUND, radius=12)

    top = make_row(26, spacing=8)
    top.add_widget(make_text(TYPE_LABELS.get(notification["type"], "Alert"), 14, PRIMARY, 26, bold=True))
    top.add_widget(make_text(time_ago(notification["sent_time"]), 13, MUTED, 26, halign="right"))

    card.add_widget(top)
    card.add_widget(make_wrapped_text(notification["message"], 15, TEXT))
    return card
