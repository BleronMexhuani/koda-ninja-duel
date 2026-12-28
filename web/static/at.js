// The address of a picture or a model. The server writes the version of each folder of art into the page;
// a file asked for with it never has to be asked for again.
const V = Object.fromEntries((document.querySelector("meta[name=koda-art]")?.content || "").split(" ").filter(Boolean).map(x => x.split(":")));
export const fileAt = path => { const v = V[path.slice(0, path.indexOf("/"))]; return v ? `${path}?v=${v}` : path; };
