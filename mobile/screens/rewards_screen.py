#points balance, rewards you can redeem, and your redemption history

from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout

from mobile.api import client, ApiError
from mobile.widgets.ui import (
    CARD, TEXT, MUTED, PRIMARY, RED, px, ScrollPage, add_background, make_text, make_wrapped_text,
    make_card, make_row, make_section_title, make_button, make_message_label, show_message,
    format_short_date
)


class RewardsScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.page = ScrollPage("Rewards", "Park in less busy lots to earn points")
        self.add_widget(self.page)

        self.message = None #(text, success) to show at the top after redeeming

    def on_pre_enter(self, *args):
        self.message = None
        self.refresh()

    def refresh(self):
        self.page.clear()

        try:
            user = client.get_current_user()
            rewards = client.get_rewards()
            history = client.get_redemptions()
        except ApiError as error:
            self.page.add_item(make_wrapped_text(f"Couldn't load rewards: {error}", 15, RED))
            return

        if self.message:
            label = make_message_label()
            show_message(label, *self.message)
            self.page.add_item(label)

        #points balance
        balance = make_card()
        balance.add_widget(make_text("Your points", 15, MUTED, 22))
        balance.add_widget(make_text(str(user["points"]), 44, PRIMARY, 56, bold=True))
        balance.add_widget(make_wrapped_text(
            "Earn points by checking in at lots with a green reward banner on the map.",
            14, MUTED
        ))
        self.page.add_item(balance)

        #rewards
        self.page.add_item(make_section_title("Available rewards"))

        for reward in rewards:
            self.page.add_item(self.make_reward_card(reward, user["points"]))

        #history
        self.page.add_item(make_section_title("Redemption history"))

        history_card = make_card(spacing=6)

        if not history:
            history_card.add_widget(make_text("You haven't redeemed any rewards yet.", 15, MUTED, 26))

        for redemption in history:
            history_card.add_widget(make_history_row(redemption))

        self.page.add_item(history_card)

    def make_reward_card(self, reward, points):
        card = make_row(80, spacing=12, padding=[16, 14])
        add_background(card, CARD, radius=12)

        info = BoxLayout(orientation="vertical")
        info.add_widget(make_text(reward["name"], 17, TEXT, 26, bold=True, shorten=True))
        info.add_widget(make_text(reward["description"], 14, MUTED, 22, shorten=True))
        card.add_widget(info)

        cost = make_text(f"{reward['points_required']} pts", 16, PRIMARY, 52, bold=True, halign="right")
        cost.size_hint_x = None
        cost.width = px(90)
        card.add_widget(cost)

        missing = reward["points_required"] - points

        button = make_button("Redeem" if missing <= 0 else f"Need {missing} more", height=52, font_size=15)
        button.size_hint_x = None
        button.width = px(140)
        button.disabled = missing > 0
        button.bind(on_press=lambda instance: self.redeem(reward))
        card.add_widget(button)

        return card

    def redeem(self, reward):
        try:
            client.redeem_reward(reward["id"])
        except ApiError as error:
            self.message = (str(error), False)
        else:
            self.message = (f"You redeemed {reward['name']}! Show this screen to claim it.", True)

        self.refresh()
        self.page.scroll_to_top() #so the message is visible


def make_history_row(redemption):
    row = make_row(26)

    day = make_text(format_short_date(redemption["date"]), 14, MUTED, 26)
    day.size_hint_x = None
    day.width = px(70)

    cost = make_text(f"-{redemption['points_spent']} pts", 15, RED, 26, halign="right")
    cost.size_hint_x = None
    cost.width = px(90)

    row.add_widget(day)
    row.add_widget(make_text(redemption["reward_name"], 15, TEXT, 26, shorten=True))
    row.add_widget(cost)
    return row
