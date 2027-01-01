// Filters for the baked shelf. Controls awaken only after all handlers are
// ready, and a failed stylesheet or script costs no content.
(() => {
  const years = window.SHELF_YEARS;
  const fold = window.biblioFold || ((text) => text);
  const surnameOf = window.biblioSurnameOf || ((text) => text);
  const container = document.getElementById("books-container");
  const yearNav = document.getElementById("yearNav");
  const searchBox = document.getElementById("searchBox");
  const noResults = document.getElementById("noResults");
  const shelfCount = document.getElementById("shelfCount");
  const authorSelect = document.getElementById("authorSelect");
  const shelfNote = document.getElementById("shelfNote");
  const noteName = document.getElementById("noteName");
  const noteCount = document.getElementById("noteCount");
  const books = [...container.querySelectorAll(".book")];
  const sections = [...container.querySelectorAll("[data-year]")];
  const authors = [...new Set(books.map((book) => book.dataset.author).filter(Boolean))];
  const phoneQuery = matchMedia("(max-width: 640px)");
  const compact = (text) => text.replace(/[^a-z0-9]+/g, "");
  const initialOf = (book) => fold(surnameOf(book.dataset.author || ""))[0]?.toUpperCase() || "";

  let activeYear = years[0];
  let activeLetter = "";
  let activeAuthor = "";
  let query = "";
  let compactQuery = "";
  const filtered = () => Boolean(query || activeLetter || activeAuthor);

  function syncYearNav() {
    yearNav.classList.toggle("searching", filtered());
    yearNav.querySelectorAll(".year-btn").forEach((button) => {
      const on = !filtered() && button.dataset.year === activeYear;
      button.classList.toggle("active", on);
      button.disabled = filtered();
      button.setAttribute("aria-pressed", String(on));
    });
  }

  function applyFilter() {
    let matches = 0;
    sections.forEach((section) => {
      const inActiveYear = section.dataset.year === activeYear;
      let matchCount = 0;
      section.querySelectorAll(".book").forEach((book) => {
        const title = fold(book.dataset.title || "");
        const author = fold(book.dataset.author || "");
        const textHit = !query || title.includes(query) || author.includes(query) ||
          (compactQuery.length > 1 && (compact(title).includes(compactQuery) || compact(author).includes(compactQuery)));
        const hit = textHit && (!activeLetter || initialOf(book) === activeLetter) &&
          (!activeAuthor || book.dataset.author === activeAuthor);
        book.hidden = !hit;
        if (hit) matchCount++;
      });
      section.hidden = !(matchCount && (filtered() || phoneQuery.matches || inActiveYear));
      section.querySelector(".year-head .count").textContent =
        `${matchCount} book${matchCount === 1 ? "" : "s"}`;
      matches += matchCount;
    });
    shelfNote.hidden = !activeAuthor;
    if (activeAuthor) {
      noteName.textContent = activeAuthor;
      noteCount.textContent = `${matches} book${matches === 1 ? "" : "s"}`;
    }
    shelfCount.textContent = filtered()
      ? `${matches} of ${books.length} book${books.length === 1 ? "" : "s"}`
      : `${books.length} book${books.length === 1 ? "" : "s"}`;
    noResults.hidden = !filtered() || matches > 0;
    noResults.textContent = activeAuthor
      ? `No books by ${activeAuthor}.`
      : activeLetter
        ? `No books by an author whose surname starts with ${activeLetter}.`
        : "No books match that search.";
  }

  function updateUrl() {
    const url = new URL(location.href);
    const filterParams = { author: activeAuthor, letter: activeLetter, q: searchBox.value.trim() };
    Object.entries(filterParams).forEach(([key, value]) => {
      if (value) url.searchParams.set(key, value);
      else url.searchParams.delete(key);
    });
    if (!filtered() && activeYear !== years[0]) url.searchParams.set("year", activeYear);
    else url.searchParams.delete("year");
    history.replaceState(null, "", url);
  }

  function syncFilter() {
    query = fold(searchBox.value.trim());
    compactQuery = compact(query);
    container.classList.toggle("showing-authors", Boolean(activeAuthor || activeLetter));
    syncYearNav();
    applyFilter();
    updateUrl();
  }

  function searchBooks(value) {
    searchBox.value = value;
    if (value.trim()) {
      activeAuthor = "";
      activeLetter = "";
      removeAuthorOption();
      authorSelect.value = "";
    }
    syncFilter();
  }

  function removeAuthorOption() {
    authorSelect.querySelector('option[value^="author:"]')?.remove();
  }

  function showAuthor(name) {
    activeAuthor = name;
    activeLetter = "";
    searchBox.value = "";
    removeAuthorOption();
    const option = document.createElement("option");
    option.value = `author:${name}`;
    option.textContent = name;
    authorSelect.insertBefore(option, authorSelect.options[1] || null);
    authorSelect.value = option.value;
    syncFilter();
  }

  function filterByLetter(letter) {
    activeLetter = letter;
    activeAuthor = "";
    searchBox.value = "";
    removeAuthorOption();
    authorSelect.value = letter;
    syncFilter();
  }

  function filterByYear(year) {
    if (filtered()) return;
    activeYear = year;
    syncFilter();
  }

  function readUrl() {
    const params = new URLSearchParams(location.search);
    activeYear = years.includes(params.get("year")) ? params.get("year") : years[0];
    const selectedAuthor = params.get("author") || "";
    const author = authors.find((name) => name === selectedAuthor) ||
      authors.find((name) => fold(name) === fold(selectedAuthor));
    activeAuthor = author || "";
    activeLetter = [...authorSelect.options].some((option) => option.value === params.get("letter") && option.value.length === 1)
      ? params.get("letter") : "";
    if (activeAuthor) activeLetter = "";
    removeAuthorOption();
    if (activeAuthor) {
      const option = document.createElement("option");
      option.value = `author:${activeAuthor}`;
      option.textContent = activeAuthor;
      authorSelect.insertBefore(option, authorSelect.options[1] || null);
    }
    authorSelect.value = activeAuthor ? `author:${activeAuthor}` : activeLetter;
    searchBox.value = params.get("q") || "";
    if (searchBox.value.trim()) {
      activeAuthor = "";
      activeLetter = "";
      removeAuthorOption();
      authorSelect.value = "";
    }
    syncFilter();
  }

  [...new Set(books.map(initialOf).filter(Boolean))].sort().forEach((letter) => {
    const option = document.createElement("option");
    option.value = letter;
    option.textContent = `Author ${letter}`;
    authorSelect.appendChild(option);
  });
  years.forEach((year) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "year-btn";
    button.dataset.year = year;
    button.textContent = year;
    button.setAttribute("aria-pressed", "false");
    button.addEventListener("click", () => filterByYear(year));
    yearNav.appendChild(button);
  });
  authorSelect.addEventListener("change", (event) => {
    const value = event.target.value;
    if (value.startsWith("author:")) showAuthor(value.slice("author:".length));
    else filterByLetter(value);
  });
  searchBox.addEventListener("input", (event) => searchBooks(event.target.value));
  searchBox.addEventListener("search", (event) => { if (!event.target.value) searchBooks(""); });
  document.addEventListener("keydown", (event) => {
    if (event.metaKey || event.ctrlKey || event.altKey) return;
    const target = event.target;
    if (target.isContentEditable) return;
    if (event.key === "/" && target !== searchBox && !/^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName)) {
      event.preventDefault();
      searchBox.focus();
    } else if (event.key === "Escape" && target === searchBox) {
      searchBox.value = "";
      searchBooks("");
      searchBox.blur();
    }
  });
  let resizeFrame = 0;
  function viewportChanged() {
    // A rotated viewport can deliver a media event before its layout width
    // settles. A second pass in the next frame keeps both transitions atomic.
    cancelAnimationFrame(resizeFrame);
    applyFilter();
    resizeFrame = requestAnimationFrame(applyFilter);
  }
  phoneQuery.addEventListener("change", viewportChanged);
  addEventListener("resize", viewportChanged);
  addEventListener("orientationchange", viewportChanged);
  addEventListener("popstate", readUrl);
  readUrl();
  document.addEventListener(
    "DOMContentLoaded",
    () => document.documentElement.classList.add("controls-ready"),
    { once: true }
  );
})();
