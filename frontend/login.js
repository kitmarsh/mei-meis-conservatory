const loginForm = document.getElementById("login-form");
const errorMsg = document.getElementById("login-error");

if (loginForm) {
  loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    errorMsg.hidden = true;

    const username = document.getElementById("username").value.trim();
    const password = document.getElementById("password").value;

    /*
    // --- BACKEND HANDOFF EXAMPLE ---
    // Uncomment when your backend team finishes POST /api/login:
    try {
      const res = await fetch("/api/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password })
      });

      if (!res.ok) {
        const data = await res.json();
        errorMsg.textContent = data.message || "Invalid username or password.";
        errorMsg.hidden = false;
        return;
      }
    } catch (err) {
      errorMsg.textContent = "Unable to connect to server.";
      errorMsg.hidden = false;
      return;
    }
    */

    // Temporary front-end redirect (change to "home.html" or "schedule.html" as needed)
    if (username && password) {
      window.location.href = "home.html";
    }
  });
}