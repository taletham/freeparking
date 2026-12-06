from kivy.uix.widget import Widget
from kivy.graphics import Color, Rectangle
from kivy.uix.scatter import Scatter
from kivy.graphics.transformation import Matrix
from kivy.uix.button import Button
from kivy.core.text import Label as CoreLabel

from data import data_file
from data.buildings import load_buildings
from data.roads import load_roads
from mobile.widgets.ui import px, status_for

#size of the whole campus map, in map pixels (matches data_files/*.txt)
MAP_WIDTH = 4025
MAP_HEIGHT = 3200

#where the map starts: zoomed in a bit, centered on Briggs Library.
#zoom levels are multiplied by px(1) so map text grows along with the rest of the app
INITIAL_ZOOM = 0.45
MAX_ZOOM = 3
INITIAL_CENTER = (1622, 1695)

#map colors
MAP_BACKGROUND = (0.86, 0.89, 0.84, 1)
ROAD_COLOR = (0.99, 0.99, 0.98, 1)
BUILDING_COLOR = (0.76, 0.74, 0.7, 1)
BUILDING_TEXT = (0.15, 0.15, 0.18, 1)

#text starts at the first size and shrinks until it fits inside its rectangle
BUILDING_FONT_SIZES = [26, 22, 18, 15, 12]
LOT_FONT_SIZES = [34, 28, 22, 18]
LOT_TEXT = (1, 1, 1, 1)


class ParkingMap(Scatter): #parking map. contains the map canvas, handles pan + zoom
    def __init__(self, **kwargs):
        super().__init__(
            do_rotation=False, #pan and zoom only, no spinning the map
            scale_min=0.05, #updated once the view has a size: zoomed out = whole campus visible
            scale_max=MAX_ZOOM * px(1), #how far you can zoom in (small buildings need it)
            auto_bring_to_front=False,
            size=(MAP_WIDTH, MAP_HEIGHT),
            size_hint=(None, None),
            **kwargs
        )

        self.has_centered = False

        self.map_canvas = MapCanvas()
        self.add_widget(self.map_canvas)

    def show_lots(self, lots, on_lot_click, changes=None):
        self.map_canvas.show_lots(lots, on_lot_click, changes)

    def on_touch_down(self, touch):
        #ignore touches outside the visible map area (e.g. on the header)
        if not self.parent.collide_point(*touch.pos):
            return False

        #mouse wheel zooms in/out around the mouse pointer
        if touch.is_mouse_scrolling:
            factor = 1.1 if touch.button == "scrolldown" else 1 / 1.1

            if self.scale_min <= self.scale * factor <= self.scale_max:
                self.apply_transform(
                    Matrix().scale(factor, factor, factor),
                    anchor=touch.pos
                )
                self.clamp_to_view()
            return True

        #anything else (click-and-drag to pan, pinch to zoom, clicking lots)
        return super().on_touch_down(touch)

    def on_transform_with_touch(self, touch):
        #called by Scatter after every drag/pinch
        self.clamp_to_view()

    def on_parent(self, instance, parent):
        #re-check the borders whenever the visible area changes size (e.g. window resize)
        if parent is not None:
            parent.bind(size=self.view_changed, pos=self.view_changed)

    def view_changed(self, *args):
        view = self.parent

        if view.width <= 100 or view.height <= 100:
            return #not laid out yet

        #can't zoom out further than "whole campus fits in the view"
        self.scale_min = min(view.width / MAP_WIDTH, view.height / MAP_HEIGHT, self.scale_max)

        #the first time the map gets a real size, zoom in on the middle of campus
        if not self.has_centered:
            self.has_centered = True
            self.scale = max(self.scale_min, INITIAL_ZOOM * px(1))
            self.center_on(*INITIAL_CENTER)

        self.clamp_to_view()

    def center_on(self, map_x, map_y):
        #move the map so the point (map_x, map_y) is in the middle of the view
        view = self.parent
        self.pos = (view.center_x - map_x * self.scale, view.center_y - map_y * self.scale)
        self.clamp_to_view()

    def clamp_to_view(self, *args):
        #keeps the edges of the map from being dragged inside the visible area
        view = self.parent
        if view is None:
            return

        (x, y), (w, h) = self.bbox #where the map is on screen and how big it is (after zoom)

        new_pos = (
            self.clamp_axis(x, w, view.x, view.width),
            self.clamp_axis(y, h, view.y, view.height)
        )

        if new_pos != (x, y):
            self.pos = new_pos

    @staticmethod
    def clamp_axis(pos, size, view_pos, view_size):
        #map smaller than the view (zoomed way out): center it
        if size <= view_size:
            return view_pos + (view_size - size) / 2

        #map bigger than the view: don't let either edge come inside the view
        return min(view_pos, max(pos, view_pos + view_size - size))

