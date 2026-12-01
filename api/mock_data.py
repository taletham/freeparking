#starting data for the MockClient (fake backend used for the demo).
#passwords are plain text ONLY because this is fake data - the real backend must hash them (NFR-3.1.4)

USERS = [
    {
        "id": 1,
        "username": "demo",
        "email": "demo@jacks.sdstate.edu",
        "password": "password123",
        "points": 120,
        "is_admin": False,
        "parking_pass": {"type": "Commuter", "expiration_date": "2027-05-31"},
        "notification_preferences": {"lot_full": True, "events": True, "rewards": False},
    },
    {
        "id": 2,
        "username": "admin",
        "email": "admin@sdstate.edu",
        "password": "admin123",
        "points": 0,
        "is_admin": True,
        "parking_pass": {"type": "Standard", "expiration_date": "2027-08-15"},
        "notification_preferences": {"lot_full": True, "events": True, "rewards": True},
    },
]

#event dates are relative to today so the demo always has upcoming events.
#lot_ids match the order of the lots in data_files/lots.txt:
#  1 East Lot, 2 Stadium West Lot, 3 Sanford Complex Lot, 4 Union Lot 150,
#  5 Frost Arena Lot, 6 13th Street Lot, 7 12th Avenue Lot, 8 McCrory Gardens Lot
EVENTS = [
    {"id": 1, "name": "Jackrabbit Football Playoff Game", "days_from_today": 2,
     "start_time": "13:00", "end_time": "17:00", "lot_ids": [1, 2, 3]},

    {"id": 2, "name": "Jackrabbit Basketball Game", "days_from_today": 5,
     "start_time": "19:00", "end_time": "21:30", "lot_ids": [5, 4]},

    {"id": 3, "name": "Holiday Concert at the Performing Arts Center", "days_from_today": 8,
     "start_time": "18:30", "end_time": "21:00", "lot_ids": [1]},

    {"id": 4, "name": "Winter Commencement", "days_from_today": 12,
     "start_time": "10:00", "end_time": "13:00", "lot_ids": [5, 4, 1]},
]

REWARDS = [
    {"id": 1, "name": "Free Coffee", "description": "Any size drip coffee at a campus cafe",
     "points_required": 50},

    {"id": 2, "name": "10% Off at the Campus Store", "description": "One purchase, excludes textbooks",
     "points_required": 100},

    {"id": 3, "name": "$5 Off a Parking Pass", "description": "Applied to your next semester pass",
     "points_required": 200},

    {"id": 4, "name": "$10 Bookstore Gift Card", "description": "Use it on books, supplies, or gear",
     "points_required": 300},
]
