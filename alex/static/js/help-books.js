"use strict";
/* ---------- help: Library ---------- */
/* The help of the Library page (see help.js): where the books come from, the book cards, collections, search and the export.
   aLex web: no Workspaces section, no folders (docs/PLAN.md D15). */

addHelp("books", "Library", [
  { id: "start", title: "Where the books come from", text: [
    "This site holds a fixed set of books: their BookNLP output, with the links, names, tags, narrators and corrections already made for them. You can change all of that here; the changes last until you reload or close the page. To keep them, export the books (below)."] },

  { id: "cards", title: "A book's card", items: [
    ["use", "The checkbox", "Ticks the book for analysis (the same choice as the book button); a card with an outline is in use."],
    ["details", "Edit details", "Title, author, year, series and tags, saved as you leave each field (tags separated by commas; click a tag chip to search for it). Series decides which books Entity Links suggests matches between."],
    ["narrator", "Narrator", "The book's narrator: a character (search the list) or Unnamed narrator. Narration (text outside quotes) is that narrator's voice."],
    ["original", "Original text", "Downloads the .txt the book's BookNLP output was made from (aLex also uses it for the exact spacing between words)."],
    ["title", "The title", "Opens the book's own overview: its facts and, pooling every entity in it, the figures of an entity's page."]] },

  { id: "collections", title: "Collections", items: [
    ["list", "Collections (left)", "All books, In no collection, and your collections; click one to list its books and those of the collections inside it."],
    ["new", "New collection, New sub-collection", "A collection can sit inside another, like a folder; a book can be in several."],
    ["add", "＋ on a card, Add the books shown to a collection", "Files books in a collection; Take out of … removes one."],
    ["edit", "Rename, Move…, Delete", "Deleting a collection never deletes books."]] },

  { id: "find", title: "Search and export", items: [
    ["search", "Search the books", "By title, author, series, tag, year or id."],
    ["group", "Group by", "Series, author or nothing."],
    ["analyse", "Analyse the books shown", "Sets the book selection to whatever is listed."],
    ["zip", "Export selected books (.zip)", "The selected books' BookNLP files and your work on them (links, names, tags, notes, groups, collections, plural groups, narrator links, corrections, settings), with your topic models for those books and your keyword reference files. It keeps what you changed here: the desktop analyser opens it as a workspace (Library → Workspaces → Import)."]] },

]);
