/* ============================================================
   PG Hostel — Main JS
   ============================================================ */

document.addEventListener('DOMContentLoaded', function () {

  // ---- Mobile sidebar toggle ----
  const sidebar = document.getElementById('sidebar');
  const overlay = document.getElementById('sidebarOverlay');
  const toggleBtn = document.getElementById('sidebarToggle');

  function openSidebar() {
    sidebar && sidebar.classList.add('open');
    overlay && overlay.classList.add('show');
  }
  function closeSidebar() {
    sidebar && sidebar.classList.remove('open');
    overlay && overlay.classList.remove('show');
  }

  toggleBtn && toggleBtn.addEventListener('click', openSidebar);
  overlay && overlay.addEventListener('click', closeSidebar);

  // ---- Auto-dismiss alerts after 4s ----
  document.querySelectorAll('.alert-auto-dismiss').forEach(function (el) {
    setTimeout(function () {
      const bsAlert = bootstrap.Alert.getOrCreateInstance(el);
      bsAlert && bsAlert.close();
    }, 4000);
  });

  // ---- Toast notifications ----
  document.querySelectorAll('.toast').forEach(function (el) {
    const toast = new bootstrap.Toast(el, { delay: 4000 });
    toast.show();
  });

  // ---- Loading spinner on form submit ----
  document.querySelectorAll('form.submit-loading').forEach(function (form) {
    form.addEventListener('submit', function () {
      const btn = form.querySelector('button[type="submit"]');
      if (btn) btn.classList.add('loading');
    });
  });

  // ---- Confirm modal wiring ----
  // Any element with data-confirm-modal="modalId" triggers that modal
  // and sets the form action on the hidden form inside the modal
  document.querySelectorAll('[data-confirm-target]').forEach(function (btn) {
    btn.addEventListener('click', function (e) {
      e.preventDefault();
      const modalId = btn.getAttribute('data-confirm-target');
      const action  = btn.getAttribute('data-action');
      const modal   = document.getElementById(modalId);
      if (!modal) return;
      const confirmForm = modal.querySelector('form');
      if (confirmForm && action) confirmForm.action = action;
      const bsModal = new bootstrap.Modal(modal);
      bsModal.show();
    });
  });

  // ---- Search input clear button ----
  const searchInput = document.getElementById('searchInput');
  const clearBtn    = document.getElementById('clearSearch');
  if (searchInput && clearBtn) {
    searchInput.addEventListener('input', function () {
      clearBtn.style.display = this.value ? 'inline-block' : 'none';
    });
  }

});
