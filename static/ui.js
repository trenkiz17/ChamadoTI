document.querySelector('#print')?.addEventListener('click', () => window.print());
const statusField = document.querySelector('[name=status]#state');
if (statusField) {
  function updateForm() {
    document.querySelector('[name=note]').required = statusField.value === 'Resolvido';
    document.querySelector('[name=agent]').required = statusField.value !== 'Aberto';
  }
  statusField.addEventListener('change', updateForm);
  updateForm();
}
