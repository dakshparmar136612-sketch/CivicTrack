
/* =====================================
   CIVICTRACK UNIVERSAL THEME SYSTEM
===================================== */

// Apply the saved theme
function applyTheme(theme) {

    if (theme === "dark") {

        document.body.classList.add("dark-mode");

    } else {

        document.body.classList.remove("dark-mode");

    }

    updateThemeButton();
}


// Update the theme button text
function updateThemeButton() {

    const button = document.getElementById(
        "civictrack-theme-button"
    );

    if (!button) return;

    if (document.body.classList.contains("dark-mode")) {

        button.textContent = "☀️ Light Mode";

    } else {

        button.textContent = "🌙 Dark Mode";

    }

}


// Create the theme button automatically
function createThemeButton() {

    if (document.getElementById("civictrack-theme-button")) {
        return;
    }

    const button = document.createElement("button");

    button.id = "civictrack-theme-button";

    button.type = "button";

    button.addEventListener("click", function () {

        const isDark = document.body.classList.contains(
            "dark-mode"
        );

        if (isDark) {

            localStorage.setItem("civictrack-theme", "light");

            applyTheme("light");

        } else {

            localStorage.setItem("civictrack-theme", "dark");

            applyTheme("dark");

        }

    });

    document.body.appendChild(button);

    updateThemeButton();

}


// Load saved theme when the page opens
const savedTheme = localStorage.getItem("civictrack-theme");

if (savedTheme === "dark") {

    document.body.classList.add("dark-mode");

}


// Create button after page loads
document.addEventListener("DOMContentLoaded", function () {

    createThemeButton();

});
