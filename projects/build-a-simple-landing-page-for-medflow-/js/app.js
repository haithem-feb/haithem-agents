// js/app.js

// Select all elements
const navbar = document.querySelector('.navbar');
const scrollDownButton = document.querySelector('.scroll-down-button');
const contactForm = document.querySelector('.contact-form');

// Add event listener to scroll down button
scrollDownButton.addEventListener('click', () => {
  window.scrollTo({
    top: window.innerHeight,
    behavior: 'smooth'
  });
});

// Add event listener to contact form submission
contactForm.addEventListener('submit', (e) => {
  e.preventDefault();
  const formData = new FormData(contactForm);
  // Send form data to server or handle locally
  console.log(formData);
});

// Add event listener to window scroll
window.addEventListener('scroll', () => {
  if (window.scrollY > 50) {
    navbar.classList.add('scrolled');
  } else {
    navbar.classList.remove('scrolled');
  }
});
