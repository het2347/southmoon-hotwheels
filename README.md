# SouthMoon — Hot Wheels Store

A full-stack e-commerce web application dedicated **exclusively to Hot Wheels products** (Mainline, Premium, Collector Editions, Special Editions, and Track Sets), built with HTML5, CSS3, Vanilla JavaScript, Python Flask, MongoDB (PyMongo), Email OTP verification, and Razorpay Checkout.

> **Note:** Cloud hosting is intentionally not configured yet. Both `frontend/` and `backend/` are kept independently deployable so you can run locally now and deploy to GitHub Pages + Render/Railway + MongoDB Atlas whenever you are ready.

---

## Project Structure

```
SE_1/
├── frontend/                  # 10 responsive static HTML5/CSS3/JS pages
│   ├── index.html             # Home
│   ├── products.html          # Product listing, search, filters & sorting
│   ├── product-details.html   # Gallery, specs, reviews, cart & wishlist
│   ├── signup.html            # Registration + 6-digit Email OTP verification
│   ├── login.html             # Login + Forgot/Reset Password OTP flow
│   ├── cart.html              # Cart + coupon application + server totals
│   ├── checkout.html          # Address + order summary + Razorpay Checkout
│   ├── orders.html            # Customer order history, tracking & cancellation
│   ├── account.html           # Profile, saved addresses, password & wishlist
│   ├── admin.html             # Protected Admin Dashboard (role-based)
│   └── assets/
│       ├── css/               # style.css, admin.css
│       └── js/                # config.js, api.js, components.js
└── backend/                   # Flask REST API
    ├── app.py                 # App factory, CORS, security headers, health check
    ├── config.py              # Environment variable config
    ├── database.py            # PyMongo connection & indexes
    ├── seed.py                # Hot Wheels collections, 12 models, coupons & admin
    ├── requirements.txt
    ├── .env.example
    ├── routes/                # auth, categories, products, cart, wishlist,
    │                          # addresses, coupons, orders, payments, admin, newsletter
    ├── services/              # email_service, otp_service, razorpay_service, cloudinary_service
    ├── utils/                 # security, validation, responses, rate_limit
    └── tests/
        └── test_api.py        # Unit tests for validation, bcrypt, JWT, OTP, Razorpay HMAC
```

---

## Local Setup

### 1. Backend Setup

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `backend/.env`:
- Set `MONGODB_URI` to your MongoDB Atlas URI or local `mongodb://localhost:27017`.
- Set strong random values for `SECRET_KEY` and `JWT_SECRET_KEY`.
- *(Optional)* Add `MAIL_USERNAME` / `MAIL_PASSWORD` (e.g., Gmail App Password). When omitted in development, `DEV_EMAIL_TO_CONSOLE=true` prints OTP codes in the backend console for testing.
- *(Optional)* Add Razorpay **Test Mode** keys (`RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`).
- *(Optional)* Add Cloudinary credentials for admin image uploads.

### 2. Seed Hot Wheels Data

With MongoDB reachable:

```powershell
python seed.py
```

This creates:
- 5 Hot Wheels collections (`Mainline`, `Premium`, `Collector Editions`, `Special Editions`, `Track Sets`)
- 12 curated Hot Wheels models with collector specs & packaging notes
- 2 coupons (`WELCOME10` and `TRACK200`)
- Default admin user from `SEED_ADMIN_EMAIL` / `SEED_ADMIN_PASSWORD` in `.env`

### 3. Run Backend Server

```powershell
python app.py
```

Health check: `http://localhost:5000/api/health`

### 4. Run Frontend Locally

Open a second terminal:

```powershell
cd frontend
python -m http.server 5500
```

Then visit `http://localhost:5500/index.html`.

*(If you serve the frontend on a different port, add that origin to `FRONTEND_ORIGIN` in `backend/.env`.)*

---

## Running Unit Tests

```powershell
cd backend
pytest -v
```

---

## Security Highlights

- **Passwords**: Hashed with `bcrypt` (12 rounds). Never returned in API responses.
- **Email OTPs**: Cryptographically random 6-digit codes stored as HMAC-SHA256 hashes with expiry, attempt limits, resend cooldown, and one-time invalidation.
- **Auth & RBAC**: JWT validated via `HttpOnly` cookie or `Authorization: Bearer` header. Every `/api/admin/*` route checks `role == "admin"` on the server.
- **Checkout & Payments**: Totals, discounts, GST, shipping, and stock are recalculated server-side. Razorpay payment signatures and webhook signatures are verified with HMAC-SHA256 and processed idempotently.
- **XSS Protection**: Frontend escapes dynamic HTML via `SM_UI.escapeHtml`.
- **Rate Limiting**: Applied to registration, OTP resend/verify, login, and password-reset endpoints.

---

## Future Cloud Hosting Checklist (When You Are Ready)

1. Push repository to **GitHub** (ensure `.env` is ignored).
2. Create a **MongoDB Atlas** cluster and set `MONGODB_URI`.
3. Deploy `backend/` to **Render** or **Railway** with `gunicorn app:app` and set all env vars from `.env.example` (`FLASK_ENV=production`, `DEV_EMAIL_TO_CONSOLE=false`, `COOKIE_SECURE=true`, `COOKIE_SAMESITE=None`).
4. Update `frontend/assets/js/config.js` `API_BASE_URL` to your deployed HTTPS backend URL.
5. Deploy `frontend/` to **GitHub Pages** (or Netlify/Cloudflare Pages) and add its exact HTTPS origin to `FRONTEND_ORIGIN` on the backend.
6. Configure Razorpay webhook URL to `https://<your-backend>/api/payments/webhook`.
