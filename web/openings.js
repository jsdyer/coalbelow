const search = document.querySelector('#search');
const rows = Array.from(document.querySelectorAll('tbody tr'));
search.addEventListener('input', () => {
  const query = search.value.trim().toLocaleLowerCase();
  let count = 0;
  for (const row of rows) {
    row.hidden = !Array.from(row.cells).some(cell => cell.textContent.toLocaleLowerCase().includes(query));
    if (!row.hidden) count++;
  }
  document.querySelector('#status').textContent = count + (count === 1 ? ' locality' : ' localities');
});
