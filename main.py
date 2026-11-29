#import necessary stuff
from kivy.app import App
from kivy.uix.widget import Widget
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.graphics import Color, Rectangle

#this is a parking map class based off the kivy widget
class ParkingMap(Widget):
    def __init__(self, **kwargs): #function that runs when a parking map object is created
        super().__init__(**kwargs) 

        with self.canvas: #draw all below stuff on this widget's canvas
            #background
            Color(0.85, 0.85, 0.85)
            self.background = Rectangle( #create a rectangle
                pos=self.pos, #position and size of rect = position and size of the widget
                size=self.size #"make the rectangle fill the map" basically
            )

            #roads
            Color(0.3, 0.3, 0.3)

            self.road1 = Rectangle(
                pos=(0, 250),
                size=(800, 80)
            )

            self.road2 = Rectangle(
                pos=(350, 0),
                size=(80, 600)
            )

            #buildings
            Color(0.7, 0.7, 0.7)

            self.building1 = Rectangle(
                pos=(100, 400),
                size=(180, 120)
            )

            self.building2 = Rectangle(
                pos=(500, 400),
                size=(200, 120)
            )

            self.add_lot("Lot A", 50, 150)
            self.add_lot("Lot B", 500, 150)
            self.add_lot("Lot C", 150, 350)
            self.add_lot("Lot D", 500, 350)

    def add_lot(self, name, x, y):

        button = Button(
            text=name,
            size=(120, 60),
            pos=(x, y)
        )

        button.bind(
            on_press=lambda instance:
            self.lot_clicked(name)
        )

        self.add_widget(button)

    def lot_clicked(self, name):

        print("clicked on ", name)

                

class FreeParKing(App):

    def build(self):

        map_screen = ParkingMap()

        return map_screen

if __name__ == "__main__":
    FreeParKing().run()


