#the campus map with a "recommended lot" bar and a color legend on top

from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.stencilview import StencilView
from kivy.uix.widget import Widget

from api import client, ApiError
from widgets.map_canvas import ParkingMap
from widgets.lot_popup import LotPopup
from widgets.ui import (
    BACKGROUND, CARD, MUTED, GREEN, ORANGE, RED, GREEN_LIGHT, GREEN_DARK, RED_LIGHT,
    px, add_background, make_text, make_row, make_button
)

LEGEND = [
    ("Open", GREEN),
    ("Filling up", ORANGE),
    ("Almost full", RED),
]


class MapScreen(Screen):
    def __init__(self, **kwargs):
            super().__init__(**kwargs)

            self.recommended_lot = None

            layout = BoxLayout(orientation="vertical")
            add_background(layout, BACKGROUND)

            #top bar: recommended lot + legend
            top_bar = make_row(56, spacing=12, padding=[12, 8])
            add_background(top_bar, CARD)

            self.recommended_button = make_button("", height=40, font_size=16)
            self.recommended_button.bind(on_press=self.recommended_pressed)
            top_bar.add_widget(self.recommended_button)

            top_bar.add_widget(make_legend())

            #StencilView clips the map so that when you pan/zoom it
            #doesn't draw over the header
            viewport = StencilView()

            self.parking_map = ParkingMap()
            viewport.add_widget(self.parking_map)

            layout.add_widget(top_bar)
            layout.add_widget(viewport)

            self.add_widget(layout)

    def on_pre_enter(self, *args):
        self.refresh()

    def refresh(self):
        #get the latest lot data and redraw the lots
        try:
            lots = client.get_lots()
            recommended = client.get_recommended_lots(limit=1)
        except ApiError as error:
            #NFR-3.2.8: show an error message if the map data fails to load
            self.recommended_lot = None
            self.recommended_button.text = f"Couldn't load parking data ({error}). Tap to retry."
            self.recommended_button.background_color = RED_LIGHT
            self.recommended_button.color = RED
            return

        self.parking_map.show_lots(lots, on_lot_click=self.open_lot)

        self.recommended_button.background_color = GREEN_LIGHT
        self.recommended_button.color = GREEN_DARK

        if recommended:
            lot = recommended[0]
            self.recommended_lot = lot

            text = f"Recommended: [b]{lot['name']}[/b]  ·  {lot['available']} open"

            if lot["reward_points"]:
                text += f"  ·  +{lot['reward_points']} pts"

            self.recommended_button.text = text
        else:
            self.recommended_lot = None
            self.recommended_button.text = "All lots are full right now"

    def recommended_pressed(self, instance):
        if self.recommended_lot:
            self.open_lot(self.recommended_lot)
        else:
            self.refresh() #retry after an error

    def open_lot(self, lot):
        LotPopup(lot, on_change=self.refresh).open()


def make_legend():
    legend = BoxLayout(size_hint_x=None, spacing=px(10))
    width = 0

    for text, color in LEGEND:
        item_width = px(26 + 8 * len(text))

        item = BoxLayout(size_hint_x=None, width=item_width, spacing=px(6))

        square = Widget(size_hint=(None, None), size=(px(16), px(16)), pos_hint={"center_y": 0.5})
        add_background(square, color, radius=3)

        item.add_widget(square)
        item.add_widget(make_text(text, 15, MUTED, 40))

        legend.add_widget(item)
        width += item_width + px(10)

    legend.width = width
    return legend
