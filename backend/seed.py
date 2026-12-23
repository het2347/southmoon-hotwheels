"""Seed SouthMoon Hot Wheels Store with collections, products, coupons, and an admin user.

Usage:
    python seed.py
"""
import os
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv

load_dotenv()

from database import get_db, ensure_indexes
from utils.security import hash_password

CATEGORIES = [
    {
        "name": "Mainline",
        "slug": "mainline",
        "description": "Classic 1:64 scale Hot Wheels mainline die-cast cars from the latest cases.",
        "image_url": "assets/images/cat-mainline.jpg",
        "sort_order": 1,
        "is_active": True,
    },
    {
        "name": "Premium",
        "slug": "premium",
        "description": "Metal/Metal bodies with Real Riders rubber tires and detailed deco.",
        "image_url": "assets/images/cat-premium.jpg",
        "sort_order": 2,
        "is_active": True,
    },
    {
        "name": "Collector Editions",
        "slug": "collector-editions",
        "description": "Limited-run RLC-inspired and numbered Hot Wheels collector castings.",
        "image_url": "assets/images/cat-collector.jpg",
        "sort_order": 3,
        "is_active": True,
    },
    {
        "name": "Special Editions",
        "slug": "special-editions",
        "description": "Silver Series, Pop Culture, and themed Hot Wheels tribute releases.",
        "image_url": "assets/images/cat-special.jpg",
        "sort_order": 4,
        "is_active": True,
    },
    {
        "name": "Track Sets",
        "slug": "track-sets",
        "description": "Official Hot Wheels stunt tracks, launchers, and racing playsets.",
        "image_url": "assets/images/cat-trackset.jpg",
        "sort_order": 5,
        "is_active": True,
    },
]

