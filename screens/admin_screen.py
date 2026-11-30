#admin tools (FR-5): update lot availability, add events, add rewards.
#only reachable from the account page for admin users, and the api double-checks is_admin

from kivy.uix.screenmanager import Screen

from api import client, ApiError
from widgets.ui import (
    TEXT, LIGHT_GRAY, px, ScrollPage, make_text, make_card, make_row, make_section_title,
    make_input, make_button, make_primary_button, make_link_button, make_message_label,
    show_message
)


class AdminScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.page = ScrollPage("Admin Tools", "Update parking lots, events, and rewards")
        self.add_widget(self.page)

        back_button = make_link_button("< Back to My Account")
        back_button.bind(on_press=self.go_back)

        self.message = make_message_label()

        #lots (rebuilt every time the data changes)
        self.lots_card = make_card(spacing=8)

        #add event form
        self.event_name = make_input("Event name")
        self.event_date = make_input("Date (YYYY-MM-DD)")
        self.event_start = make_input("Start time (HH:MM, 24-hour)")
        self.event_end = make_input("End time (HH:MM, 24-hour)")
        self.event_lots = make_input("Affected lots (e.g. Lot A, Lot C)")

        add_event_button = make_primary_button("Add Event")
        add_event_button.bind(on_press=self.add_event)

        event_card = make_card()
        event_card.add_widget(make_section_title("Add an event"))

        for widget in [self.event_name, self.event_date, self.event_start,
                       self.event_end, self.event_lots, add_event_button]:
            event_card.add_widget(widget)

        #add reward form
        self.reward_name = make_input("Reward name")
        self.reward_description = make_input("Description")
        self.reward_points = make_input("Points required")

        add_reward_button = make_primary_button("Add Reward")
        add_reward_button.bind(on_press=self.add_reward)

        reward_card = make_card()
        reward_card.add_widget(make_section_title("Add a reward"))

        for widget in [self.reward_name, self.reward_description, self.reward_points, add_reward_button]:
            reward_card.add_widget(widget)

        for widget in [back_button, self.message, self.lots_card, event_card, reward_card]:
            self.page.add_item(widget)

    def on_pre_enter(self, *args):
        self.message.text = ""
        self.refresh_lots()

    def refresh_lots(self):
        self.lots_card.clear_widgets()
        self.lots_card.add_widget(make_section_title("Parking lot availability"))

        try:
            lots = client.get_lots()
        except ApiError as error:
            show_message(self.message, str(error))
            return

        for lot in lots:
            row = make_row(36, spacing=6)

            name = make_text(lot["name"], 15, TEXT, 36, bold=True, shorten=True)
            name.size_hint_x = None
            name.width = px(170)
            row.add_widget(name)

            row.add_widget(make_text(f"{lot['available']} / {lot['total']} open", 15, TEXT, 36))

            for change in [-5, -1, 1, 5]:
                button = make_button(f"{change:+d}", color=LIGHT_GRAY, text_color=TEXT, height=36, font_size=15)
                button.size_hint_x = None
                button.width = px(54)
                button.bind(on_press=lambda instance, lot=lot, change=change: self.change_availability(lot, change))
                row.add_widget(button)

            self.lots_card.add_widget(row)

    def change_availability(self, lot, change):
        new_available = max(0, min(lot["total"], lot["available"] + change))

        try:
            client.update_lot_availability(lot["id"], new_available)
        except ApiError as error:
            show_message(self.message, str(error))
            return

        self.refresh_lots()

    def add_event(self, instance):
        #turn "Lot A, Lot C" into lot ids
        try:
            lots_by_name = {lot["name"].lower(): lot["id"] for lot in client.get_lots()}
        except ApiError as error:
            show_message(self.message, str(error))
            return

        lot_ids = []

        for name in self.event_lots.text.split(","):
            name = name.strip()

            if not name:
                continue

            if name.lower() not in lots_by_name:
                show_message(self.message, f'There is no lot called "{name}".')
                return

            lot_ids.append(lots_by_name[name.lower()])

        try:
            event = client.add_event(
                name=self.event_name.text,
                event_date=self.event_date.text,
                start_time=self.event_start.text,
                end_time=self.event_end.text,
                lot_ids=lot_ids
            )
        except ApiError as error:
            show_message(self.message, str(error))
            self.page.scroll_to_top()
            return

        for field in [self.event_name, self.event_date, self.event_start, self.event_end, self.event_lots]:
            field.text = ""

        show_message(self.message, f"Added the event \"{event['name']}\".", success=True)
        self.page.scroll_to_top()

    def add_reward(self, instance):
        try:
            points = int(self.reward_points.text.strip())
        except ValueError:
            show_message(self.message, "Points required must be a whole number.")
            self.page.scroll_to_top()
            return

        try:
            reward = client.add_reward(
                name=self.reward_name.text,
                description=self.reward_description.text,
                points_required=points
            )
        except ApiError as error:
            show_message(self.message, str(error))
            self.page.scroll_to_top()
            return

        for field in [self.reward_name, self.reward_description, self.reward_points]:
            field.text = ""

        show_message(self.message, f"Added the reward \"{reward['name']}\".", success=True)
        self.page.scroll_to_top()

    def go_back(self, instance):
        self.manager.current = "account"
