/* ==========================================================================
   BLISSFUL ABODES — Interactive Frontend Logic
   ========================================================================== */

document.addEventListener("DOMContentLoaded", () => {
  const navbar = document.querySelector(".ba-navbar");
  const overlay = document.getElementById("ba-loading-overlay");

  // Sticky navbar elevation on scroll
  window.addEventListener("scroll", () => {
    if (!navbar) return;
    if (window.scrollY > 30) {
      navbar.classList.add("scrolled");
    } else {
      navbar.classList.remove("scrolled");
    }
  });

  // Loading indicator on form submissions marked with data-loading
  document.querySelectorAll("form[data-loading]").forEach((form) => {
    form.addEventListener("submit", () => {
      if (form.checkValidity() && overlay) {
        overlay.classList.add("active");
      }
    });
  });

  // Date input coordination (ensure check-out > check-in)
  document.querySelectorAll("[data-checkin]").forEach((checkInInput) => {
    const group = checkInInput.closest("form") || document;
    const checkOutInput = group.querySelector("[data-checkout]");
    if (!checkOutInput) return;

    const syncMinCheckout = () => {
      if (!checkInInput.value) return;
      const dt = new Date(checkInInput.value + "T00:00:00");
      dt.setDate(dt.getDate() + 1);
      const minOut = dt.toISOString().split("T")[0];
      checkOutInput.min = minOut;
      if (checkOutInput.value && checkOutInput.value < minOut) {
        checkOutInput.value = minOut;
      }
    };

    checkInInput.addEventListener("change", syncMinCheckout);
    syncMinCheckout();
  });

  // Auto-dismiss non-error flash alerts after 6 seconds
  setTimeout(() => {
    document.querySelectorAll(".alert.ba-auto-dismiss").forEach((el) => {
      const bsAlert = bootstrap.Alert.getOrCreateInstance(el);
      bsAlert.close();
    });
  }, 6000);
});

/**
 * Read CSRF token exposed in base.html meta tag.
 */
function getCsrfToken() {
  const meta = document.querySelector('meta[name="csrf-token"]');
  return meta ? meta.getAttribute("content") : "";
}

/**
 * Unified JSON fetch helper wired with Flask-WTF CSRF header.
 */
async function apiFetch(url, options = {}) {
  const headers = {
    Accept: "application/json",
    ...(options.headers || {}),
  };
  if (options.method && options.method.toUpperCase() !== "GET") {
    headers["X-CSRFToken"] = getCsrfToken();
    if (options.body && !(options.body instanceof FormData)) {
      headers["Content-Type"] = "application/json";
    }
  }
  const response = await fetch(url, { ...options, headers });
  const data = await response.json().catch(() => ({}));
  return { ok: response.ok, status: response.status, ...data };
}

/**
 * Display a luxury toast notification for asynchronous backend responses.
 */
function showToast(message, variant = "success") {
  const container = document.getElementById("baToastContainer");
  if (!container || typeof bootstrap === "undefined") return;
  const toastEl = document.createElement("div");
  toastEl.className = `toast align-items-center text-bg-${variant} border-0 shadow`;
  toastEl.setAttribute("role", "status");
  toastEl.innerHTML = `
    <div class="d-flex">
      <div class="toast-body">${message}</div>
      <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast" aria-label="Close"></button>
    </div>
  `;
  container.appendChild(toastEl);
  const toast = new bootstrap.Toast(toastEl, { delay: 4000 });
  toast.show();
  toastEl.addEventListener("hidden.bs.toast", () => toastEl.remove());
}

/**
 * Live availability & pricing checker for room_details.html and booking.html
 */
async function checkRoomAvailability(roomId, checkIn, checkOut, guests, promoCode = "") {
  const params = new URLSearchParams({
    check_in: checkIn,
    check_out: checkOut,
    guests: guests,
    promo_code: promoCode,
  });
  return apiFetch(`/api/rooms/${encodeURIComponent(roomId)}/availability?${params}`);
}
