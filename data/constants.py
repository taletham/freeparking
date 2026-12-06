#values shared by the app, the backend, and the prediction model

#the parking pass types a lot can require (and a user's parking pass can be)
PASS_TYPES = ["Standard", "Commuter", "Economy Commuter", "Resident"]

#how a lot is labeled, by the fraction of its spaces that are open:
#  at least PLENTY_OF_SPACE -> "Plenty of space" (green)
#  at least ALMOST_FULL     -> "Filling up" (orange)
#  less than ALMOST_FULL    -> "Almost full" (red), and regulars get a lot-full alert
PLENTY_OF_SPACE = 0.5
ALMOST_FULL = 0.2
