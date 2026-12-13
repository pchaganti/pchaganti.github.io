// Shared by the shelf (books.html) and the author index (authors.html).
// Both pages file and search by author, so the folding and the surname
// rule live in one place and cannot drift apart.
//
// Held in an IIFE on purpose: a classic script's top-level names become
// globals, and a second declaration of `fold` in the page stops the
// whole inline script from running. Only the two helpers escape.

(() => {
  // Authors carry characters a reader may not type: Nesbø, Sánchez
  // Piñol, Stanisław Lem. Both sides of a comparison are folded so the
  // plain-letters spelling finds them. NFD handles the accents that
  // decompose; the rest (ø, ł, æ) do not, so they are mapped by hand.
  const LETTERS = { ø: "o", ł: "l", đ: "d", æ: "ae", œ: "oe", ß: "ss", þ: "th", ð: "d" };

  function fold(text) {
    return text
      .toLowerCase()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .replace(/[øłđæœßþð]/g, (ch) => LETTERS[ch]);
  }

  // A surname is the last word of the first credit, with the particles
  // that belong to it: Ursula K. Le Guin files under Le Guin, Mark Tully
  // and Satish Jacob under Tully, Chris van Tulleken under V.
  const PARTICLES = new Set(["le", "la", "van", "von", "de", "der", "den", "del", "di", "da", "dos", "du", "st"]);

  function surnameOf(author) {
    const primary = author.split(/\s+(?:and|with)\s+/)[0].trim();
    const words = primary.split(/\s+/).filter(Boolean);
    const last = words[words.length - 1] || "";
    const prev = words[words.length - 2];
    if (prev && PARTICLES.has(prev.toLowerCase().replace(/\./g, ""))) {
      return `${prev} ${last}`;
    }
    return last;
  }

  window.biblioFold = fold;
  window.biblioSurnameOf = surnameOf;
})();
