#import necessary stuff
from kivy.app import App
from kivy.uix.widget import Widget
from kivy.uix.button import Button
from kivy.uix.scrollview import ScrollView
from kivy.uix.popup import Popup
from kivy.uix.label import Label
from kivy.uix.boxlayout import BoxLayout
from kivy.graphics import Color, Rectangle

class MapCanvas(Widget):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.size = (4000, 3000)
        self.size_hint = (None, None)

        with self.canvas:

            #background
            Color(0.85, 0.85, 0.85)

            Rectangle(
                pos=(0,0),
                size=(4000, 3000)
            )

            #roads

            Color(0.3, 0.3, 0.3)

            roads = [
                # x, y, width height
                (0, 250, 1000, 80),
                (350, 0, 80, 1200),
                (350, 600, 300, 60)
            ]

            for x, y, width, height in roads:
                Rectangle(
                    pos=(x, y),
                    size=(width, height)
                )

            #buildings
            Color(0.7, 0.7, 0.7)

            buildings = [
                #name, x, y, width height
                (100, 400, 100, 120),
                (500, 400, 200, 120)
            ]

            for x, y, width, height in buildings:
                Rectangle(
                    pos=(x,y),
                    size=(width, height)
                )

            #lots
            self.lots = {
                "Lot A": {
                    "x": 50,
                    "y": 50,
                    "width": 275,
                    "height": 150,
                    "available": 42,
                    "total": 100
                },

                 "Lot B": {
                    "x": 500,
                    "y": 150,
                    "width": 120,
                    "height": 60,
                    "available": 17,
                    "total": 75
                },

                "Lot C": {
                    "x": 150,
                    "y": 350,
                    "width": 120,
                    "height": 60,
                    "available": 8,
                    "total": 50
                },

                 "Lot D": {
                    "x": 500,
                    "y": 350,
                    "width": 120,
                    "height": 60,
                    "available": 31,
                    "total": 60
                 },

            }
                           
            for name, data in self.lots.items():
                self.add_lot(name, data["x"], data["y"], data["width"], data["height"])
        
    def add_lot(self, name, x, y, width, height):
    
        button = Button(
            text=name,
            pos=(x, y),
            size=(width, height)
        )

        button.bind(
            on_press=lambda instance, lot_name=name:
                self.lot_clicked(lot_name)
        )

        self.add_widget(button)

    def lot_clicked(self, name):
        data = self.lots[name]

        content = BoxLayout(
            orientation="vertical",
            padding=20,
            spacing=10
        )

        info = Label(
            text=(
                f"{name}\n\n"
                f"Available spaces: {data['available']}\n"
                f"Total spaces: {data['total']}"
            ),
            font_size=20
        )

        close_button=Button(
            text="Close",
            size_hint_y=None,
            height=50
        )

        content.add_widget(info)
        content.add_widget(close_button)


        popup = Popup(
            title=name,
            content=content,
            size_hint=(None, None),
            size=(400, 300)
        )

        close_button.bind(on_press=popup.dismiss)

        popup.open()
   
#parking map container

class ParkingMap(ScrollView):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)   

        self.do_scroll_x = True
        self.do_scroll_y = True                   

        map_canvas = MapCanvas(
            size=(4000, 3000),
            size_hint=(None, None)
        )

        self.add_widget(map_canvas)
        
class FreeParKing(App):

    def build(self):

        map_screen = ParkingMap()    
        return map_screen

if __name__ == "__main__":
    FreeParKing().run()


