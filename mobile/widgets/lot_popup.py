#the popup that opens when you click a lot on the map

from kivy.core.window import Window
from kivy.uix.modalview import ModalView
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget
from kivy.graphics import Color, RoundedRectangle

from mobile.api import client, ApiError
from mobile.widgets.ui import (
    TEXT, MUTED, GREEN, ORANGE, LIGHT_GRAY, GREEN_LIGHT, GREEN_DARK, time_ago,
    px, status_for, add_background, make_text, make_wrapped_text, make_card, make_row, make_chip,
    make_button, make_primary_button, make_message_label, show_message,
    format_time, format_short_date, format_time_range
)

POPUP_WIDTH = 460 #design units


class LotPopup(ModalView):
    def __init__(self, lot, on_change=None, **kwargs):
        #on_change: called after the user checks in, so the map can refresh
        super().__init__(
            size_hint=(None, None),
            width=min(px(POPUP_WIDTH), Window.width - px(20)),
            background_color=(0, 0, 0, 0), #hide the default popup background, the card draws its own
            **kwargs
        )

        self.lot = lot
        self.on_change = on_change

        available = lot["available"]
        total = lot["total"]
        status_text, status_color = status_for(available, total)
        percent_full = round(100 * (1 - available / total)) if total else 100

        card = make_card(padding=24, spacing=10)

        #popup is as tall as the card, but scrolls if the window is too short to fit it
        scroll = ScrollView(do_scroll_x=False, bar_width=px(6))
        scroll.add_widget(card)

        card.bind(height=lambda instance, height: setattr(
            self, "height", min(height, Window.height - px(20))
        ))

        #name + status
        header = make_row(36)
        header.add_widget(make_text(lot["name"], 24, TEXT, 36, bold=True))
        header.add_widget(make_text(status_text, 15, status_color, 36, bold=True, halign="right"))
        card.add_widget(header)

        #which parking pass this lot requires
        pass_row = make_row(30, spacing=8)

        pass_label = make_text("Pass required", 15, MUTED, 30)
        pass_label.size_hint_x = None
        pass_label.width = px(115)

        pass_row.add_widget(pass_label)
        pass_row.add_widget(make_chip(lot["pass_type"]))
        pass_row.add_widget(Widget()) #empty space so the tag stays on the left
        card.add_widget(pass_row)

        #current capacity
        card.add_widget(make_text(
            f"[size={round(px(40))}][b]{available}[/b][/size]   of {total} spaces open  ·  {percent_full}% full",
            15, TEXT, 52
        ))

        card.add_widget(CapacityBar(percent_full / 100, status_color))

        #how fresh the count is (it comes from the lot's sensors)
        if lot.get("data_stale"):
            card.add_widget(make_wrapped_text(
                f"[b]This lot's sensor last reported {time_ago(lot.get('last_updated'))}[/b], "
                "so the count may be out of date.", 14, ORANGE
            ))
        else:
            freshness = f"Updated {time_ago(lot.get('last_updated'))}"

            if "walk_minutes" in lot:
                freshness += f"  ·  about a {lot['walk_minutes']} min walk to where you're going"

            card.add_widget(make_text(freshness, 13, MUTED, 20))

        #predicted availability for the next few hours
        card.add_widget(make_text("Predicted availability", 15, TEXT, 26, bold=True))
        card.add_widget(self.make_forecast())

        #upcoming events at this lot
        events = self.get_events_here()

        if events:
            card.add_widget(make_text("Upcoming events here", 15, TEXT, 26, bold=True))

            for event in events:
                card.add_widget(make_wrapped_text(
                    f"[b]{format_short_date(event['date'])}[/b]   {event['name']}, "
                    f"{format_time_range(event['start_time'], event['end_time'])}",
                    14, TEXT
                ))

        #reward offer, only for lots that aren't busy
        if lot["reward_points"]:
            reward = make_row(52, padding=[12, 4])
            add_background(reward, GREEN_LIGHT, radius=8)

            reward.add_widget(make_wrapped_text(
                f"[b]+{lot['reward_points']} reward points[/b] when you park here. "
                f"This lot isn't busy right now!",
                14, GREEN_DARK
            ))

            card.add_widget(reward)

        #check-in result / errors
        self.message = make_message_label()
        card.add_widget(self.message)

        #buttons
        buttons = make_row(46)

        self.check_in_button = make_button("I parked here", color=GREEN)
        self.check_in_button.disabled = available == 0
        self.check_in_button.bind(on_press=self.check_in)

        close_button = make_primary_button("Close")
        close_button.bind(on_press=self.dismiss)

        buttons.add_widget(self.check_in_button)
        buttons.add_widget(close_button)
        card.add_widget(buttons)

        self.add_widget(scroll)

    def make_forecast(self):
        try:
            predictions = client.get_predictions(self.lot["id"])
        except ApiError:
            return make_text("Predictions aren't available right now.", 14, MUTED, 24)

        forecast = make_row(64, spacing=8)

        time_slots = [{"time": None, "available": self.lot["available"]}] + predictions

        for slot in time_slots:
            _, slot_color = status_for(slot["available"], self.lot["total"])
            time_text = format_time(slot["time"]) if slot["time"] else "Now"

            column = BoxLayout(orientation="vertical", padding=[0, px(8)])
            add_background(column, LIGHT_GRAY, radius=8)

            column.add_widget(make_text(time_text, 13, MUTED, 20, halign="center"))
            column.add_widget(make_text(str(slot["available"]), 20, slot_color, 26, bold=True, halign="center"))

            forecast.add_widget(column)

        return forecast

    def get_events_here(self, limit=2):
        try:
            events = client.get_events()
        except ApiError:
            return []

        return [event for event in events if self.lot["id"] in event["lot_ids"]][:limit]

    def check_in(self, instance):
        try:
            result = client.check_in(self.lot["id"])
        except ApiError as error:
            show_message(self.message, str(error))
            return

        points = result["points_earned"]

        if points:
            show_message(self.message, f"You're checked in! You earned {points} points.", success=True)
        else:
            show_message(self.message, "You're checked in! This lot is busy right now, so no points this time.",
                         success=True)

        self.check_in_button.disabled = True

        if self.on_change:
            self.on_change()


class CapacityBar(Widget):
    #gray track with a colored part showing how full the lot is
    def __init__(self, fraction, color, **kwargs):
        super().__init__(size_hint_y=None, height=px(12), **kwargs)

        self.fraction = fraction

        with self.canvas:
            Color(*LIGHT_GRAY)
            self.track = RoundedRectangle(radius=[px(6)])

            Color(*color)
            self.fill = RoundedRectangle(radius=[px(6)])

        self.bind(pos=self.update, size=self.update)

    def update(self, *args):
        self.track.pos = self.pos
        self.track.size = self.size

        self.fill.pos = self.pos
        self.fill.size = (self.width * self.fraction, self.height)
