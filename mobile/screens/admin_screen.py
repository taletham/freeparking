#admin tools (FR-5: administrators maintain parking information):
#lot sizes and pass types, events, rewards, and the prediction model.
#only reachable from the account page for admin users, and the backend double-checks is_admin

from kivy.clock import Clock
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.screenmanager import Screen
from kivy.uix.togglebutton import ToggleButton
from kivy.uix.widget import Widget

from mobile.api import client, ApiError, PASS_TYPES
from mobile.widgets.ui import (
    BACKGROUND, CARD, TEXT, MUTED, PRIMARY, WHITE, RED, LIGHT_GRAY, px, ScrollPage, add_background,
    make_text, make_wrapped_text, make_card, make_row, make_section_title, make_input, make_button,
    make_primary_button, make_secondary_button, make_small_button, make_link_button, make_dropdown,
    make_message_label, show_message, confirm, format_short_date, format_time_range, time_ago
)

MODEL_CHECK_SECONDS = 3 #while the model retrains, check every few seconds whether it's done


class AdminScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.page = ScrollPage("Admin Tools", "Update parking lots, events, rewards, and the prediction model")
        self.add_widget(self.page)

        self.editing_event = None #the event being edited (None = adding a new one)
        self.editing_reward = None
        self.model_check = None

        back_button = make_link_button("< Back to My Account")
        back_button.bind(on_press=self.go_back)

        self.message = make_message_label()

        #cards that are rebuilt whenever their data changes
        self.lots_card = make_card(spacing=8)
        self.model_card = make_card(spacing=6)
        self.events_card = make_card(spacing=8)
        self.rewards_card = make_card(spacing=8)

        #event form
        self.event_name = make_input("Event name")
        self.event_location = make_input("Location (e.g. Frost Arena)")
        self.event_date = make_input("Date (YYYY-MM-DD)")
        self.event_start = make_input("Start time (HH:MM, 24-hour)")
        self.event_end = make_input("End time (HH:MM, 24-hour)")
        self.event_lot_picker = GridLayout(cols=4, spacing=px(6), size_hint_y=None)
        self.event_lot_picker.bind(minimum_height=self.event_lot_picker.setter("height"))
        self.event_save = make_primary_button("Add Event")
        self.event_save.bind(on_press=self.save_event)
        self.event_cancel = make_secondary_button("Cancel editing")
        self.event_cancel.bind(on_press=lambda instance: self.reset_event_form())

        #reward form
        self.reward_name = make_input("Reward name")
        self.reward_description = make_input("Description")
        self.reward_points = make_input("Points required")
        self.reward_save = make_primary_button("Add Reward")
        self.reward_save.bind(on_press=self.save_reward)
        self.reward_cancel = make_secondary_button("Cancel editing")
        self.reward_cancel.bind(on_press=lambda instance: self.reset_reward_form())

        for widget in [back_button, self.message, self.lots_card, self.events_card,
                       self.rewards_card, self.model_card]:
            self.page.add_item(widget)

    def on_pre_enter(self, *args):
        self.message.text = ""
        self.lots = []
        self.refresh_lots()
        self.reset_event_form()
        self.reset_reward_form()
        self.refresh_model()

    def on_leave(self, *args):
        if self.model_check:
            self.model_check.cancel()
            self.model_check = None

    def error(self, text):
        show_message(self.message, text)
        self.page.scroll_to_top()

    def success(self, text):
        show_message(self.message, text, success=True)
        self.page.scroll_to_top()

    #----- lots -----

    def refresh_lots(self):
        self.lots_card.clear_widgets()
        self.lots_card.add_widget(make_section_title("Parking lots"))
        self.lots_card.add_widget(make_wrapped_text(
            "Change how many spaces each lot has and which parking pass it requires. "
            "Open spaces come from each lot's sensors.",
            14, MUTED
        ))

        try:
            self.lots = client.get_lots()
        except ApiError as error:
            self.error(str(error))
            return

        for lot in self.lots:
            self.lots_card.add_widget(self.make_lot_editor(lot))

    def make_lot_editor(self, lot):
        #one gray box per lot: name + counts on top, total buttons and pass type below
        editor = BoxLayout(orientation="vertical", size_hint_y=None, padding=px(12), spacing=px(6))
        editor.bind(minimum_height=editor.setter("height"))
        add_background(editor, BACKGROUND, radius=8)

        top_row = make_row(32)
        top_row.add_widget(make_text(lot["name"], 16, TEXT, 32, bold=True, shorten=True))

        status = f"{lot['available']} open of {lot['total']} spaces  ·  sensor updated {time_ago(lot['last_updated'])}"
        top_row.add_widget(make_text(status, 14, RED if lot["data_stale"] else MUTED, 32, halign="right"))
        editor.add_widget(top_row)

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

        pass_picker = make_dropdown(lot["pass_type"], PASS_TYPES, width=220)
        pass_picker.background_color = CARD
        pass_picker.bind(text=lambda instance, value: self.change_pass_type(lot, value))
        controls.add_widget(pass_picker)

        editor.add_widget(controls)
        return editor

    def change_total(self, lot, change):
        try:
            client.update_lot(lot["id"], total=max(1, lot["total"] + change))
        except ApiError as error:
            self.error(str(error))
            return

        self.refresh_lots()

    def change_pass_type(self, lot, pass_type):
        if pass_type == lot["pass_type"]:
            return

        try:
            client.update_lot(lot["id"], pass_type=pass_type)
        except ApiError as error:
            self.error(str(error))
            return

        show_message(self.message, f"{lot['name']} now requires a {pass_type} pass.", success=True)
        Clock.schedule_once(lambda dt: self.refresh_lots()) #rebuild after the dropdown has finished closing

    #----- events -----

    def reset_event_form(self, event=None):
        #event=None: empty form for a new event. otherwise: fill the form to edit that event
        self.editing_event = event

        self.event_name.text = event["name"] if event else ""
        self.event_location.text = event.get("location", "") if event else ""
        self.event_date.text = event["date"] if event else ""
        self.event_start.text = event["start_time"] if event else ""
        self.event_end.text = event["end_time"] if event else ""

        self.event_lot_picker.clear_widgets()
        chosen = set(event["lot_ids"]) if event else set()

        for lot in self.lots:
            toggle = ToggleButton(
                text=lot["name"], state="down" if lot["id"] in chosen else "normal",
                size_hint_y=None, height=px(38), font_size=px(13), shorten=True,
                background_normal="", background_down="", color=TEXT
            )
            toggle.lot_id = lot["id"]
            toggle.bind(size=toggle.setter("text_size"), state=self.update_toggle_look)
            toggle.halign = "center"
            toggle.valign = "middle"
            self.update_toggle_look(toggle, toggle.state)
            self.event_lot_picker.add_widget(toggle)

        self.event_save.text = "Save changes" if event else "Add Event"
        self.refresh_events()

    @staticmethod
    def update_toggle_look(toggle, state):
        toggle.background_color = PRIMARY if state == "down" else LIGHT_GRAY
        toggle.color = WHITE if state == "down" else TEXT

    def refresh_events(self):
        card = self.events_card
        card.clear_widgets()
        card.add_widget(make_section_title("Events"))

        try:
            events = client.get_events()
        except ApiError as error:
            card.add_widget(make_wrapped_text(f"Couldn't load events: {error}", 14, RED))
            events = []

        lot_names = {lot["id"]: lot["name"] for lot in self.lots}

        for event in events:
            row = make_row(40, spacing=8)
            lots = ", ".join(lot_names.get(lot_id, "?") for lot_id in event["lot_ids"])
            row.add_widget(make_text(
                f"[b]{format_short_date(event['date'])}[/b]  {event['name']}  ·  "
                f"{format_time_range(event['start_time'], event['end_time'])}  ·  [color=737a8c]{lots}[/color]",
                14, TEXT, 40, shorten=True
            ))

            edit = make_small_button("Edit")
            edit.bind(on_press=lambda instance, event=event: self.reset_event_form(event))
            delete = make_small_button("Delete", text_color=RED)
            delete.bind(on_press=lambda instance, event=event: self.delete_event(event))

            row.add_widget(edit)
            row.add_widget(delete)
            card.add_widget(row)

        if not events:
            card.add_widget(make_text("No upcoming events.", 14, MUTED, 26))

        title = f"Editing \"{self.editing_event['name']}\"" if self.editing_event else "Add an event"
        card.add_widget(make_text(title, 16, TEXT, 34, bold=True))

        for widget in [self.event_name, self.event_location, self.event_date, self.event_start, self.event_end]:
            card.add_widget(widget)

        card.add_widget(make_text("Lots this event will make busier:", 14, MUTED, 24))
        card.add_widget(self.event_lot_picker)
        card.add_widget(self.event_save)

        if self.editing_event:
            card.add_widget(self.event_cancel)

    def save_event(self, instance):
        fields = dict(
            name=self.event_name.text,
            location=self.event_location.text,
            event_date=self.event_date.text,
            start_time=self.event_start.text,
            end_time=self.event_end.text,
            lot_ids=[toggle.lot_id for toggle in self.event_lot_picker.children[::-1] if toggle.state == "down"],
        )

        try:
            if self.editing_event:
                event = client.update_event(self.editing_event["id"], **fields)
                self.success(f"Saved the event \"{event['name']}\".")
            else:
                event = client.add_event(**fields)
                self.success(f"Added the event \"{event['name']}\". Users with event alerts on were notified.")
        except ApiError as error:
            self.error(str(error))
            return

        self.reset_event_form()

    def delete_event(self, event):
        def delete():
            try:
                client.delete_event(event["id"])
            except ApiError as error:
                self.error(str(error))
                return

            self.success(f"Deleted the event \"{event['name']}\".")
            self.reset_event_form()

        confirm(f"Delete the event \"{event['name']}\"?", delete)

    #----- rewards -----

    def reset_reward_form(self, reward=None):
        self.editing_reward = reward

        self.reward_name.text = reward["name"] if reward else ""
        self.reward_description.text = reward["description"] if reward else ""
        self.reward_points.text = str(reward["points_required"]) if reward else ""

        self.reward_save.text = "Save changes" if reward else "Add Reward"
        self.refresh_rewards()

    def refresh_rewards(self):
        card = self.rewards_card
        card.clear_widgets()
        card.add_widget(make_section_title("Rewards"))

        try:
            rewards = client.get_rewards()
        except ApiError as error:
            card.add_widget(make_wrapped_text(f"Couldn't load rewards: {error}", 14, RED))
            rewards = []

        for reward in rewards:
            row = make_row(40, spacing=8)
            row.add_widget(make_text(
                f"[b]{reward['name']}[/b]  ·  {reward['points_required']} pts  ·  "
                f"[color=737a8c]{reward['description']}[/color]",
                14, TEXT, 40, shorten=True
            ))

            edit = make_small_button("Edit")
            edit.bind(on_press=lambda instance, reward=reward: self.reset_reward_form(reward))
            delete = make_small_button("Delete", text_color=RED)
            delete.bind(on_press=lambda instance, reward=reward: self.delete_reward(reward))

            row.add_widget(edit)
            row.add_widget(delete)
            card.add_widget(row)

        title = f"Editing \"{self.editing_reward['name']}\"" if self.editing_reward else "Add a reward"
        card.add_widget(make_text(title, 16, TEXT, 34, bold=True))

        for widget in [self.reward_name, self.reward_description, self.reward_points, self.reward_save]:
            card.add_widget(widget)

        if self.editing_reward:
            card.add_widget(self.reward_cancel)

    def save_reward(self, instance):
        try:
            points = int(self.reward_points.text.strip())
        except ValueError:
            self.error("Points required must be a whole number.")
            return

        fields = dict(name=self.reward_name.text, description=self.reward_description.text, points_required=points)

        try:
            if self.editing_reward:
                reward = client.update_reward(self.editing_reward["id"], **fields)
                self.success(f"Saved the reward \"{reward['name']}\".")
            else:
                reward = client.add_reward(**fields)
                self.success(f"Added the reward \"{reward['name']}\". Users with reward alerts on were notified.")
        except ApiError as error:
            self.error(str(error))
            return

        self.reset_reward_form()

    def delete_reward(self, reward):
        def delete():
            try:
                client.delete_reward(reward["id"])
            except ApiError as error:
                self.error(str(error))
                return

            self.success(f"Deleted the reward \"{reward['name']}\". Past redemptions are kept.")
            self.reset_reward_form()

        confirm(f"Delete the reward \"{reward['name']}\"? Users won't be able to redeem it anymore.", delete)

    #----- prediction model -----

    def refresh_model(self):
        card = self.model_card
        card.clear_widgets()
        card.add_widget(make_section_title("Prediction model"))

        try:
            status = client.get_model_status()
        except ApiError as error:
            card.add_widget(make_wrapped_text(f"Couldn't load the model's status: {error}", 14, RED))
            return

        metrics = status["metrics"]
        history = status["history"]

        if metrics:
            source = "real parking history" if metrics.get("data_source") == "database" else "simulated parking history"
            accuracy = metrics["accuracy_within_10_percent"]

            card.add_widget(make_wrapped_text(
                f"Trained {time_ago(metrics['trained_at'])} on {source} "
                f"({metrics.get('history_readings', 0):,} hourly readings).\n"
                f"Accuracy: [b]{accuracy:.0%}[/b] of predictions within 10% of the lot's size "
                f"(at least 75% required).",
                14, TEXT
            ))
        else:
            card.add_widget(make_wrapped_text("The model hasn't been trained yet.", 14, RED))

        if history["readings"]:
            stored = (f"{history['readings']:,} real readings stored, from "
                      f"{format_short_date(history['first'][:10])} to {format_short_date(history['last'][:10])}.")
        else:
            stored = ("No real readings stored yet. They're saved as the lots' sensors report, or can be imported "
                      "(python -m prediction.import_history). With 14+ days of them, the model learns from real data.")

        card.add_widget(make_wrapped_text(stored, 14, MUTED))

        if status["last_error"]:
            card.add_widget(make_wrapped_text(f"Last retraining failed: {status['last_error']}", 14, RED))

        button = make_secondary_button("Retraining... (this takes a little while)" if status["training"] else "Retrain now")
        button.disabled = status["training"]
        button.bind(on_press=self.retrain)
        card.add_widget(button)

        #keep checking until a retraining run finishes
        if status["training"] and self.model_check is None:
            self.model_check = Clock.schedule_interval(lambda dt: self.check_model(), MODEL_CHECK_SECONDS)

    def check_model(self):
        try:
            training = client.get_model_status()["training"]
        except ApiError:
            return

        if not training:
            self.model_check.cancel()
            self.model_check = None
            self.refresh_model()

    def retrain(self, instance):
        try:
            client.retrain_model()
        except ApiError as error:
            self.error(str(error))
            return

        self.refresh_model()

    def go_back(self, instance):
        self.manager.current = "account"
