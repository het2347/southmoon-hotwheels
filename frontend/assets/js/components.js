/**
 * Shared UI components, header/footer rendering, escaping, formatting, and toasts.
 */
(function () {
  const THEME_KEY = "southmoon_theme";

  function getTheme() {
    try {
      return localStorage.getItem(THEME_KEY) === "dark" ? "dark" : "light";
    } catch {
      return "light";
    }
  }

  function applyTheme(theme) {
    const mode = theme === "dark" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", mode);
    try {
      localStorage.setItem(THEME_KEY, mode);
    } catch {
      // ignore storage errors
    }
    const btn = document.getElementById("theme-toggle");
    if (btn) {
      btn.textContent = mode === "dark" ? "☀️" : "🌙";
      btn.title = mode === "dark" ? "Switch to Light Mode" : "Switch to Dark Mode";
      btn.setAttribute("aria-label", btn.title);
    }
  }

  // Apply saved theme immediately on script load
  applyTheme(getTheme());

  function escapeHtml(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatPrice(amount) {
    const num = Number(amount || 0);
    return `₹${num.toLocaleString("en-IN", { minimumFractionDigits: 0, maximumFractionDigits: 2 })}`;
  }

  function formatDate(iso) {
    if (!iso) return "—";
    try {
      return new Date(iso).toLocaleDateString("en-IN", {
        day: "numeric",
        month: "short",
        year: "numeric",
      });
    } catch {
      return iso;
    }
  }

  function ensureToastContainer() {
    let el = document.querySelector(".toast-container");
    if (!el) {
      el = document.createElement("div");
      el.className = "toast-container";
      document.body.appendChild(el);
    }
    return el;
  }

  function toast(message, type = "info") {
    const container = ensureToastContainer();
    const div = document.createElement("div");
    div.className = `toast ${type}`;
    div.textContent = message;
    container.appendChild(div);
    setTimeout(() => {
      div.style.opacity = "0";
      div.style.transition = "opacity 0.25s ease";
      setTimeout(() => div.remove(), 260);
    }, 3200);
  }

  function statusBadge(status) {
    const s = String(status || "pending").toLowerCase();
    let cls = "blue";
    if (["paid", "delivered", "captured", "active"].includes(s)) cls = "green";
    else if (["cancelled", "failed", "refund_pending"].includes(s)) cls = "red";
    else if (["pending", "processing", "packed"].includes(s)) cls = "orange";
    const label = s.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
    return `<span class="badge ${cls}">${escapeHtml(label)}</span>`;
  }

  function productCardHtml(p) {
    const fallback = window.SOUTHMOON_CONFIG.DEFAULT_CAR_IMAGE;
    const img = (p.image_urls && p.image_urls[0]) || fallback;
    const outOfStock = Number(p.stock || 0) <= 0;
    const id = encodeURIComponent(p.id || p._id || "");
    const compare = p.compare_at_price && Number(p.compare_at_price) > Number(p.price)
      ? `<span class="compare-price">${formatPrice(p.compare_at_price)}</span>`
      : "";

    return `
      <article class="product-card">
        <a href="product-details.html?id=${id}" class="product-media">
          <img src="${escapeHtml(img)}" alt="${escapeHtml(p.name)}" loading="lazy" onerror="this.src='${fallback}'">
          <div class="badge-row">
            ${p.is_new_arrival ? '<span class="badge orange">NEW</span>' : ""}
            ${outOfStock ? '<span class="badge red">Out of Stock</span>' : `<span class="badge">${escapeHtml(p.scale || "1:64")}</span>`}
          </div>
        </a>
        <div class="product-body">
          <div class="product-meta">
            <span>${escapeHtml(p.series || "Hot Wheels")}</span>
            <span>${escapeHtml(p.sku || "")}</span>
          </div>
          <a href="product-details.html?id=${id}">
            <h3 class="product-title">${escapeHtml(p.name)}</h3>
          </a>
          <div class="product-price-row">
            <span class="price">${formatPrice(p.price)}</span>
            ${compare}
          </div>
          <div class="product-actions">
            <button class="btn btn-primary btn-sm btn-block" data-add-cart="${escapeHtml(p.id)}" ${outOfStock ? "disabled" : ""}>
              ${outOfStock ? "Sold Out" : "Add to Cart"}
            </button>
            <button class="btn btn-secondary btn-sm" data-add-wish="${escapeHtml(p.id)}" title="Save to wishlist">♡</button>
          </div>
        </div>
      </article>
    `;
  }

  async function refreshCartBadge() {
    const badge = document.getElementById("nav-cart-count");
    if (!badge) return;
    if (!window.SM_API.getToken() && !window.SM_API.getCachedUser()) {
      badge.textContent = "0";
      return;
    }
    try {
      const res = await window.SM_API.get("/cart");
      badge.textContent = String(res.data?.item_count || 0);
    } catch {
      badge.textContent = "0";
    }
  }

  async function quickAddToCart(productId, quantity = 1) {
    if (!window.SM_API.getToken() && !window.SM_API.getCachedUser()) {
      toast("Please log in to add items to your cart.", "info");
      setTimeout(() => {
        window.location.href = `login.html?next=${encodeURIComponent(window.location.pathname.split("/").pop() + window.location.search)}`;
      }, 600);
      return;
    }
    try {
      const res = await window.SM_API.post("/cart/items", { product_id: productId, quantity });
      const badge = document.getElementById("nav-cart-count");
      if (badge) badge.textContent = String(res.data?.item_count || 0);
      toast(res.message || "Added to cart!", "success");
    } catch (err) {
      toast(err.message || "Could not add to cart.", "error");
    }
  }

  async function quickAddToWishlist(productId) {
    if (!window.SM_API.getToken() && !window.SM_API.getCachedUser()) {
      toast("Please log in to save items to your wishlist.", "info");
      return;
    }
    try {
      const res = await window.SM_API.post("/wishlist", { product_id: productId });
      toast(res.message || "Saved to wishlist!", "success");
    } catch (err) {
      toast(err.message || "Could not save item.", "error");
    }
  }

  function renderHeader(activePage = "") {
    const header = document.getElementById("site-header");
    if (!header) return;
    const user = window.SM_API.getCachedUser();
    const isAdmin = user && user.role === "admin";

    const currentFile = (window.location.pathname.split("/").pop() || "index.html").toLowerCase();
    const params = new URLSearchParams(window.location.search);
    const currentCategory = (params.get("category") || "").toLowerCase();

    const isHome = currentFile === "index.html" || currentFile === "" || activePage === "home";
    const isProducts = currentFile === "products.html" || currentFile === "product-details.html";
    const isShopAll = isProducts && (!currentCategory || currentCategory === "all");
    const isMainline = currentFile === "products.html" && currentCategory === "mainline";
    const isPremium = currentFile === "products.html" && currentCategory === "premium";
    const isCollectors = currentFile === "products.html" && currentCategory === "collector-editions";
    const isTrackSets = currentFile === "products.html" && currentCategory === "track-sets";
    const isAdminPage = currentFile === "admin.html" || activePage === "admin";
    const isCart = currentFile === "cart.html" || currentFile === "checkout.html";
    const isOrders = currentFile === "orders.html";
    const isAccount = currentFile === "account.html";
    const isLogin = currentFile === "login.html";
    const isSignup = currentFile === "signup.html";

    header.innerHTML = `
      <div class="promo-strip">
        🔥 Hot Wheels Collectors Only — Use code <strong>WELCOME10</strong> for 10% off orders ₹500+ • Free shipping on ₹1,499+
      </div>
      <div class="site-header">
        <div class="container navbar">
          <a href="index.html" class="brand">
            <div class="brand-badge">SM</div>
            <div>
              SOUTHMOON
              <span class="sub">HOT WHEELS STORE</span>
            </div>
          </a>
          <button class="menu-toggle" id="menu-toggle" aria-label="Toggle navigation">☰</button>
          <ul class="nav-links" id="nav-links">
            <li><a href="index.html" class="${isHome ? "active" : ""}">Home</a></li>
            <li><a href="products.html" class="${isShopAll ? "active" : ""}">Shop All</a></li>
            <li><a href="products.html?category=mainline" class="${isMainline ? "active" : ""}">Mainline</a></li>
            <li><a href="products.html?category=premium" class="${isPremium ? "active" : ""}">Premium</a></li>
            <li><a href="products.html?category=collector-editions" class="${isCollectors ? "active" : ""}">Collectors</a></li>
            <li><a href="products.html?category=track-sets" class="${isTrackSets ? "active" : ""}">Track Sets</a></li>
            ${isAdmin ? `<li><a href="admin.html" class="${isAdminPage ? "active" : ""}">Admin</a></li>` : ""}
          </ul>
          <div class="nav-actions">
            <button type="button" id="theme-toggle" class="icon-btn" aria-label="Toggle theme" title="Switch theme">
              ${getTheme() === "dark" ? "☀️" : "🌙"}
            </button>
            <a href="cart.html" class="icon-btn ${isCart ? "active" : ""}" title="Shopping Cart">
              🛒 <span class="cart-badge" id="nav-cart-count">0</span>
            </a>
            ${
              user
                ? `<a href="orders.html" class="icon-btn ${isOrders ? "active" : ""}">Orders</a>
                   <a href="account.html" class="icon-btn ${isAccount ? "active" : ""}">${escapeHtml((user.name || "Account").split(" ")[0])}</a>`
                : `<a href="login.html" class="icon-btn ${isLogin ? "active" : ""}">Log In</a>
                   <a href="signup.html" class="btn btn-primary btn-sm ${isSignup ? "active" : ""}">Sign Up</a>`
            }
          </div>
        </div>
      </div>
    `;

    const themeBtn = document.getElementById("theme-toggle");
    if (themeBtn) {
      themeBtn.addEventListener("click", () => {
        applyTheme(getTheme() === "dark" ? "light" : "dark");
      });
    }

    const toggle = document.getElementById("menu-toggle");
    const links = document.getElementById("nav-links");
    if (toggle && links) {
      toggle.addEventListener("click", () => links.classList.toggle("open"));
    }
    refreshCartBadge();
  }

  function renderFooter() {
    const footer = document.getElementById("site-footer");
    if (!footer) return;
    footer.innerHTML = `
      <footer class="site-footer">
        <div class="container">
          <div class="footer-grid">
            <div>
              <div class="brand">
                <div class="brand-badge">SM</div>
                <div>
                  SOUTHMOON
                  <span class="sub">HOT WHEELS STORE</span>
                </div>
              </div>
              <p class="text-muted mt-2" style="font-size:0.9rem;">
                Dedicated exclusively to authentic Hot Wheels die-cast cars, collector editions, special series, and track sets.
              </p>
            </div>
            <div>
              <h4>Collections</h4>
              <ul>
                <li><a href="products.html?category=mainline">Mainline</a></li>
                <li><a href="products.html?category=premium">Premium</a></li>
                <li><a href="products.html?category=collector-editions">Collector Editions</a></li>
                <li><a href="products.html?category=special-editions">Special Editions</a></li>
                <li><a href="products.html?category=track-sets">Track Sets</a></li>
              </ul>
            </div>
            <div>
              <h4>Customer Care</h4>
              <ul>
                <li><a href="orders.html">Track Orders</a></li>
                <li><a href="account.html">My Account & Wishlist</a></li>
                <li><a href="cart.html">Shopping Cart</a></li>
                <li><a href="login.html">Sign In / Reset Password</a></li>
              </ul>
            </div>
            <div>
              <h4>Collector Alerts</h4>
              <p class="text-muted" style="font-size:0.86rem; margin-top:0;">Get notified about fresh Hot Wheels drops and restocks.</p>
              <form id="newsletter-form" class="flex gap-1 mt-1">
                <input type="email" id="newsletter-email" placeholder="you@example.com" required
                  style="flex:1;padding:0.55rem 0.75rem;border-radius:8px;border:1px solid var(--border);background:var(--bg-input);color:var(--text);">
                <button type="submit" class="btn btn-primary btn-sm">Join</button>
              </form>
            </div>
          </div>
          <div class="footer-bottom">
            <span>© ${new Date().getFullYear()} SouthMoon Hot Wheels Store. All rights reserved.</span>
            <span>Secure Payments via Razorpay • Email OTP Verified Accounts</span>
          </div>
        </div>
      </footer>
    `;

    const form = document.getElementById("newsletter-form");
    if (form) {
      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        const email = document.getElementById("newsletter-email").value.trim();
        try {
          const res = await window.SM_API.post("/newsletter", { email });
          toast(res.message || "Subscribed!", "success");
          form.reset();
        } catch (err) {
          toast(err.message || "Could not subscribe.", "error");
        }
      });
    }
  }

  // Global delegated clicks for add-to-cart / wishlist buttons
  document.addEventListener("click", (e) => {
    const cartBtn = e.target.closest("[data-add-cart]");
    if (cartBtn) {
      e.preventDefault();
      quickAddToCart(cartBtn.dataset.addCart, 1);
      return;
    }
    const wishBtn = e.target.closest("[data-add-wish]");
    if (wishBtn) {
      e.preventDefault();
      quickAddToWishlist(wishBtn.dataset.addWish);
    }
  });

  window.SM_UI = {
    getTheme,
    applyTheme,
    escapeHtml,
    formatPrice,
    formatDate,
    toast,
    statusBadge,
    productCardHtml,
    renderHeader,
    renderFooter,
    refreshCartBadge,
    quickAddToCart,
    quickAddToWishlist,
  };
})();
