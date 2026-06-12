from app import app, db

with app.app_context():
    print("Dropping all tables...")
    db.drop_all()

    print("Recreating fresh tables...")
    db.create_all()

    print("Voye.ke db completely reset and ready.")