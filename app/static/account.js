(() => {
  document.querySelectorAll('[data-password-target]').forEach((button) => {
    const field = document.getElementById(button.dataset.passwordTarget);
    const label = button.dataset.passwordTarget === 'confirm-password' ? 'confirmation password' : 'password';
    button.addEventListener('click', () => {
      const reveal = field.type === 'password';
      field.type = reveal ? 'text' : 'password';
      button.setAttribute('aria-pressed', String(reveal));
      button.textContent = `${reveal ? 'Hide' : 'Show'} ${label}`;
    });
  });
  const error = document.querySelector('.account-message.error');
  if (error) error.focus();
})();