PRODUCTS = [
    {
        "name": "Nissan Skyline GT-R (BCNR33)",
        "slug": "nissan-skyline-gt-r-bcnr33",
        "sku": "HW-PRM-R33-01",
        "category_slug": "premium",
        "series": "Car Culture - Boulevard",
        "manufacturer": "Hot Wheels",
        "scale": "1:64",
        "release_year": 2025,
        "edition_details": "Metal/Metal body & base with Real Riders tires",
        "condition_note": "Factory sealed blister card; inspected before dispatch.",
        "description": "Detailed 1:64 Hot Wheels Premium Nissan Skyline GT-R (BCNR33) featuring crisp tampo work, full metal chassis, and rubber Real Riders wheels.",
        "price": 799.0,
        "compare_at_price": 999.0,
        "stock": 14,
        "image_urls": [
            "assets/images/cat-premium.jpg",
            "assets/images/cat-mainline.jpg",
        ],
        "tags": ["jdm", "nissan", "skyline", "real riders", "premium"],
        "is_featured": True,
        "is_new_arrival": True,
        "sold_count": 48,
        "rating_avg": 4.9,
        "review_count": 12,
    },
    {
        "name": "Porsche 911 GT3 RS",
        "slug": "porsche-911-gt3-rs",
        "sku": "HW-MN-P911-02",
        "category_slug": "mainline",
        "series": "HW Exotics",
        "manufacturer": "Hot Wheels",
        "scale": "1:64",
        "release_year": 2025,
        "edition_details": "2025 Mainline Case Release",
        "condition_note": "Sealed card; standard peg-friendly retail packaging.",
        "description": "Track-focused Porsche 911 GT3 RS casting in vibrant metallic finish with aerodynamic wing detail and 10-spoke wheels.",
        "price": 249.0,
        "compare_at_price": 299.0,
        "stock": 28,
        "image_urls": [
            "assets/images/hw-porsche-gt3.jpg",
        ],
        "tags": ["porsche", "exotics", "mainline", "gt3"],
        "is_featured": True,
        "is_new_arrival": True,
        "sold_count": 72,
        "rating_avg": 4.8,
        "review_count": 19,
    },
    {
        "name": "Lamborghini Countach LPI 800-4",
        "slug": "lamborghini-countach-lpi-800-4",
        "sku": "HW-PRM-LMB-03",
        "category_slug": "premium",
        "series": "Car Culture - Spettacolare",
        "manufacturer": "Hot Wheels",
        "scale": "1:64",
        "release_year": 2024,
        "edition_details": "Real Riders • Full metal construction",
        "condition_note": "Factory sealed collector card.",
        "description": "A sharp wedge tribute to the legendary Countach, finished with high-gloss paint, detailed taillights, and premium rubber tires.",
        "price": 849.0,
        "compare_at_price": 999.0,
        "stock": 9,
        "image_urls": [
            "assets/images/hw-countach.jpg",
        ],
        "tags": ["lamborghini", "supercar", "premium"],
        "is_featured": True,
        "is_new_arrival": False,
        "sold_count": 35,
        "rating_avg": 4.9,
        "review_count": 8,
    },
    {
        "name": "'69 Ford Mustang Boss 302",
        "slug": "69-ford-mustang-boss-302",
        "sku": "HW-COL-MST-04",
        "category_slug": "collector-editions",
        "series": "Spectraflame Collector Series",
        "manufacturer": "Hot Wheels",
        "scale": "1:64",
        "release_year": 2025,
        "edition_details": "Numbered display blister with acrylic shell",
        "condition_note": "Ships in protective outer box; packaging notes included.",
        "description": "Classic American muscle in gleaming Spectraflame paint with racing stripes, opening hood detail, and collector display packaging.",
        "price": 1899.0,
        "compare_at_price": 2299.0,
        "stock": 4,
        "image_urls": [
            "assets/images/cat-collector.jpg",
        ],
        "tags": ["mustang", "muscle", "collector", "limited"],
        "is_featured": True,
        "is_new_arrival": True,
        "sold_count": 16,
        "rating_avg": 5.0,
        "review_count": 5,
    },
    {
        "name": "Toyota Supra MK4 ('94)",
        "slug": "toyota-supra-mk4-94",
        "sku": "HW-MN-SUP-05",
        "category_slug": "mainline",
        "series": "HW The '90s",
        "manufacturer": "Hot Wheels",
        "scale": "1:64",
        "release_year": 2025,
        "edition_details": "Mainline 2025 Wave",
        "condition_note": "Sealed blister card.",
        "description": "Fan-favorite 1994 Toyota Supra MK4 casting inspired by iconic 90s Japanese street builds with rear spoiler and crisp graphics.",
        "price": 279.0,
        "compare_at_price": None,
        "stock": 22,
        "image_urls": [
            "assets/images/hw-supra-mk4.jpg",
        ],
        "tags": ["toyota", "supra", "jdm", "mainline"],
        "is_featured": False,
        "is_new_arrival": True,
        "sold_count": 94,
        "rating_avg": 4.9,
        "review_count": 21,
    },
    {
        "name": "Batmobile (1989) Tribute",
        "slug": "batmobile-1989-tribute",
        "sku": "HW-SPL-BAT-06",
        "category_slug": "special-editions",
        "series": "Pop Culture - Silver Series",
        "manufacturer": "Hot Wheels",
        "scale": "1:64",
        "release_year": 2024,
        "edition_details": "Special Edition Satin Matte Finish",
        "condition_note": "Sealed commemorative blister card.",
        "description": "Iconic dark satin-finish 1989 Batmobile die-cast model with sculpted turbine intake and collector-themed card art.",
        "price": 549.0,
        "compare_at_price": 699.0,
        "stock": 11,
        "image_urls": [
            "assets/images/cat-special.jpg",
        ],
        "tags": ["batmobile", "special edition", "pop culture"],
        "is_featured": True,
        "is_new_arrival": False,
        "sold_count": 41,
        "rating_avg": 4.7,
        "review_count": 9,
    },
    {
        "name": "Ferrari-Inspired Red Racer 1:43",
        "slug": "italian-red-gt-1-43",
        "sku": "HW-COL-ITG-07",
        "category_slug": "collector-editions",
        "series": "1:43 Pullback Collector",
        "manufacturer": "Hot Wheels",
        "scale": "1:43",
        "release_year": 2025,
        "edition_details": "Larger 1:43 scale display model",
        "condition_note": "Sealed window display box.",
        "description": "Oversized 1:43 scale Hot Wheels collector casting with interior detailing, deep gloss paint, and shelf-ready window box.",
        "price": 2499.0,
        "compare_at_price": 2999.0,
        "stock": 3,
        "image_urls": [
            "assets/images/cat-collector.jpg",
        ],
        "tags": ["1:43", "collector", "display", "gt"],
        "is_featured": False,
        "is_new_arrival": True,
        "sold_count": 11,
        "rating_avg": 4.8,
        "review_count": 4,
    },
    {
        "name": "Mazda RX-7 (FD3S) Twin Turbo",
        "slug": "mazda-rx-7-fd3s-twin-turbo",
        "sku": "HW-SPL-RX7-08",
        "category_slug": "special-editions",
        "series": "Japanese Car Culture Silver Series",
        "manufacturer": "Hot Wheels",
        "scale": "1:64",
        "release_year": 2025,
        "edition_details": "Special Series Card Art",
        "condition_note": "Sealed card; crisp corners.",
        "description": "Sleek FD3S RX-7 with rotary-inspired livery, sculpted hood vents, and upgraded metallic paint finish.",
        "price": 499.0,
        "compare_at_price": 599.0,
        "stock": 18,
        "image_urls": [
            "assets/images/hw-rx7-fd3s.jpg",
        ],
        "tags": ["mazda", "rx7", "jdm", "special"],
        "is_featured": False,
        "is_new_arrival": True,
        "sold_count": 33,
        "rating_avg": 4.8,
        "review_count": 7,
    },
    {
        "name": "Track Builder Loop Kicker Pack",
        "slug": "track-builder-loop-kicker-pack",
        "sku": "HW-TRK-LPK-09",
        "category_slug": "track-sets",
        "series": "Track Builder Unlimited",
        "manufacturer": "Hot Wheels",
        "scale": "1:64",
        "release_year": 2025,
        "edition_details": "Includes 1 Hot Wheels 1:64 car + loop + launcher",
        "condition_note": "Factory sealed retail box.",
        "description": "Expand any Hot Wheels track layout with a high-speed loop kicker, connector pieces, and one 1:64 die-cast car included.",
        "price": 1299.0,
        "compare_at_price": 1599.0,
        "stock": 12,
        "image_urls": [
            "assets/images/cat-trackset.jpg",
        ],
        "tags": ["track", "playset", "loop", "launcher"],
        "is_featured": True,
        "is_new_arrival": False,
        "sold_count": 27,
        "rating_avg": 4.7,
        "review_count": 6,
    },
    {
        "name": "Super 6-Lane Drag Raceway Set",
        "slug": "super-6-lane-drag-raceway-set",
        "sku": "HW-TRK-6LN-10",
        "category_slug": "track-sets",
        "series": "Action Racing",
        "manufacturer": "Hot Wheels",
        "scale": "1:64",
        "release_year": 2025,
        "edition_details": "6 parallel lanes • Finish gate • 2 cars included",
        "condition_note": "New in sealed box.",
        "description": "Foldable 6-lane Hot Wheels raceway with fair-start gate and pop-up winner flag for head-to-head collector showdowns.",
        "price": 3499.0,
        "compare_at_price": 4199.0,
        "stock": 5,
        "image_urls": [
            "assets/images/hw-6lane-track.jpg",
        ],
        "tags": ["track", "raceway", "6-lane", "set"],
        "is_featured": False,
        "is_new_arrival": True,
        "sold_count": 14,
        "rating_avg": 4.9,
        "review_count": 3,
    },
    {
        "name": "McLaren F1",
        "slug": "mclaren-f1",
        "sku": "HW-MN-MCF-11",
        "category_slug": "mainline",
        "series": "HW Speed Graphics",
        "manufacturer": "Hot Wheels",
        "scale": "1:64",
        "release_year": 2025,
        "edition_details": "Mainline single blister card",
        "condition_note": "Factory sealed card.",
        "description": "Legendary center-seat supercar recreated in 1:64 scale with crisp intake lines and metallic racing finish.",
        "price": 229.0,
        "compare_at_price": None,
        "stock": 30,
        "image_urls": [
            "assets/images/hw-mclaren-f1.jpg",
        ],
        "tags": ["mclaren", "f1", "supercar", "mainline"],
        "is_featured": False,
        "is_new_arrival": False,
        "sold_count": 61,
        "rating_avg": 4.8,
        "review_count": 14,
    },
    {
        "name": "Nissan Silvia (S15) Liberty Walk",
        "slug": "nissan-silvia-s15-liberty-walk",
        "sku": "HW-PRM-S15-12",
        "category_slug": "premium",
        "series": "Car Culture - Slide Street",
        "manufacturer": "Hot Wheels",
        "scale": "1:64",
        "release_year": 2025,
        "edition_details": "Widebody casting • Real Riders",
        "condition_note": "Sealed premium card.",
        "description": "Aggressive widebody Silvia S15 drift build featuring deep-dish style wheels, crisp race decals, and full metal construction.",
        "price": 899.0,
        "compare_at_price": 1099.0,
        "stock": 6,
        "image_urls": [
            "assets/images/hw-silvia-s15.jpg",
        ],
        "tags": ["nissan", "silvia", "drift", "premium"],
        "is_featured": True,
        "is_new_arrival": True,
        "sold_count": 39,
        "rating_avg": 5.0,
        "review_count": 10,
    },
]

