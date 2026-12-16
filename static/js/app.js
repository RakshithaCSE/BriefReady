// Landing page: tap a highlight to read the AI's note.
document.querySelectorAll('.mk').forEach(function (btn) {
  btn.addEventListener('click', function () {
    var note = document.getElementById('markup-note');
    document.querySelectorAll('.mk').forEach(function (b) { b.setAttribute('aria-pressed', 'false'); });
    btn.setAttribute('aria-pressed', 'true');
    var kind = btn.dataset.kind.toLowerCase();
    note.className = 'markup-note ' + (kind === 'confirmed' ? 'ok' : kind === 'unclear' ? 'vague' : 'gap');
    note.innerHTML = '';
    var s = document.createElement('strong');
    s.textContent = btn.dataset.kind;
    var t = document.createElement('span');
    t.textContent = btn.dataset.note.replace(/^[A-Za-z]+:\s*/, '');
    note.append(s, t);
  });
});

// Confirm prompts for delete forms.
document.querySelectorAll('form[data-confirm]').forEach(function (f) {
  f.addEventListener('submit', function (e) {
    if (!window.confirm(f.dataset.confirm)) e.preventDefault();
  });
});
