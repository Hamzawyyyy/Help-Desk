// Member 1 — shared browser behaviour

// Ask for confirmation before submitting any form with data-confirm="message".
document.addEventListener("submit", function (event) {
  const message = event.target.getAttribute("data-confirm");
  if (message && !window.confirm(message)) {
    event.preventDefault();
  }
});

// Fade out success messages after 4 seconds.
setTimeout(function () {
  document.querySelectorAll(".alert-success").forEach(function (alert) {
    alert.classList.remove("show");
  });
}, 4000);


// Show / hide password: every password box gets a "Show" button next to it.
document.querySelectorAll('input[type="password"]').forEach(function (input) {
  const group = document.createElement("div");
  group.className = "input-group password-toggle " + (input.classList.contains("mb-3") ? "mb-3" : "");
  input.classList.remove("mb-3");
  input.parentNode.insertBefore(group, input);
  group.appendChild(input);

  const button = document.createElement("button");
  button.type = "button";                                   // never submits the form
  button.className = "btn btn-outline-secondary";
  button.textContent = "Show";
  button.setAttribute("aria-label", "Show password");
  button.setAttribute("aria-pressed", "false");
  if (input.id) {
    button.setAttribute("aria-controls", input.id);
  }
  group.appendChild(button);

  button.addEventListener("click", function () {
    const showing = input.type === "text";
    input.type = showing ? "password" : "text";
    button.textContent = showing ? "Show" : "Hide";
    button.setAttribute("aria-label", showing ? "Show password" : "Hide password");
    button.setAttribute("aria-pressed", showing ? "false" : "true");
    input.focus();
  });

  // Hide the password again before the form is sent, so the browser never stores it as plain text.
  if (input.form) {
    input.form.addEventListener("submit", function () {
      input.type = "password";
    });
  }
});