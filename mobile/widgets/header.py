from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button

from mobile.widgets.ui import HEADER, HEADER_ACTIVE, WHITE, px, add_background, make_text

#(screen name, button text) for each tab in the header
TABS = [
    ("map", "Map"),
    ("events", "Events"),
    ("rewards", "Rewards"),
    ("notifications", "Alerts"),
    ("account", "Account"),
]


class Header(BoxLayout):
    def __init__(self, screen_manager, **kwargs):
        super().__init__(
            orientation="horizontal",
            size_hint_y=None,
            height=px(56),
            padding=[px(12), px(6)],
            spacing=px(4),
            **kwargs
        )

        self.screen_manager = screen_manager

        add_background(self, HEADER)

        title = make_text("FreeParKing", 20, WHITE, 44, bold=True)
        title.size_hint_x = None
        title.width = px(140)
        self.add_widget(title)

        self.tab_buttons = {}

        for screen_name, text in TABS:
            button = Button(
                text=text,
                markup=True,
                bold=True,
                font_size=px(16),
                background_normal="",
                background_down="",
                background_color=(0, 0, 0, 0)
            )

            button.bind(
                on_press=lambda instance, name=screen_name: self.go_to_screen(name)
            )

            self.tab_buttons[screen_name] = button
            self.add_widget(button)

        #highlight the right tab whenever the screen changes
        screen_manager.bind(current=self.highlight_current_tab)
        self.highlight_current_tab()

    def set_unread(self, count):
        #shows how many unread notifications there are on the Alerts tab
        button = self.tab_buttons["notifications"]
        button.text = f"Alerts ({count})" if count else "Alerts"

    def go_to_screen(self, screen_name):
        self.screen_manager.current = screen_name

    def highlight_current_tab(self, *args):
        current = self.screen_manager.current

        if current == "admin": #admin tools are opened from the account page
            current = "account"

        for screen_name, button in self.tab_buttons.items():
            active = screen_name == current

            button.background_color = HEADER_ACTIVE if active else (0, 0, 0, 0)
            button.color = WHITE if active else (1, 1, 1, 0.7)
