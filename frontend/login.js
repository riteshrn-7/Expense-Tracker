const $ = (id) => document.getElementById(id);
let signingUp = false;

async function hash(password, salt) {
  const enc = new TextEncoder();
  const key = await crypto.subtle.importKey("raw", enc.encode(password), "PBKDF2", false, ["deriveBits"]);
  const bits = await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: enc.encode(salt), iterations: 100000 }, key, 256);
  return Array.from(new Uint8Array(bits), (b) => b.toString(16).padStart(2, "0")).join("");
}

$("switch").onclick = () => {
  signingUp = !signingUp;
  $("title").textContent = $("submit").textContent = signingUp ? "Sign up" : "Log in";
  $("switch").textContent = signingUp ? "I already have an account" : "Create an account";
  $("message").textContent = "";
};

$("form").onsubmit = async (event) => {
  event.preventDefault();
  const email = $("email").value.trim().toLowerCase();
  const users = JSON.parse(localStorage.getItem("users") || "{}");
  if (signingUp) {
    if (users[email]) return ($("message").textContent = "That email already has an account. Log in instead.");
    const salt = crypto.randomUUID();
    users[email] = { salt, hash: await hash($("password").value, salt) };
    localStorage.setItem("users", JSON.stringify(users));
  } else if (!users[email] || users[email].hash !== (await hash($("password").value, users[email].salt))) {
    return ($("message").textContent = "Wrong email or password.");
  }
  sessionStorage.setItem("user", email);
  location.replace("index.html");
};
