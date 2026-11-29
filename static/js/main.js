/**
 * College Management ERP - Vanilla Client JavaScript
 * Handles sidebar collapse/drawer, topbar menus, alerts, password visibility, and loading states.
 */

document.addEventListener('DOMContentLoaded', function () {
  // 1. Collapsible Left Sidebar (Desktop rail + Mobile off-canvas drawer)
  const toggleBtn = document.getElementById('sidebarToggleBtn');
  const backdrop = document.getElementById('sidebarBackdrop');

  if (toggleBtn) {
    toggleBtn.addEventListener('click', function () {
      if (window.innerWidth <= 768) {
        document.body.classList.toggle('sidebar-mobile-open');
      } else {
        const collapsed = document.body.classList.toggle('sidebar-collapsed');
        try {
          localStorage.setItem('erp_sidebar_collapsed', collapsed ? '1' : '0');
        } catch (e) {}
      }
    });
  }

  if (backdrop) {
    backdrop.addEventListener('click', function () {
      document.body.classList.remove('sidebar-mobile-open');
    });
  }

  // Close mobile drawer when navigating cleanly
  window.addEventListener('resize', function () {
    if (window.innerWidth > 768) {
      document.body.classList.remove('sidebar-mobile-open');
    }
  });

  // 2. Topbar User Profile Dropdown
  const userBtn = document.getElementById('userDropdownTrigger');
  const userMenu = document.getElementById('userDropdownMenu');
  if (userBtn && userMenu) {
    userBtn.addEventListener('click', function (e) {
      e.stopPropagation();
      const open = userMenu.classList.toggle('open');
      userBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
    document.addEventListener('click', function (e) {
      if (!userMenu.contains(e.target) && !userBtn.contains(e.target)) {
        userMenu.classList.remove('open');
        userBtn.setAttribute('aria-expanded', 'false');
      }
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') {
        userMenu.classList.remove('open');
        userBtn.setAttribute('aria-expanded', 'false');
      }
    });
  }

  // 3. Alert Dismissal
  document.querySelectorAll('.alert-close').forEach(function (btn) {
    btn.addEventListener('click', function () {
      const alertEl = this.closest('.alert');
      if (alertEl) {
        alertEl.style.transition = 'opacity 0.2s ease, transform 0.2s ease';
        alertEl.style.opacity = '0';
        alertEl.style.transform = 'translateY(-4px)';
        setTimeout(function () {
          alertEl.remove();
        }, 200);
      }
    });
  });

  // 4. Password Visibility Toggle on Login Page
  const pwdToggle = document.getElementById('togglePwd');
  const pwdInput = document.getElementById('id_password');
  const eyeIcon = document.getElementById('eyeIcon');
  if (pwdToggle && pwdInput && eyeIcon) {
    pwdToggle.addEventListener('click', function () {
      const reveal = pwdInput.type === 'password';
      pwdInput.type = reveal ? 'text' : 'password';
      pwdToggle.setAttribute('aria-pressed', reveal ? 'true' : 'false');
      eyeIcon.innerHTML = reveal
        ? '<path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24"/><line x1="1" y1="1" x2="23" y2="23"/>'
        : '<path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/>';
    });
  }

  // 5. Development Quick-Fill Handler (only active when rendered in dev mode)
  document.querySelectorAll('[data-demo-user]').forEach(function (pill) {
    pill.addEventListener('click', function () {
      const usernameInput = document.getElementById('id_username');
      const passwordInput = document.getElementById('id_password');
      if (usernameInput && passwordInput) {
        usernameInput.value = this.getAttribute('data-demo-user');
        passwordInput.value = this.getAttribute('data-demo-pass') || '';
        usernameInput.focus();
      }
    });
  });
});
