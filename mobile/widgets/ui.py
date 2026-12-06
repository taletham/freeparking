#shared look for every screen: sizes, colors, text, buttons, cards, pages, and date/time formatting.
#change something here and it changes everywhere.

from datetime import datetime

from kivy.animation import Animation
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner, SpinnerOption
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivy.graphics import Color, RoundedRectangle

from data.constants import ALMOST_FULL, PLENTY_OF_SPACE

#----- size -----
#every size in the app is written in "design units" and goes through px().
#px() follows the screen's DPI (so the app looks the same on a laptop, a 4K monitor,
#or a projector) and multiplies by UI_SCALE, which makes the whole app bigger or smaller.
#while the app is running: Ctrl + / Ctrl - / Ctrl 0 change UI_SCALE, F11 toggles fullscreen.
#the helpers below all call px() themselves, so pass them plain numbers.
UI_SCALE = 1.25
MIN_UI_SCALE = 0.6
MAX_UI_SCALE = 2.5


def px(value):
    return dp(value) * UI_SCALE


def scale_padding(padding):
    #padding can be one number or a list like [horizontal, vertical]
    if isinstance(padding, (list, tuple)):
        return [px(value) for value in padding]

    return px(padding)


#----- colors (r, g, b, a) -----

BACKGROUND = (0.94, 0.95, 0.97, 1)
CARD = (1, 1, 1, 1)
TEXT = (0.13, 0.15, 0.2, 1)
MUTED = (0.45, 0.48, 0.55, 1)
WHITE = (1, 1, 1, 1)
LIGHT_GRAY = (0.93, 0.94, 0.96, 1)

HEADER = (0.11, 0.2, 0.4, 1)
HEADER_ACTIVE = (1, 1, 1, 0.15)

PRIMARY = (0.18, 0.42, 0.85, 1)
PRIMARY_HEX = "2e6bd9" #same blue, for [color] markup in text
CHIP_BACKGROUND = (0.88, 0.92, 0.99, 1)

GREEN = (0.2, 0.62, 0.32, 1)
ORANGE = (0.93, 0.55, 0.1, 1)
RED = (0.85, 0.25, 0.2, 1)
GREEN_LIGHT = (0.9, 0.97, 0.91, 1)
GREEN_DARK = (0.12, 0.45, 0.22, 1)
RED_LIGHT = (0.99, 0.92, 0.91, 1)


def status_for(available, total):
    #returns (label, color) for a lot depending on how empty it is (thresholds shared with the backend)
    percent_open = available / total if total else 0

    if percent_open >= PLENTY_OF_SPACE:
        return "Plenty of space", GREEN

    if percent_open >= ALMOST_FULL:
        return "Filling up", ORANGE

    return "Almost full", RED


#----- backgrounds -----

def add_background(widget, color, radius=0):
    #draws a (rounded) colored rectangle behind a widget and keeps it in place.
    #note: don't use this directly on a Screen (screens use their own coordinates),
    #put a layout inside the screen and give that the background instead
    with widget.canvas.before:
        Color(*color)
        rect = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[px(radius)])

    def update(*args):
        rect.pos = widget.pos
        rect.size = widget.size

    widget.bind(pos=update, size=update)


#----- text -----

def make_text(text, font_size=15, color=TEXT, height=24, bold=False, halign="left", **kwargs):
    #one line of text with a fixed height
    label = Label(
        text=text,
        markup=True,
        font_size=px(font_size),
        color=color,
        bold=bold,
        halign=halign,
        valign="middle",
        size_hint_y=None,
        height=px(height),
        **kwargs
    )

    label.bind(size=label.setter("text_size")) #needed so halign/shorten work
    return label


def make_wrapped_text(text, font_size=15, color=TEXT, bold=False, halign="left"):
    #text that wraps onto multiple lines and grows to fit
    label = Label(
        text=text,
        markup=True,
        font_size=px(font_size),
        color=color,
        bold=bold,
        halign=halign,
        valign="top",
        size_hint_y=None
    )

    def fit_height(*args):
        #no text = no space taken up (e.g. an empty message label)
        label.height = label.texture_size[1] if label.text else 0

    label.bind(width=lambda instance, width: setattr(instance, "text_size", (width, None)))
    label.bind(texture_size=fit_height, text=fit_height)
    fit_height()
    return label


def make_section_title(text):
    return make_text(text, 18, TEXT, 30, bold=True)


def make_message_label(font_size=14):
    #empty until show_message is called. used for errors and success messages
    return make_wrapped_text("", font_size, RED)


def show_message(label, text, success=False):
    label.color = GREEN_DARK if success else RED
    label.text = text


