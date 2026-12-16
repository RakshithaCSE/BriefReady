(function () {
  var root = document.querySelector('.result');
  var id = root.dataset.id;
  var label = document.getElementById('progress-label');
  var fill = document.getElementById('bar-fill');
  var bar = document.querySelector('.bar');

  document.querySelectorAll('.checklist input').forEach(function (box) {
    box.addEventListener('change', function () {
      var wanted = box.checked;
      fetch('/api/analysis/' + id + '/checklist', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ index: parseInt(box.dataset.index, 10), done: wanted })
      }).then(function (r) { return r.json(); }).then(function (d) {
        if (d.error) { box.checked = !wanted; return; }
        label.textContent = d.done + ' of ' + d.total + ' done';
        fill.style.width = (d.total ? d.done / d.total * 100 : 0) + '%';
        bar.setAttribute('aria-valuenow', d.done);
      }).catch(function () { box.checked = !wanted; });
    });
  });

  var copy = document.getElementById('copy-questions');
  copy.addEventListener('click', function () {
    var lines = Array.prototype.map.call(document.querySelectorAll('#questions .q'), function (q, i) {
      return (i + 1) + '. ' + q.textContent.trim();
    }).join('\n');
    navigator.clipboard.writeText(lines).then(function () {
      copy.textContent = 'Copied';
      setTimeout(function () { copy.textContent = 'Copy all'; }, 1800);
    });
  });
})();