class MapCanvas(Widget):
    #draws the campus (background, roads, buildings + names) and puts a button on top of each lot.
    #the map layout ships with the app; the lot data (capacity etc.) comes from the api

    def __init__(self, **kwargs): # do all the below when a mapcanvas is initialized
        super().__init__(**kwargs)

        self.size = (MAP_WIDTH, MAP_HEIGHT)
        self.size_hint = (None, None)

        self.roads = load_roads(data_file("roads.txt")) #get roads from the file
        self.buildings = load_buildings(data_file("buildings.txt"))

        with self.canvas.before: #draw below stuff on the canvas, underneath the lot buttons

            #background
            Color(*MAP_BACKGROUND)

            Rectangle(
                pos=(0,0),
                size=(MAP_WIDTH, MAP_HEIGHT)
            )

            #roads
            Color(*ROAD_COLOR)

            for road in self.roads:
                Rectangle(
                    pos=(road["x"], road["y"]),
                    size=(road["width"], road["height"])
                )

            #buildings
            for building in self.buildings:
                Color(*BUILDING_COLOR)

                Rectangle(
                    pos=(building["x"], building["y"]),
                    size=(building["width"], building["height"])
                )

                draw_centered_text(building["name"], building, BUILDING_TEXT, BUILDING_FONT_SIZES)

    def show_lots(self, lots, on_lot_click, changes=None):
        #remove the old lot buttons and draw the new ones (called whenever lot data changes).
        #changes: lot id -> how many open spaces it gained/lost since the last update
        self.clear_widgets()
        self.canvas.after.clear()

        for lot in lots:
            self.add_lot(lot, on_lot_click, (changes or {}).get(lot["id"], 0))

    def add_lot(self, lot, on_lot_click, change=0):

        _, color = status_for(lot["available"], lot["total"]) #green/orange/red by how full it is

        button = Button( #every lot is a button
            pos=(lot["x"], lot["y"]),
            size=(lot["width"], lot["height"]),
            background_normal="",
            background_color=color
        )

        button.bind( #when button is clicked, call on_lot_click with that lot
            on_press=lambda instance, lot=lot: on_lot_click(lot)
        )

        self.add_widget(button)

        #name + count (+ change since the last live update), drawn on top of the button
        #(canvas.after draws after the buttons)
        text = f"{lot['name']}\n{lot['available']}/{lot['total']}"

        if change:
            text += f"\n({change:+d})"

        with self.canvas.after:
            draw_centered_text(text, lot, LOT_TEXT, LOT_FONT_SIZES)


def draw_centered_text(text, rect, color, font_sizes):
    #renders text as a texture (faster than a Label widget each) and centers it in rect.
    #uses the biggest font size where the text fits without splitting any word.
    #must be called inside a `with canvas:` block
    max_width = rect["width"] - 12
    max_height = rect["height"] - 8

    for font_size in font_sizes:
        longest_word = max(
            measure_text(word, font_size)[0] for word in text.split()
        )

        label = CoreLabel(
            text=text,
            font_size=font_size,
            bold=True,
            color=color,
            halign="center",
            text_size=(max_width, None) #wrap onto multiple lines
        )

        label.refresh()

        if longest_word <= max_width and label.texture.height <= max_height:
            break #fits

    texture = label.texture

    Color(1, 1, 1, 1) #white = draw the texture in its own colors

    Rectangle(
        texture=texture,
        size=texture.size,
        pos=(
            rect["x"] + (rect["width"] - texture.width) / 2,
            rect["y"] + (rect["height"] - texture.height) / 2
        )
    )


def measure_text(text, font_size):
    label = CoreLabel(text=text, font_size=font_size, bold=True)
    label.refresh()
    return label.texture.size
