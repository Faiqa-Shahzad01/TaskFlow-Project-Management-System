(() => {
  const $ = (id) => document.getElementById(id);
  const message = $('message');
  const loginTab = $('login-tab');
  const registerTab = $('register-tab');
  const loginForm = $('login-form');
  const registerForm = $('register-form');

  function showMessage(text, type = 'error') {
    message.textContent = text;
    message.className = `message show ${type}`;
  }
  function clearMessage() {
    message.textContent = '';
    message.className = 'message';
  }
  function setMode(mode) {
    const isLogin = mode === 'login';
    loginForm.classList.toggle('hidden', !isLogin);
    registerForm.classList.toggle('hidden', isLogin);
    loginTab.classList.toggle('active', isLogin);
    registerTab.classList.toggle('active', !isLogin);
    loginTab.setAttribute('aria-selected', String(isLogin));
    registerTab.setAttribute('aria-selected', String(!isLogin));
    $('form-title').textContent = isLogin ? 'Welcome back' : 'Create your account';
    $('form-subtitle').textContent = isLogin ? 'Sign in to pick up where you left off.' : 'Set up your private workspace in a moment.';
    clearMessage();
  }
  loginTab.addEventListener('click', () => setMode('login'));
  registerTab.addEventListener('click', () => setMode('register'));

  async function submitAuth(path, payload, button, idleText) {
    button.disabled = true;
    button.querySelector('span').textContent = path.endsWith('login') ? 'Signing in…' : 'Creating account…';
    clearMessage();
    try {
      const response = await fetch(`/api/auth/${path}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        const detail = Array.isArray(data.detail)
          ? data.detail.map((item) => item.msg).join(' ')
          : data.detail;
        throw new Error(detail || 'Something went wrong. Please try again.');
      }
      localStorage.setItem('tf_token', data.token);
      localStorage.setItem('tf_user', JSON.stringify(data.user));
      showMessage('Success. Opening your workspace…', 'success');
      window.setTimeout(() => { window.location.href = '/dashboard'; }, 450);
    } catch (error) {
      showMessage(error.message || 'Unable to connect to TaskFlow.');
      button.disabled = false;
      button.querySelector('span').textContent = idleText;
    }
  }

  loginForm.addEventListener('submit', (event) => {
    event.preventDefault();
    const email = $('login-email').value.trim();
    const password = $('login-password').value;
    if (!email || !password) return showMessage('Enter your email and password.');
    submitAuth('login', { email, password }, $('login-button'), 'Sign in to TaskFlow');
  });

  registerForm.addEventListener('submit', (event) => {
    event.preventDefault();
    const name = $('register-name').value.trim();
    const email = $('register-email').value.trim();
    const password = $('register-password').value;
    if (name.length < 2) return showMessage('Enter your name (at least 2 characters).');
    if (!email) return showMessage('Enter a valid email address.');
    if (password.length < 8) return showMessage('Use a password with at least 8 characters.');
    submitAuth('register', { name, email, password }, $('register-button'), 'Create your workspace');
  });

  const existingToken = localStorage.getItem('tf_token');
  if (existingToken) {
    fetch('/api/auth/me', { headers: { Authorization: `Bearer ${existingToken}` } })
      .then((response) => {
        if (response.ok) window.location.replace('/dashboard');
        else { localStorage.removeItem('tf_token'); localStorage.removeItem('tf_user'); }
      })
      .catch(() => { /* Keep the login form available while the API is offline. */ });
  }
})();
