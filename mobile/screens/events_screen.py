#list of upcoming events that may affect parking: name, date, time, and affected lots

from kivy.uix.screenmanager import Screen
from kivy.uix.widget import Widget

from mobile.api import client, ApiError
from mobile.widgets.ui import (
    TEXT, MUTED, RED, px, ScrollPage, make_text, make_wrapped_text, make_card, make_row,
    make_detail_row, make_chip, format_date, format_time_range
)


class EventsScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.page = ScrollPage("Events", "Upcoming events that may make parking harder")
        self.add_widget(self.page)

    def on_pre_enter(self, *args):
        self.refresh()

    def refresh(self):
        self.page.clear()

        try:
            events = client.get_events()
            lots_by_id = {lot["id"]: lot for lot in client.get_lots()}
        except ApiError as error:
            self.page.add_item(make_wrapped_text(f"Couldn't load events: {error}", 15, RED))
            return

        if not events:
            self.page.add_item(make_text("No upcoming events.", 15, MUTED, 30))
            return

        for event in events:
            self.page.add_item(make_event_card(event, lots_by_id))


def make_event_card(event, lots_by_id):
    card = make_card(padding=18, spacing=6)

    card.add_widget(make_text(event["name"], 19, TEXT, 30, bold=True, shorten=True))
    if event.get("location"):
        card.add_widget(make_detail_row("Where", event["location"]))

    card.add_widget(make_detail_row("Date", format_date(event["date"])))
    card.add_widget(make_detail_row("Time", format_time_range(event["start_time"], event["end_time"])))

    #affected lots as little tags
    lots_row = make_row(30, spacing=8)

    label = make_text("Lots", 14, MUTED, 30)
    label.size_hint_x = None
    label.width = px(70)
    lots_row.add_widget(label)

    for lot_id in event["lot_ids"]:
        lot = lots_by_id.get(lot_id)

        if lot:
            lots_row.add_widget(make_chip(lot["name"]))

    lots_row.add_widget(Widget()) #empty space so the tags stay on the left
    card.add_widget(lots_row)

    return card