def make_chip(text, color=CHIP_BACKGROUND, text_color=PRIMARY):
    #small rounded tag, e.g. the lots an event affects
    chip = Label(
        text=text,
        font_size=px(13),
        bold=True,
        color=text_color,
        size_hint=(None, None),
        size=(px(76), px(26)),
        pos_hint={"center_y": 0.5}
    )

    #as wide as the text plus some padding
    chip.bind(texture_size=lambda instance, size: setattr(instance, "width", size[0] + px(20)))

    add_background(chip, color, radius=6)
    return chip


#----- layout -----

def make_spacer(height):
    return Widget(size_hint_y=None, height=px(height))


def make_row(height, spacing=10, padding=0):
    #horizontal row with a fixed height
    return BoxLayout(
        orientation="horizontal",
        size_hint_y=None,
        height=px(height),
        spacing=px(spacing),
        padding=scale_padding(padding)
    )


def make_detail_row(label, value, label_width=70):
    #"Label    value" on one line
    row = make_row(26)

    name = make_text(label, 14, MUTED, 26)
    name.size_hint_x = None
    name.width = px(label_width)

    row.add_widget(name)
    row.add_widget(make_text(value, 15, TEXT, 26, shorten=True))
    return row


def make_card(padding=20, spacing=10):
    #white rounded box that grows to fit whatever is added to it
    card = BoxLayout(
        orientation="vertical",
        size_hint_y=None,
        padding=scale_padding(padding),
        spacing=px(spacing)
    )

    card.bind(minimum_height=card.setter("height"))
    add_background(card, CARD, radius=12)
    return card


class ScrollPage(BoxLayout):
    #gray page with a title at the top and a scrollable column of items
    def __init__(self, title, subtitle="", **kwargs):
        super().__init__(orientation="vertical", **kwargs)

        add_background(self, BACKGROUND)

        self.scroll = ScrollView(do_scroll_x=False, bar_width=px(6))

        self.column = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            padding=[px(24), px(20)],
            spacing=px(14)
        )

        self.column.bind(minimum_height=self.column.setter("height"))

        self.scroll.add_widget(self.column)
        self.add_widget(self.scroll)

        self.title = make_text(title, 28, TEXT, 40, bold=True)
        self.subtitle = make_text(subtitle, 15, MUTED, 22) if subtitle else None

        self.clear()

    def clear(self):
        #remove everything except the title
        self.column.clear_widgets()
        self.column.add_widget(self.title)

        if self.subtitle:
            self.column.add_widget(self.subtitle)

    def add_item(self, widget):
        self.column.add_widget(widget)

    def scroll_to_top(self):
        self.scroll.scroll_y = 1


#----- inputs and buttons -----

def make_input(hint, password=False, height=44, font_size=16):
    vertical_padding = (px(height) - px(font_size) * 1.25) / 2 #keeps the text vertically centered

    return TextInput(
        hint_text=hint,
        password=password,
        multiline=False, #single line, Enter key "submits"
        write_tab=False, #Tab moves to the next field instead of typing a tab
        size_hint_y=None,
        height=px(height),
        font_size=px(font_size),
        padding=[px(14), vertical_padding, px(14), vertical_padding]
    )


def make_button(text, color=PRIMARY, text_color=WHITE, height=46, font_size=17, bold=True):
    #flat colored button. slightly fades when pressed, more when disabled
    button = Button(
        text=text,
        markup=True,
        bold=bold,
        font_size=px(font_size),
        color=text_color,
        disabled_color=text_color,
        size_hint_y=None,
        height=px(height),
        background_normal="",
        background_down="",
        background_disabled_normal="",
        background_disabled_down="",
        background_color=color
    )

    def update_look(*args):
        if button.disabled:
            button.opacity = 0.5
        elif button.state == "down":
            button.opacity = 0.8
        else:
            button.opacity = 1

    button.bind(state=update_look, disabled=update_look)
    return button


def make_primary_button(text):
    return make_button(text)


def make_secondary_button(text):
    return make_button(text, color=LIGHT_GRAY, text_color=TEXT)


def make_link_button(text, height=36, font_size=15):
    #no background, just text, e.g. "Don't have an account? Sign up"
    return make_button(text, color=(0, 0, 0, 0), text_color=MUTED, height=height, font_size=font_size, bold=False)


def make_small_button(text, color=LIGHT_GRAY, text_color=TEXT, width=90):
    #compact button for rows in a list, e.g. "Edit" / "Delete"
    button = make_button(text, color=color, text_color=text_color, height=36, font_size=14)
    button.size_hint_x = None
    button.width = px(width)
    return button


class DropdownOption(SpinnerOption):
    #the choices in every dropdown, sized like the rest of the app
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.font_size = px(15)
        self.height = px(42)
        self.shorten = True
        self.bind(size=self.setter("text_size"))
        self.halign = "left"
        self.valign = "middle"
        self.padding = [px(12), 0]


