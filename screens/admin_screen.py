#admin tools (FR-5): update lot availability, add events, add rewards.
#only reachable from the account page for admin users, and the api double-checks is_admin

from kivy.clock import Clock
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.screenmanager import Screen
from kivy.uix.spinner import Spinner, SpinnerOption
from kivy.uix.widget import Widget

from api import client, ApiError, PASS_TYPES
from widgets.ui import (
    BACKGROUND, CARD, TEXT, MUTED, px, ScrollPage, add_background, make_text,
    make_wrapped_text, make_card, make_row, make_section_title, make_input, make_button,
    make_primary_button, make_link_button, make_message_label, show_message
)


class PassTypeOption(SpinnerOption):
    #the choices in the pass type dropdown, sized like the rest of the app
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.font_size = px(15)
        self.height = px(42)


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
        self.lots_card.add_widget(make_section_title("Parking lots"))
        self.lots_card.add_widget(make_wrapped_text(
            "Change how many spaces each lot has and which parking pass it requires. "
            "Open spaces come from live parking data.",
            14, MUTED
        ))

        try:
            lots = client.get_lots()
        except ApiError as error:
            show_message(self.message, str(error))
            return

        for lot in lots:
            self.lots_card.add_widget(self.make_lot_editor(lot))

    def make_lot_editor(self, lot):
        #one gray box per lot: name + counts on top, total buttons and pass type below
        editor = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            padding=px(12),
            spacing=px(6)
        )

        editor.bind(minimum_height=editor.setter("height"))
        add_background(editor, BACKGROUND, radius=8)

        #name + counts
        top_row = make_row(32)
        top_row.add_widget(make_text(lot["name"], 16, TEXT, 32, bold=True, shorten=True))
        top_row.add_widget(make_text(
            f"{lot['available']} open of {lot['total']} spaces", 15, MUTED, 32, halign="right"
        ))
        editor.add_widget(top_row)

        #total spaces buttons + pass type dropdown
        controls = make_row(42, spacing=6)

        total_label = make_text("Total spaces", 15, TEXT, 42)
        total_label.size_hint_x = None
        total_label.width = px(110)
        controls.add_widget(total_label)

        for change in [-10, -1, 1, 10]:
            button = make_button(f"{change:+d}", color=CARD, text_color=TEXT, height=42, font_size=15)
            button.size_hint_x = None
            button.width = px(58)
            button.bind(on_press=lambda instance, change=change: self.change_total(lot, change))
            controls.add_widget(button)

        controls.add_widget(Widget()) #empty space between the two groups

        pass_label = make_text("Pass type", 15, TEXT, 42, halign="right")
        pass_label.size_hint_x = None
        pass_label.width = px(90)
        controls.add_widget(pass_label)

        pass_picker = Spinner(
            text=lot["pass_type"],
            values=PASS_TYPES,
            option_cls=PassTypeOption,
            size_hint_x=None,
            width=px(220),
            font_size=px(15),
            color=TEXT,
            background_normal="",
            background_color=CARD
        )

        pass_picker.bind(text=lambda instance, value: self.change_pass_type(lot, value))
        controls.add_widget(pass_picker)

        editor.add_widget(controls)
        return editor

    def change_total(self, lot, change):
        new_total = max(1, lot["total"] + change)

        try:
            client.update_lot(lot["id"], total=new_total)
        except ApiError as error:
            show_message(self.message, str(error))
            return

        self.refresh_lots()

    def change_pass_type(self, lot, pass_type):
        if pass_type == lot["pass_type"]:
            return

        try:
            client.update_lot(lot["id"], pass_type=pass_type)
        except ApiError as error:
            show_message(self.message, str(error))
            return

        show_message(self.message, f"{lot['name']} now requires a {pass_type} pass.", success=True)

        #rebuild after the dropdown has finished closing
        Clock.schedule_once(lambda dt: self.refresh_lots())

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
