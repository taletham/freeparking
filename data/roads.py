def load_roads(filename):
    roads = []

    with open(filename, "r") as file:
        for line in file:
            line = line.strip()

            if not line or line.startswith("#"): #skip empty lines and comments
                continue

            x, y, width, height = line.split(",")

            roads.append({
                "x": int(x),
                "y": int(y),
                "width": int(width),
                "height": int(height)
            })

    return roads