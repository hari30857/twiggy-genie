
from app.database.connection import SessionLocal
from app.database.models import Restaurant, Dish

db = SessionLocal()

try:
    print("\nDATABASE VERIFICATION")

    print("Total restaurants:",
          db.query(Restaurant).count())

    print("Total dishes:",
          db.query(Dish).count())

    print("\nFirst restaurant:")

    restaurant = db.get(Restaurant, "R001")

    if restaurant:
        print(restaurant.name)
        print(restaurant.city)

    print("\nFirst dish:")

    dish = db.get(Dish, "D0001")

    if dish:
        print(dish.name)
        print(dish.veg_type)
        print("Price:", dish.price)

finally:
    db.close()
