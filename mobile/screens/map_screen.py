#the campus map, with the recommended lot for where you're going, live-update status and a color legend on top

import threading
from datetime import datetime

from kivy.clock import Clock
from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.stencilview import StencilView
from kivy.uix.widget import Widget

from mobile.api import client, ApiError
from mobile.widgets.map_canvas import ParkingMap
from mobile.widgets.lot_popup import LotPopup
from mobile.widgets.ui import (
    BACKGROUND, CARD, MUTED, TEXT, GREEN, ORANGE, RED, GREEN_LIGHT, GREEN_DARK, RED_LIGHT,
    px, add_background, make_text, make_row, make_button, make_secondary_button, make_dropdown,
    make_section_title, make_wrapped_text, Dialog, format_time
)

#how often the map asks for new lot data while it's on screen (real-time updates by polling)
LIVE_REFRESH_SECONDS = 3

ANYWHERE = "Anywhere on campus"

LEGEND = [
    ("Open", GREEN),
    ("Filling up", ORANGE),
    ("Almost full", RED),
]


class MapScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.recommended = [] #best lots first, for where the user is going
        self.live_updates = None
        self.fetching = False #a background update is already on its way
        self.last_available = {} #lot id -> open spaces at the last update, to show changes

        layout = BoxLayout(orientation="vertical")
        add_background(layout, BACKGROUND)

        #top bar, row 1: where you're going + the recommended lot
        top_bar = BoxLayout(orientation="vertical", size_hint_y=None, height=px(92), padding=[px(12), px(6)])
        add_background(top_bar, CARD)

        row = make_row(44, spacing=10)

        going_to = make_text("Going to", 15, MUTED, 44)
        going_to.size_hint_x = None
        going_to.width = px(70)
        row.add_widget(going_to)

        self.destination = make_dropdown(ANYWHERE, [ANYWHERE], width=270, height=40)
        self.destination.bind(text=lambda instance, value: self.refresh())
        row.add_widget(self.destination)

        self.recommended_button = make_button("", height=40, font_size=16)
        self.recommended_button.bind(on_press=self.recommended_pressed)
        row.add_widget(self.recommended_button)

        self.options_button = make_secondary_button("Other options")
        self.options_button.size_hint_x = None
        self.options_button.width = px(150)
        self.options_button.height = px(40)
        self.options_button.bind(on_press=self.show_options)
        row.add_widget(self.options_button)

        #row 2: live status + legend
        status_row = make_row(30, spacing=12)

        self.live_label = make_text("", 14, MUTED, 30)
        status_row.add_widget(self.live_label)
        status_row.add_widget(make_legend())

        top_bar.add_widget(row)
        top_bar.add_widget(status_row)

        #StencilView clips the map so that when you pan/zoom it doesn't draw over the header
        viewport = StencilView()

        self.parking_map = ParkingMap()
        viewport.add_widget(self.parking_map)

        layout.add_widget(top_bar)
        layout.add_widget(viewport)

        self.add_widget(layout)

    def on_pre_enter(self, *args):
        if len(self.destination.values) <= 1:
            self.load_buildings()

        self.refresh()

    def on_enter(self, *args):
        #keep the map up to date while it's showing
        self.live_updates = Clock.schedule_interval(lambda dt: self.update_in_background(), LIVE_REFRESH_SECONDS)

    def on_leave(self, *args):
        if self.live_updates:
            self.live_updates.cancel()
            self.live_updates = None

    def load_buildings(self):
        try:
            buildings = client.get_buildings()
        except ApiError:
            return #the map still works, just without destinations. tried again next time

        self.destination.values = [ANYWHERE] + [building["name"] for building in buildings]

    def chosen_destination(self):
        return None if self.destination.text == ANYWHERE else self.destination.text

    #----- getting data -----

    def fetch(self):
        #(lots, recommended lots, error message or None)
        try:
            lots = client.get_lots()
            recommended = client.get_recommended_lots(limit=3, destination=self.chosen_destination())
            return lots, recommended, None
        except ApiError as error:
            return None, None, str(error)

    def refresh(self):
        #update right now (when the page opens, after checking in, ...)
        self.show(*self.fetch())

    def update_in_background(self):
        #the regular live updates ask the server on a background thread, so a slow network never
        #makes the map stutter (NFR-3.1.1: 60 fps)
        if self.fetching:
            return

        self.fetching = True

        def work():
            result = self.fetch()
            Clock.schedule_once(lambda dt: self.finish_background_update(result))

        threading.Thread(target=work, daemon=True).start()

    def finish_background_update(self, result):
        self.fetching = False

        if self.manager and self.manager.current == self.name:
            self.show(*result)

    #----- showing it -----

    def show(self, lots, recommended, error):
        if error:
            #NFR-3.2.8: show an error message if the map data fails to load
            self.recommended = []
            self.recommended_button.text = f"Couldn't load parking data ({error}) Tap to retry."
            self.recommended_button.background_color = RED_LIGHT
            self.recommended_button.color = RED
            self.live_label.text = "[color=d9402f][b]OFFLINE[/b][/color]  showing the last data received"
            return

        #how much each lot changed since the last update (shown on the lot for a moment)
        changes = {
            lot["id"]: lot["available"] - self.last_available[lot["id"]]
            for lot in lots
            if lot["id"] in self.last_available
        }

        self.last_available = {lot["id"]: lot["available"] for lot in lots}

        self.parking_map.show_lots(lots, on_lot_click=self.open_lot, changes=changes)
        self.update_live_label(lots)

        self.recommended = recommended
        self.recommended_button.background_color = GREEN_LIGHT
        self.recommended_button.color = GREEN_DARK

        if not recommended:
            self.recommended_button.text = "All lots are full right now"
            return

        lot = recommended[0]
        text = f"Recommended: [b]{lot['name']}[/b]  ·  {lot['available']} open"

        if "walk_minutes" in lot:
            text += f"  ·  {lot['walk_minutes']} min walk"

        if lot["reward_points"]:
            text += f"  ·  +{lot['reward_points']} pts"

        if not lot["matches_pass"]:
            text += f"  ·  needs {lot['pass_type']} pass"

        self.recommended_button.text = text

    def update_live_label(self, lots):
        now = format_time(datetime.now().strftime("%H:%M"))
        text = f"[color=339e52][b]LIVE[/b][/color]  updated {now}"

        #demo mode: the traffic simulation says what it's doing (Ctrl+R)
        mode = getattr(client, "traffic_mode", "normal")

        if mode not in ("normal", "off"):
            text = f"[color=339e52][b]LIVE[/b][/color]  simulating {mode}"

        offline = [lot["name"] for lot in lots if lot.get("data_stale")]

        if offline:
            text += f"   [color=e88a17][b]{len(offline)} lot sensor{'s' * (len(offline) != 1)} not reporting[/b][/color]"

        self.live_label.text = text

    #----- buttons -----

    def recommended_pressed(self, instance):
        if self.recommended:
            self.open_lot(self.recommended[0])
        else:
            self.refresh() #retry after an error

    def show_options(self, instance):
        #the best few lots, so other good choices are as easy to see as the top one (Meeting 4)
        dialog = Dialog(width=480)
        destination = self.chosen_destination()

        dialog.add_item(make_section_title(f"Best lots for {destination}" if destination else "Best lots right now"))

        if not self.recommended:
            dialog.add_item(make_wrapped_text("No lots have open spaces right now.", 15, MUTED))

        for rank, lot in enumerate(self.recommended, start=1):
            details = [f"{lot['available']} open"]

            if "walk_minutes" in lot:
                details.append(f"{lot['walk_minutes']} min walk")

            if lot["reward_points"]:
                details.append(f"+{lot['reward_points']} pts")

            details.append(f"{lot['pass_type']} pass")

            button = make_button(
                f"{rank}. [b]{lot['name']}[/b]   ·   {'  ·  '.join(details)}",
                color=GREEN_LIGHT if rank == 1 else BACKGROUND, text_color=TEXT, height=50, font_size=15
            )
            button.bind(on_press=lambda instance, lot=lot: (dialog.dismiss(), self.open_lot(lot)))
            dialog.add_item(button)

        close = make_secondary_button("Close")
        close.bind(on_press=lambda instance: dialog.dismiss())
        dialog.add_item(close)
        dialog.open()

    def open_lot(self, lot):
        LotPopup(lot, on_change=self.refresh).open()


def make_legend():
    legend = BoxLayout(size_hint_x=None, spacing=px(10))
    width = 0

    for text, color in LEGEND:
        item_width = px(26 + 8 * len(text))

        item = BoxLayout(size_hint_x=None, width=item_width, spacing=px(6))

        square = Widget(size_hint=(None, None), size=(px(14), px(14)), pos_hint={"center_y": 0.5})
        add_background(square, color, radius=3)

        item.add_widget(square)
        item.add_widget(make_text(text, 14, MUTED, 30))

        legend.add_widget(item)
        width += item_width + px(10)

    legend.width = width
    return legend
