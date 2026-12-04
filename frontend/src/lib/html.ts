export function stripHtml(html: string): string {
  // DOMParser decodes entities (e.g. &nbsp;) correctly, unlike a tag-stripping regex.
  // The parsed document is never attached to the page and we only read .textContent,
  // never .innerHTML, so nothing in it is ever rendered or executed.
  const text = new DOMParser().parseFromString(html, "text/html").body.textContent ?? "";
  return text.replace(/\s+/g, " ").trim();
}
