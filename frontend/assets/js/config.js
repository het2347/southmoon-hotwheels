/**
 * SouthMoon Store Frontend Configuration
 * Update API_BASE_URL when you later deploy the Flask backend to Render/Railway.
 */
window.SOUTHMOON_CONFIG = {
  // Automatically uses localhost API in dev; replace PROD_API_URL after deploying the backend to Render/Railway.
  API_BASE_URL:
    ["localhost", "127.0.0.1"].includes(window.location.hostname)
      ? "http://localhost:5000/api"
      : "https://southmoon-hotwheels-api.onrender.com/api",
  STORE_NAME: "SouthMoon",
  CURRENCY_SYMBOL: "₹",
  DEFAULT_CAR_IMAGE: "assets/images/cat-premium.jpg",
};
