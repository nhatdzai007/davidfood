// Chef month calendar: drag the orange token onto a day to add a day off, drag an existing day off to move it.
(() => {
  const root = document.querySelector('[data-chef-calendar]');
  if (!root) return;
  const addForm = root.querySelector('[data-calendar-add]');
  const moveForm = root.querySelector('[data-calendar-move]');
  let dragging = null; // {kind: 'new'} or {kind: 'move', url}

  root.querySelectorAll('[data-new-dayoff]').forEach(token => token.addEventListener('dragstart', event => {
    dragging = {kind: 'new'};
    event.dataTransfer.setData('text/plain', 'dayoff');
    event.dataTransfer.effectAllowed = 'copy';
  }));
  root.querySelectorAll('[data-dayoff-move]').forEach(chip => chip.addEventListener('dragstart', event => {
    dragging = {kind: 'move', url: chip.dataset.dayoffMove};
    event.dataTransfer.setData('text/plain', 'move');
    event.dataTransfer.effectAllowed = 'move';
  }));
  document.addEventListener('dragend', () => {
    dragging = null;
    root.querySelectorAll('.is-drop-target').forEach(cell => cell.classList.remove('is-drop-target'));
  });

  root.querySelectorAll('[data-drop-date]').forEach(cell => {
    cell.addEventListener('dragover', event => {
      if (!dragging) return;
      event.preventDefault();
      cell.classList.add('is-drop-target');
    });
    cell.addEventListener('dragleave', () => cell.classList.remove('is-drop-target'));
    cell.addEventListener('drop', event => {
      event.preventDefault();
      if (!dragging) return;
      const date = cell.dataset.dropDate;
      if (dragging.kind === 'new') {
        addForm.elements.date.value = date;
        addForm.submit();
      } else {
        moveForm.action = dragging.url;
        moveForm.elements.date.value = date;
        moveForm.submit();
      }
    });
    // Touch screens and keyboards have no drag & drop: tapping a day fills the "add day off" form instead.
    cell.addEventListener('click', event => {
      if (event.target.closest('a, [draggable="true"]')) return;
      const input = document.querySelector('#addDayOff input[name="date"]');
      if (!input) return;
      input.value = cell.dataset.dropDate;
      document.getElementById('addDayOff').scrollIntoView({behavior: 'smooth', block: 'center'});
      input.focus();
    });
  });
})();
