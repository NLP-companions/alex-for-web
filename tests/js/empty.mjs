// Visit every page of a library with no books at all and report anything that breaks (JSON on the last line). aLex web: the site always
// has its corpus, so this only checks that no page breaks and the Library page says there are none (there are no folders to point at).
// usage: node empty.mjs http://127.0.0.1:8766
import { openPage } from "./harness.mjs";

const base = process.argv[2];
const results = { visited: [], problems: [] };
const page = await openPage(base);

const routes = ["#/books", "#/settings", "#/entities", "#/dialogue/speakers", "#/dialogue/verbs", "#/dialogue/voice", "#/dialogue/conversations", "#/dialogue/quotes",
  "#/corpus/kwic", "#/corpus/wordlist", "#/corpus/ngrams", "#/corpus/collocates", "#/corpus/keywords",
  "#/narrative/arcs", "#/narrative/style", "#/narrative/stylometry", "#/narrative/sentiment", "#/narrative/lexicons",
  "#/compare", "#/network", "#/links", "#/narrators", "#/topics"];
for (const hash of routes) {
  try {
    const errs = await page.go(hash);
    results.visited.push(hash);
    errs.concat(page.problems()).forEach(e => results.problems.push(`${hash}: ${e}`));
  } catch (e) { results.problems.push(`${hash}: ${e.message}`); }
}
await page.go("#/books");
if (!/This site has no books/.test(page.text())) results.problems.push("#/books: it doesn't say there are no books");
results.errorsAtEnd = page.errors.slice();
console.log(JSON.stringify(results));
process.exit(0);
