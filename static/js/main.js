/**
 * College Management ERP - Vanilla Client JavaScript
 * Zero external library dependencies.
 */

document.addEventListener('DOMContentLoaded', function () {
  // 1. Collapsible Left Sidebar (Desktop collapse + Mobile drawer)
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

  // 1b. User dropdown menu toggle in topbar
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

  // 2. Alert dismissal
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

  // 3. Auto-fill demo credentials on login page if demo pill is clicked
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
