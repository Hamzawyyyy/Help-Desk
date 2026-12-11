// Filter type choices as a convenience; the server validates the same rule.
(() => {
  const department = document.getElementById('department_id');
  const types = document.getElementById('request_type_id');
  if (!department || !types) return;
  function filterTypes() {
    for (const option of types.options) {
      if (!option.value) continue;
      option.hidden = option.dataset.department !== department.value;
      option.disabled = option.hidden;
      if (option.disabled && option.selected) types.value = '';
    }
  }
  department.addEventListener('change', filterTypes);
  filterTypes();
})();
