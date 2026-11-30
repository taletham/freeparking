#import necessary stuff
from kivy.app import App
from kivy.uix.widget import Widget
from kivy.uix.button import Button
from kivy.uix.scrollview import ScrollView
from kivy.uix.popup import Popup
from kivy.uix.label import Label
from kivy.uix.boxlayout import BoxLayout
from kivy.graphics import Color, Rectangle

def load_roads(filename):
    roads = []

    with open(filename, "r") as file:
        for line in file:
            line = line.strip()

            if not line or line.startswith("#"):
                continue

            x, y, width, height = line.split(",")

            roads.append({
                "x": int(x),
                "y": int(y),
                "width": int(width),
                "height": int(height)
            })

    return roads

def load_buildings(filename):
    buildings = []

    with open(filename, "r") as file:
        for line in file:
            line = line.strip()

            if not line or line.startswith("#"):
                continue

            name, x, y, width, height = line.split(",")

            buildings.append({
                "name": name,
                "x": int(x),
                "y": int(y),
                "width": int(width),
                "height": int(height)
            })
    return buildings

def load_lots(filename):    
    lots = {}

    with open(filename, "r") as file:
        for line in file:
            line = line.strip()

            if not line or line.startswith("#"):
                continue

            name, x, y, width, height, available, total = line.split(",")

            lots[name] = {               
                "x": int(x),
                "y": int(y),
                "width": int(width),
                "height": int(height),
                "available": int(available),
                "total": int(total)
            }
    return lots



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

            self.roads = load_roads("data/roads.txt")

            for road in self.roads:
                Rectangle(
                    pos=(road["x"], road["y"]),
                    size=(road["width"], road["height"])
                )

            #buildings
            Color(0.7, 0.7, 0.7)

            self.buildings = load_buildings("data/buildings.txt")

            for building in self.buildings:

                print(building)

                Rectangle(
                    pos=(building["x"], building["y"]),
                    size=(building["width"], building["height"])
                ) 

            #lots
            self.lots = load_lots("data/lots.txt")
                           
            for name, data in self.lots.items():
                self.add_lot(
                    name,
                    data["x"],
                    data["y"],
                    data["width"],
                    data["height"],
                    data["available"],
                    data["total"]
                )

    def add_lot(self, name, x, y, width, height, available, total):
    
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


