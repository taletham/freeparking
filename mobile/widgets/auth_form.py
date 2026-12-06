#layout for the login and signup pages: a big white card centered on a gray background.
#the card grows with the window so it never looks tiny, and the page scrolls if the
#window is too short to fit the card

from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView

from mobile.widgets.ui import (
    BACKGROUND, CARD, TEXT, MUTED, px, add_background, make_text, make_spacer,
    make_input, make_button, make_link_button, make_message_label
)

#sizes used for everything on the auth pages (bigger than the rest of the app)
INPUT_HEIGHT = 58
INPUT_FONT = 19
BUTTON_HEIGHT = 60
BUTTON_FONT = 20

#card width = this fraction of the window width, kept between the min and max (design units)
CARD_WIDTH_FRACTION = 0.55
CARD_MIN_WIDTH = 380
CARD_MAX_WIDTH = 640


class AuthPage(BoxLayout):
    def __init__(self, title, subtitle, **kwargs):
        super().__init__(**kwargs)

        add_background(self, BACKGROUND)

        scroll = ScrollView(do_scroll_x=False, bar_width=px(6))

        #holds the card in the middle. at least as tall as the window, taller if the card needs it
        self.centerer = AnchorLayout(
            anchor_x="center",
            anchor_y="center",
            size_hint_y=None,
            padding=px(20)
        )

        #white card. its height grows to fit whatever is added to it
        self.card = BoxLayout(
            orientation="vertical",
            size_hint=(None, None),
            width=px(CARD_MIN_WIDTH),
            padding=[px(48), px(36)],
            spacing=px(14)
        )

        self.card.bind(minimum_height=self.card.setter("height"))
        add_background(self.card, CARD, radius=16)

        self.centerer.add_widget(self.card)
        scroll.add_widget(self.centerer)
        self.add_widget(scroll)

        self.bind(size=self.update_layout)
        self.card.bind(height=self.update_layout)

        self.add_header(title, subtitle)

    def add_header(self, title, subtitle):
        #big title + subtitle at the top of the card (call again after clearing the card)
        self.add_to_card(make_text(title, 40, TEXT, 56, bold=True, halign="center"))
        self.add_to_card(make_text(subtitle, 19, MUTED, 28, halign="center"))
        self.add_to_card(make_spacer(6))

    def update_layout(self, *args):
        width = self.width * CARD_WIDTH_FRACTION
        self.card.width = max(px(CARD_MIN_WIDTH), min(px(CARD_MAX_WIDTH), width, self.width - px(40)))
        self.centerer.height = max(self.height, self.card.height + px(40))

    def add_to_card(self, widget):
        self.card.add_widget(widget)


#bigger versions of the shared widgets, for the auth pages

def make_auth_input(hint, password=False):
    return make_input(hint, password=password, height=INPUT_HEIGHT, font_size=INPUT_FONT)


def make_auth_button(text):
    return make_button(text, height=BUTTON_HEIGHT, font_size=BUTTON_FONT)


def make_auth_link(text):
    return make_link_button(text, height=44, font_size=17)


def make_auth_message():
    return make_message_label(font_size=16)
