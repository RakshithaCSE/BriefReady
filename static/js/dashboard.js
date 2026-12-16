
(function () {
  var box = document.getElementById('brief');
  var btn = document.getElementById('analyze');
  var count = document.getElementById('count');
  var err = document.getElementById('error');
  var loading = document.getElementById('loading');
  var loadingText = document.getElementById('loading-text');

  var max = box.maxLength;
  var min = parseInt(box.dataset.min, 10);

  var steps = [
    'Reading the request...',
    'Separating confirmed from unclear...',
    'Looking for missing decisions...',
    'Writing client questions...',
    'Building the project brief...'
  ];

  var templates = {
    website: 'I need a website for my business. Visitors should be able to learn about our services, view information, contact us, and submit enquiries. I need an admin area to manage website content. Please clarify the target audience, design preferences, required pages, budget, and timeline.',

    mobile: 'I need a mobile application for my business. Users should be able to register, log in, view services, manage their profiles, and receive notifications. Please clarify whether the app is for Android, iOS, or both, the target audience, required features, budget, and timeline.',

    ecommerce: 'I need an e-commerce website where customers can browse products, search, add items to a cart, and place orders. Customers should be able to make online payments and track their orders. Admins should manage products, inventory, and orders. Please clarify payment methods, delivery requirements, target audience, budget, and timeline.',

    marketing: 'I need a digital marketing solution to promote my business and reach more customers. It should include social media campaigns, content planning, audience targeting, and performance reports. Please clarify the target audience, platforms, campaign goals, budget, duration, and expected results.'
  };

  var timer;

  function updateCount() {
    count.textContent = box.value.length + ' / ' + max;
  }

  box.addEventListener('input', updateCount);

  document.querySelectorAll('.chip').forEach(function (c) {
    c.addEventListener('click', function () {
      var template = c.dataset.template;

      box.value = template ? templates[template] : c.dataset.sample;

      updateCount();
      err.hidden = true;
      box.focus();
    });
  });

  function showError(msg) {
    err.textContent = msg;
    err.hidden = false;
  }

  btn.addEventListener('click', function () {
    err.hidden = true;

    var text = box.value.trim();

    if (text.length < min) {
      showError('Describe the project in at least ' + min + ' characters.');
      return;
    }

    btn.disabled = true;
    loading.hidden = false;

    var i = 0;
    loadingText.textContent = steps[0];

    clearInterval(timer);

    timer = setInterval(function () {
      i = Math.min(i + 1, steps.length - 1);
      loadingText.textContent = steps[i];
    }, 3000);

    fetch('/api/analyze', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Accept': 'application/json'
      },
      body: JSON.stringify({ request: text })
    })
    .then(async function (response) {
      var raw = await response.text();
      var data;

      try {
        data = JSON.parse(raw);
      } catch (error) {
        console.error('Server returned non-JSON response:', raw);
        throw new Error(
          'The server returned an unexpected response. Check the Flask terminal for the error.'
        );
      }

      if (!response.ok) {
        throw new Error(data.error || 'Analysis failed. Please try again.');
      }

      if (!data.url) {
        throw new Error('Analysis completed, but the result URL is missing.');
      }

      return data;
    })
    .then(function (data) {
      clearInterval(timer);
      window.location.href = data.url;
    })
    .catch(function (error) {
      clearInterval(timer);
      showError(error.message || 'Could not reach the server. Try again.');
      btn.disabled = false;
      loading.hidden = true;
      console.error('BriefReady analysis error:', error);
    });
  });
})();
