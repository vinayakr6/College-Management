/**
 * College Management ERP - Vanilla Client JavaScript
 * Zero external library dependencies.
 */

document.addEventListener('DOMContentLoaded', function () {
  // 1. Alert dismissal
  const closeButtons = document.querySelectorAll('.alert-close');
  closeButtons.forEach(function (btn) {
    btn.addEventListener('click', function () {
      const alert = this.closest('.alert');
      if (alert) {
        alert.style.transition = 'opacity 0.25s ease, transform 0.25s ease';
        alert.style.opacity = '0';
        alert.style.transform = 'translateY(-6px)';
        setTimeout(function () {
          alert.remove();
        }, 250);
      }
    });
  });

  // 2. Auto-fill demo credentials on login page if demo pill is clicked
  const demoButtons = document.querySelectorAll('[data-demo-user]');
  demoButtons.forEach(function (pill) {
    pill.addEventListener('click', function () {
      const usernameInput = document.getElementById('id_username');
      const passwordInput = document.getElementById('id_password');
      if (usernameInput && passwordInput) {
        usernameInput.value = this.getAttribute('data-demo-user');
        passwordInput.value = this.getAttribute('data-demo-pass') || 'CollegeAdmin@2026';
        usernameInput.focus();
      }
    });
  });
});