def make_dropdown(text, values, width=None, height=42, font_size=15):
    #a button that opens a list of choices. bind(text=...) to hear about changes
    dropdown = Spinner(
        text=text,
        values=values,
        option_cls=DropdownOption,
        size_hint_y=None,
        height=px(height),
        font_size=px(font_size),
        color=TEXT,
        background_normal="",
        background_color=LIGHT_GRAY,
        shorten=True
    )

    dropdown.bind(size=dropdown.setter("text_size"))
    dropdown.halign = "center"
    dropdown.valign = "middle"

    if width:
        dropdown.size_hint_x = None
        dropdown.width = px(width)

    return dropdown


#----- dialogs -----

class Dialog(ModalView):
    #centered white card on a dimmed background. add things with add_item
    def __init__(self, width=440, **kwargs):
        super().__init__(
            size_hint=(None, None),
            width=min(px(width), Window.width - px(20)),
            background_color=(0, 0, 0, 0),
            overlay_color=(0, 0, 0, 0.45),
            **kwargs
        )

        self.card = make_card(padding=22, spacing=12)

        scroll = ScrollView(do_scroll_x=False, bar_width=px(6))
        scroll.add_widget(self.card)
        self.add_widget(scroll)

        #as tall as its content, but scrolls if the window is too short
        self.card.bind(height=lambda instance, height: setattr(self, "height", min(height, Window.height - px(20))))

    def add_item(self, widget):
        self.card.add_widget(widget)


def confirm(message, on_yes, yes_text="Delete", yes_color=RED):
    #"are you sure?" dialog. on_yes is called only if the user agrees
    dialog = Dialog()
    dialog.add_item(make_wrapped_text(message, 16, TEXT))

    buttons = make_row(46)
    cancel = make_secondary_button("Cancel")
    yes = make_button(yes_text, color=yes_color)

    cancel.bind(on_press=lambda instance: dialog.dismiss())
    yes.bind(on_press=lambda instance: (dialog.dismiss(), on_yes()))

    buttons.add_widget(cancel)
    buttons.add_widget(yes)
    dialog.add_item(buttons)
    dialog.open()


def show_toast(text, seconds=5):
    #a short message that slides in at the top of the window and disappears by itself
    #(used for new notifications)
    toast = Label(
        text=text,
        markup=True,
        font_size=px(15),
        color=WHITE,
        size_hint=(None, None),
        halign="center",
        valign="middle",
        padding=[px(18), px(12)]
    )

    toast.text_size = (min(px(520), Window.width - px(40)), None)
    toast.texture_update()
    toast.size = toast.texture_size
    toast.pos = ((Window.width - toast.width) / 2, Window.height - toast.height - px(70))
    toast.opacity = 0

    add_background(toast, HEADER, radius=10)
    Window.add_widget(toast)

    Animation(opacity=1, duration=0.2).start(toast)

    def remove(dt):
        animation = Animation(opacity=0, duration=0.4)
        animation.bind(on_complete=lambda *args: Window.remove_widget(toast))
        animation.start(toast)

    Clock.schedule_once(remove, seconds)
    toast.bind(on_touch_down=lambda instance, touch: instance.collide_point(*touch.pos) and remove(0))


#----- dates and times (the api uses "YYYY-MM-DD" and 24-hour "HH:MM") -----

def format_date(iso_date):
    #"2026-12-03" -> "Thursday, December 3, 2026"
    day = datetime.strptime(iso_date, "%Y-%m-%d")
    return f"{day:%A}, {day:%B} {day.day}, {day.year}"


def format_short_date(iso_date):
    #"2026-12-03" -> "Dec 3"
    day = datetime.strptime(iso_date, "%Y-%m-%d")
    return f"{day:%b} {day.day}"


def format_time(time_text):
    #"18:00" -> "6:00 PM"
    time = datetime.strptime(time_text, "%H:%M")
    hour = time.hour % 12 or 12
    return f"{hour}:{time.minute:02d} {'AM' if time.hour < 12 else 'PM'}"


def format_time_range(start_time, end_time):
    return f"{format_time(start_time)} - {format_time(end_time)}"


def time_ago(iso_datetime):
    #"2026-12-05T14:30:00" -> "just now" / "5 min ago" / "3 hours ago" / "Dec 5"
    if not iso_datetime:
        return "never"

    moment = datetime.fromisoformat(iso_datetime)
    seconds = (datetime.now() - moment).total_seconds()

    if seconds < 60:
        return "just now"

    if seconds < 3600:
        return f"{int(seconds // 60)} min ago"

    if seconds < 86400:
        hours = int(seconds // 3600)
        return f"{hours} hour{'s' * (hours != 1)} ago"

    return f"{moment:%b} {moment.day}"
