def load_lots(filename):    
    lots = []

    with open(filename, "r") as file:
        for line in file:
            line = line.strip()

            if not line or line.startswith("#"):
                continue

            #split from the right so lot names can contain commas
            name, x, y, width, height, available, total = line.rsplit(",", 6)

            lots.append({
                "name":name,
                "x": int(x),
                "y": int(y),
                "width": int(width),
                "height": int(height),
                "available": int(available),
                "total": int(total)
            })  
 
    return lots
