const modal = document.getElementById('login-modal');
const openBtn = document.getElementById('open-login');
const closeBtn = document.getElementById('close-login');
const loginForm = document.getElementById('login-form');

// Open the pop-up when "Log in" is clicked
openBtn.addEventListener('click', () => {
    modal.showModal();
});

// Close the pop-up when the "X" is clicked
closeBtn.addEventListener('click', () => {
    modal.close();
});

// Close if the user clicks outside the pop-up box
modal.addEventListener('click', (e) => {
    if (e.target === modal) {
        modal.close();
    }
});

// Handle form submission (e.g., redirect to your welcome page)
loginForm.addEventListener('submit', (e) => {
    e.preventDefault(); // Prevents default page reload
    // Replace 'dashboard.html' with the actual filename of your "Welcome John Doe!" page
    window.location.href = 'home.html';
});