#starting data put into a brand new database in DEMO MODE (FREEPARKING_DEMO=1, the default).
#a real deployment (FREEPARKING_DEMO=0) starts with only the lots and buildings.
#passwords are plain text HERE ONLY so the demo accounts are easy to read - they are
#hashed before they go into the database (see database.seed)

USERS = [
    {
        "username": "demo",
        "email": "demo@jacks.sdstate.edu",
        "password": "password123",
        "points": 120,
        "is_admin": False,
        "pass_type": "Commuter",
        "pass_expiration": "2027-05-31",
        "notify_lot_full": True,
        "notify_events": True,
        "notify_rewards": False,
    },
    {
        "username": "admin",
        "email": "admin@sdstate.edu",
        "password": "admin123",
        "points": 0,
        "is_admin": True,
        "pass_type": "Standard",
        "pass_expiration": "2027-08-15",
        "notify_lot_full": True,
        "notify_events": True,
        "notify_rewards": True,
    },
]

#dates are relative to the day the database is created so there are always upcoming events.
#lot ids follow the order of data_files/lots.txt:
#  1 East Lot, 2 Stadium West Lot, 3 Sanford Complex Lot, 4 Union Lot 150,
#  5 Frost Arena Lot, 6 13th Street Lot, 7 12th Avenue Lot, 8 McCrory Gardens Lot
EVENTS = [
    {"name": "Jackrabbit Football Playoff Game", "days_from_today": 2,
     "location": "Dana J. Dykhouse Stadium", "start_time": "13:00", "end_time": "17:00", "lot_ids": [1, 2, 3]},

    {"name": "Jackrabbit Basketball Game", "days_from_today": 5,
     "location": "Frost Arena", "start_time": "19:00", "end_time": "21:30", "lot_ids": [5, 4]},

    {"name": "Holiday Concert at the Performing Arts Center", "days_from_today": 8,
     "location": "Oscar Larson Performing Arts Center", "start_time": "18:30", "end_time": "21:00", "lot_ids": [1]},

    {"name": "Winter Commencement", "days_from_today": 12,
     "location": "Frost Arena", "start_time": "10:00", "end_time": "13:00", "lot_ids": [5, 4, 1]},
]

REWARDS = [
    {"name": "Free Coffee", "description": "Any size drip coffee at a campus cafe", "points_required": 50},
    {"name": "10% Off at the Campus Store", "description": "One purchase, excludes textbooks", "points_required": 100},
    {"name": "$5 Off a Parking Pass", "description": "Applied to your next semester pass", "points_required": 200},
    {"name": "$10 Bookstore Gift Card", "description": "Use it on books, supplies, or gear", "points_required": 300},
]
