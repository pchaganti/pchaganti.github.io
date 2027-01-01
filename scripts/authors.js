// Search and letter filtering for the baked alphabetical index. The static
// author links are real anchors and keep working without JavaScript.
(() => {
  const fold = window.biblioFold || ((text) => text);
  const surnameOf = window.biblioSurnameOf || ((text) => text);
  const queryBox = document.getElementById("authorSearch");
  const count = document.getElementById("authorCount");
  const nav = document.getElementById("letterNav");
  const noResults = document.getElementById("noAuthorResults");
  const totalCount = document.querySelectorAll(".author").length;
  const compact = (text) => text.replace(/[^a-z0-9]+/g, "");
  let letter = "";

  const sections = [...document.querySelectorAll(".author-letter")].map((section) => ({
    section,
    letter: section.id.slice("letter-".length),
    rows: [...section.querySelectorAll(".author")].map((row) => {
      row.querySelectorAll(".work").forEach((work) => {
        work.dataset.year = work.querySelector(".work-year").textContent;
      });
      const name = row.querySelector(".author-name");
      const author = name.textContent;
      const anchor = new URL(name.href, location.href);
      anchor.searchParams.set("author", author);
      name.href = anchor;
      return {
        row,
        letter: (fold(surnameOf(author))[0] || "#").toUpperCase(),
        text: fold(row.textContent),
        compact: compact(fold(row.textContent)),
      };
    }),
  }));

  function render() {
    const raw = queryBox.value.trim();
    if (raw) letter = "";
    const query = fold(raw);
    const shortQuery = compact(query);
    let matches = 0;
    sections.forEach(({ section, letter: initial, rows }) => {
      let shown = 0;
      rows.forEach((entry) => {
        const textHit = !query || entry.text.includes(query) ||
          (shortQuery.length > 1 && entry.compact.includes(shortQuery));
        entry.row.hidden = !(textHit && (!letter || entry.letter === letter));
        if (!entry.row.hidden) shown++;
      });
      section.hidden = letter ? initial !== letter : !shown;
      matches += shown;
    });
    count.textContent = query || letter
      ? `${matches} of ${totalCount} author${totalCount === 1 ? "" : "s"}`
      : `${totalCount} authors`;
    noResults.hidden = Boolean(matches);
    noResults.textContent = letter && !query
      ? `No authors filed under ${letter}.`
      : "No authors or book titles match that search.";
    nav.querySelectorAll("a").forEach((anchor) => {
      const on = anchor.dataset.letter === letter;
      anchor.classList.toggle("current-letter", on);
      if (on) anchor.setAttribute("aria-current", "true");
      else anchor.removeAttribute("aria-current");
    });
    const url = new URL(location.href);
    if (raw) url.searchParams.set("q", raw); else url.searchParams.delete("q");
    if (letter) url.searchParams.set("letter", letter); else url.searchParams.delete("letter");
    history.replaceState(null, "", url);
  }

  sections.forEach(({ letter: initial }) => {
    const anchor = document.createElement("a");
    anchor.href = `#letter-${initial}`;
    anchor.dataset.letter = initial;
    anchor.textContent = initial;
    anchor.addEventListener("click", (event) => {
      event.preventDefault();
      queryBox.value = "";
      letter = letter === anchor.dataset.letter ? "" : anchor.dataset.letter;
      render();
      if (letter) document.getElementById(`letter-${letter}`).scrollIntoView({ block: "start" });
    });
    nav.appendChild(anchor);
  });
  queryBox.addEventListener("input", render);
  queryBox.addEventListener("search", render);
  document.addEventListener("keydown", (event) => {
    if (event.metaKey || event.ctrlKey || event.altKey || event.target.isContentEditable) return;
    if (event.key === "/" && event.target !== queryBox && !/^(INPUT|TEXTAREA|SELECT)$/.test(event.target.tagName)) {
      event.preventDefault();
      queryBox.focus();
    } else if (event.key === "Escape" && event.target === queryBox) {
      queryBox.value = "";
      letter = "";
      render();
      queryBox.blur();
    }
  });
  addEventListener("popstate", () => {
    const params = new URLSearchParams(location.search);
    queryBox.value = params.get("q") || "";
    const wanted = params.get("letter") || "";
    letter = [...sections].some(({ letter: initial }) => initial === wanted) ? wanted : "";
    render();
  });
  const params = new URLSearchParams(location.search);
  queryBox.value = params.get("q") || "";
  const wanted = params.get("letter") || "";
  letter = sections.some(({ letter: initial }) => initial === wanted) ? wanted : "";
  render();
  document.addEventListener(
    "DOMContentLoaded",
    () => document.documentElement.classList.add("controls-ready"),
    { once: true }
  );
})();
