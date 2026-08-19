/**
 * Lumen Photography — site behaviors
 * Public Google Calendar Appointment Schedule booking page only.
 */
const GOOGLE_CALENDAR_URL = "https://calendar.app.google/6GEiGC3b8FUxz7rf6";

(function () {
  const header = document.querySelector(".site-header");
  const toggle = document.querySelector(".menu-toggle");
  const mobileNav = document.querySelector(".mobile-nav");

  function setMenuOpen(open) {
    if (!toggle || !mobileNav) return;
    toggle.setAttribute("aria-expanded", open ? "true" : "false");
    toggle.setAttribute("aria-label", open ? "Close menu" : "Open menu");
    mobileNav.classList.toggle("is-open", open);
    document.body.classList.toggle("nav-open", open);
  }

  if (toggle && mobileNav) {
    toggle.addEventListener("click", () => {
      const open = toggle.getAttribute("aria-expanded") !== "true";
      setMenuOpen(open);
    });

    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") setMenuOpen(false);
    });

    // Close after link selection without blocking navigation.
    mobileNav.querySelectorAll("a[href]").forEach((link) => {
      link.addEventListener("click", () => {
        window.setTimeout(() => setMenuOpen(false), 0);
      });
    });
  }

  if (header) {
    const onScroll = () => {
      header.classList.toggle("is-scrolled", window.scrollY > 40);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
  }

  function setCalendarUnavailable(control, label) {
    control.setAttribute("aria-disabled", "true");
    control.classList.add("btn-placeholder");
    control.classList.remove("btn-primary");
    if (control.tagName === "A") {
      control.setAttribute("role", "button");
      control.removeAttribute("href");
      control.removeAttribute("target");
      control.removeAttribute("rel");
    }
    label.textContent = "Calendar scheduling unavailable";
    control.setAttribute(
      "aria-label",
      "Calendar scheduling is temporarily unavailable. Please contact us directly."
    );
    let note = control.parentElement && control.parentElement.querySelector("[data-calendar-fallback]");
    if (!note) {
      note = document.createElement("p");
      note.className = "demo-notice calendar-fallback";
      note.setAttribute("data-calendar-fallback", "");
      note.setAttribute("role", "status");
      control.insertAdjacentElement("afterend", note);
    }
    note.textContent =
      "Calendar scheduling is temporarily unavailable. Please contact us directly.";
    control.addEventListener("click", (event) => {
      event.preventDefault();
    });
  }

  function wireCalendarControl(control) {
    const label = control.querySelector("[data-calendar-label]") || control;
    const url = typeof GOOGLE_CALENDAR_URL === "string" ? GOOGLE_CALENDAR_URL.trim() : "";

    if (!url) {
      setCalendarUnavailable(control, label);
      return;
    }

    const accessibleName =
      "View Available Times (opens Google Calendar scheduling in a new tab)";
    control.setAttribute("aria-label", accessibleName);
    control.removeAttribute("aria-disabled");
    control.classList.remove("btn-placeholder");

    if (control.tagName === "A") {
      control.setAttribute("href", url);
      control.setAttribute("target", "_blank");
      control.setAttribute("rel", "noopener noreferrer");
      return;
    }

    // Button: open only on direct user action
    control.addEventListener("click", (event) => {
      event.preventDefault();
      window.open(url, "_blank", "noopener,noreferrer");
    });
  }

  document.querySelectorAll("[data-calendar-link]").forEach(wireCalendarControl);

  const form = document.querySelector("[data-contact-form]");
  if (form) {
    const status = form.querySelector("[data-form-status]");
    const fields = ["name", "email", "message"];

    function showStatus(message, type) {
      if (!status) return;
      status.textContent = message;
      status.classList.add("is-visible");
      status.classList.toggle("is-error", type === "error");
      status.classList.toggle("is-info", type === "info");
    }

    function clearErrors() {
      form.querySelectorAll(".form-field").forEach((field) => {
        field.classList.remove("is-invalid");
        const err = field.querySelector(".error");
        if (err) err.textContent = "";
      });
    }

    form.addEventListener("submit", (event) => {
      event.preventDefault();
      clearErrors();
      let valid = true;

      fields.forEach((name) => {
        const input = form.elements.namedItem(name);
        const field = input && input.closest(".form-field");
        if (!input || !field) return;
        const value = String(input.value || "").trim();
        let message = "";
        if (!value) {
          message = "This field is required.";
        } else if (name === "email" && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)) {
          message = "Enter a valid email address.";
        }
        if (message) {
          valid = false;
          field.classList.add("is-invalid");
          const err = field.querySelector(".error");
          if (err) err.textContent = message;
        }
      });

      if (!valid) {
        showStatus("Please correct the highlighted fields.", "error");
        return;
      }

      showStatus(
        "This is a demonstration form. Email submission is not configured yet — no message was sent. Please email hello@example.com directly.",
        "info"
      );
    });
  }
})();
