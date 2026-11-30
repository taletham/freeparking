def load_buildings(filename):
    buildings = []

    with open(filename, "r") as file:
        for line in file:
            line = line.strip()

            if not line or line.startswith("#"):
                continue

            #split from the right so building names can contain commas
            name, x, y, width, height = line.rsplit(",", 4)

            buildings.append({
                "name": name,
                "x": int(x),
                "y": int(y),
                "width": int(width),
                "height": int(height)
            })
    return buildings