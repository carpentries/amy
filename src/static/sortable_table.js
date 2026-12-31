/* Sort and search a table in the browser. Meant for short tables; long lists should be sorted, searched and
   paginated by the server (see training requests).

   <input type="search" data-table-search="my-table">   optional search box, takes ID of the table
   <table id="my-table" data-sortable-table>            table with a single <tbody>
     <th data-sortable>Name</th>                        header has to start with the name of the column
   <p data-table-empty="my-table" hidden>…</p>          optional message displayed when nothing was found */

function sortableTable(table) {
  const body = table.tBodies[0];
  const headers = Array.from(table.querySelectorAll("th[data-sortable]"));
  const searchBox = document.querySelector(`[data-table-search="${table.id}"]`);
  const emptyMessage = document.querySelector(`[data-table-empty="${table.id}"]`);
  const collator = new Intl.Collator(undefined, { numeric: true, sensitivity: "base" });

  const cellText = (cell) => cell.textContent.trim().replace(/\s+/g, " ");
  const rows = Array.from(body.rows, (row) => {
    const cells = Array.from(row.cells, cellText);
    return { row, cells, text: cells.join(" ").toLowerCase() };
  });
  let sortedBy = null; // header of the column

  const compare = (column, descending) => (a, b) => {
    const [first, second] = [a.cells[column], b.cells[column]];
    // rows without a value always go last
    const isBlank = (text) => text === "" || text === "—";
    if (isBlank(first) || isBlank(second)) return isBlank(first) - isBlank(second);
    return descending ? collator.compare(second, first) : collator.compare(first, second);
  };

  const render = () => {
    const words = (searchBox?.value || "").toLowerCase().split(/\s+/).filter(Boolean);
    const visible = rows.filter(({ text }) => words.every((word) => text.includes(word)));
    if (sortedBy) visible.sort(compare(sortedBy.cellIndex, sortedBy.ariaSort === "descending"));

    // Rows are removed instead of hidden, because hidden ones would break table stripes.
    body.replaceChildren(...visible.map(({ row }) => row));
    if (emptyMessage) emptyMessage.hidden = visible.length > 0;
  };

  headers.forEach((header) => {
    const label = header.firstChild; // there may be a help icon after it
    const icon = document.createElement("i");
    icon.className = "fas fa-sort text-muted";
    icon.ariaHidden = "true";
    const button = document.createElement("button");
    button.type = "button";
    button.className = "btn btn-link p-0 fw-bold text-reset text-decoration-none text-start";
    label.replaceWith(button, " ");
    button.append(label.textContent.trim(), " ", icon);

    button.addEventListener("click", () => {
      const direction = header.ariaSort === "ascending" ? "descending" : "ascending";
      headers.forEach((other) => {
        other.removeAttribute("aria-sort");
        other.querySelector("button i").className = "fas fa-sort text-muted";
      });
      header.ariaSort = direction;
      icon.className = direction === "ascending" ? "fas fa-sort-up" : "fas fa-sort-down";
      sortedBy = header;
      render();
    });
  });

  searchBox?.addEventListener("input", render);
  render(); // browsers may restore the text in the search box
}

document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("[data-sortable-table]").forEach(sortableTable);
});
