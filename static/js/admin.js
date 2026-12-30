/* پنل مدیریت — تعامل‌های پایه */
"use strict";

(function () {
  /* سایدبار موبایل */
  const toggle = document.getElementById("adm-menu-toggle");
  const sidebar = document.getElementById("adm-sidebar");
  if (toggle && sidebar) {
    toggle.addEventListener("click", (event) => {
      event.stopPropagation();
      sidebar.classList.toggle("open");
    });
    document.addEventListener("click", (event) => {
      if (sidebar.classList.contains("open")
          && !event.target.closest("#adm-sidebar, #adm-menu-toggle")) {
        sidebar.classList.remove("open");
      }
    });
  }

  /* تأیید حذف روی همه فرم‌های delete */
  document.querySelectorAll("form[action*='delete']").forEach((form) => {
    if (!form.onsubmit) {
      form.addEventListener("submit", (event) => {
        if (!confirm("از انجام این عملیات مطمئن هستید؟")) event.preventDefault();
      });
    }
  });
})();
