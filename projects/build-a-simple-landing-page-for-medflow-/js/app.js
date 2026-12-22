// js/app.js

// Initialize Google Analytics
(function(i,s,o,g,r,a,m){i['GoogleAnalyticsObject']=r;i[r]=i[r]||function(){
(i[r].q=i[r].q||[]).push(arguments)},i[r].l=1*new Date();a=s.createElement(o),
m=s.getElementsByTagName(o)[0];a.async=1;a.src=g;m.parentNode.insertBefore(a,m)
})(window,document,'script','https://www.google-analytics.com/analytics.js','ga');

ga('create', 'UA-XXXXX-X', 'auto');
ga('send', 'pageview');

// Track button clicks
document.addEventListener('DOMContentLoaded', function() {
  const buttons = document.querySelectorAll('button');
  buttons.forEach(function(button) {
    button.addEventListener('click', function() {
      ga('send', 'event', 'button', 'click', button.textContent);
    });
  });
});

// Track form submissions
const form = document.querySelector('form');
form.addEventListener('submit', function() {
  ga('send', 'event', 'form', 'submit');
});

// Track scroll depth
const scrollDepth = () => {
  const scrollPosition = window.scrollY;
  const scrollHeight = document.body.scrollHeight;
  const viewportHeight = window.innerHeight;
  const scrollDepthPercentage = (scrollPosition / (scrollHeight - viewportHeight)) * 100;
  if (scrollDepthPercentage >= 25 && scrollDepthPercentage < 50) {
    ga('send', 'event', 'scroll', '25-49%');
  } else if (scrollDepthPercentage >= 50 && scrollDepthPercentage < 75) {
    ga('send', 'event', 'scroll', '50-74%');
  } else if (scrollDepthPercentage >= 75) {
    ga('send', 'event', 'scroll', '75-100%');
  }
};

window.addEventListener('scroll', scrollDepth);
