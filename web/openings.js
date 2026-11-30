const search = document.querySelector('#search');
const normalize = value => value.normalize('NFKD').replace(/\p{Mark}/gu, '').toLocaleLowerCase('en-CA').replace(/[^\p{Letter}\p{Number}]+/gu,' ').trim();
const rows = Array.from(document.querySelectorAll('tbody tr'), row => ({
  row,
  text: normalize(Array.from(row.cells, cell => cell.textContent).join(' ')),
}));
search.addEventListener('input', () => {
  const terms = normalize(search.value).split(/\s+/).filter(Boolean);
  let count = 0;
  for (const {row, text} of rows) {
    row.hidden = !terms.every(term => text.includes(term));
    if (!row.hidden) count++;
  }
  document.querySelector('#status').textContent = count ? count + (count === 1 ? ' matching locality' : ' matching localities') : 'No matching localities. Try a county, opening type or commodity.';
});
