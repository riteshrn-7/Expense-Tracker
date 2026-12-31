// Demo sign-in only: it runs in the browser and does not protect the backend or its data.
if (!sessionStorage.getItem("user")) location.replace("login.html");
addEventListener("DOMContentLoaded", () => {
  document.getElementById("logout").onclick = () => {
    sessionStorage.removeItem("user");
    location.replace("login.html");
  };
});