COUPONS = [
    {
        "code": "WELCOME10",
        "description": "10% off your first Hot Wheels order (orders ₹500+)",
        "discount_type": "percent",
        "discount_value": 10.0,
        "min_order": 500.0,
        "max_discount": 400.0,
        "usage_limit": 500,
        "used_count": 0,
        "expires_at": datetime.now(timezone.utc) + timedelta(days=365),
        "is_active": True,
    },
    {
        "code": "TRACK200",
        "description": "Flat ₹200 off on orders ₹1,500+",
        "discount_type": "flat",
        "discount_value": 200.0,
        "min_order": 1500.0,
        "max_discount": 200.0,
        "usage_limit": 200,
        "used_count": 0,
        "expires_at": datetime.now(timezone.utc) + timedelta(days=180),
        "is_active": True,
    },
]


def run():
    db = get_db()
    ensure_indexes(db)
    now = datetime.now(timezone.utc)

    for cat in CATEGORIES:
        db.categories.update_one(
            {"slug": cat["slug"]},
            {"$set": cat, "$setOnInsert": {"created_at": now}},
            upsert=True,
        )
    print(f"Seeded {len(CATEGORIES)} Hot Wheels collections.")

    for prod in PRODUCTS:
        db.products.update_one(
            {"sku": prod["sku"]},
            {
                "$set": {**prod, "is_active": True, "updated_at": now},
                "$setOnInsert": {"created_at": now},
            },
            upsert=True,
        )
    print(f"Seeded {len(PRODUCTS)} Hot Wheels products.")

    for coupon in COUPONS:
        db.coupons.update_one(
            {"code": coupon["code"]},
            {"$set": coupon, "$setOnInsert": {"created_at": now}},
            upsert=True,
        )
    print(f"Seeded {len(COUPONS)} coupons.")

    admin_name = os.getenv("SEED_ADMIN_NAME", "SouthMoon Admin")
    admin_email = os.getenv("SEED_ADMIN_EMAIL", "admin@southmoon.store").strip().lower()
    admin_password = os.getenv("SEED_ADMIN_PASSWORD", "ChangeMe@123")

    if not db.users.find_one({"email": admin_email}):
        db.users.insert_one(
            {
                "name": admin_name,
                "email": admin_email,
                "phone": "",
                "password_hash": hash_password(admin_password),
                "role": "admin",
                "is_email_verified": True,
                "is_active": True,
                "created_at": now,
                "updated_at": now,
            }
        )
        print(f"Created admin user: {admin_email} (password from SEED_ADMIN_PASSWORD env var).")
    else:
        print(f"Admin user {admin_email} already exists.")

    print("Seed completed successfully.")


if __name__ == "__main__":
    run()
